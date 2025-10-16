
import re
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

import requests
from bs4 import BeautifulSoup
from flask import Flask, request, jsonify, send_from_directory, send_file
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

APP_DIR = Path(__file__).parent.resolve()
DATA_DIR = APP_DIR / "data"
CACHE_PATH = DATA_DIR / "relativity_release_notes.json"
CSV_PATH = DATA_DIR / "submissions.csv"
SOURCE_URL = "https://help.relativity.com/RelativityOne/Content/What_s_New/Release_notes.htm"

app = Flask(__name__, static_folder="static", static_url_path="/static")

def fetch_release_notes(url: str) -> List[dict]:
    """Fetch and parse the release notes page into structured paragraphs anchored to their headings."""
    resp = requests.get(url, timeout=25)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    main = soup.find(attrs={"role": "main"}) or soup.find(id="main") or soup

    sections = []
    current_h = ["", "", "", "", "", ""]
    for el in main.descendants:
        if getattr(el, "name", None) and isinstance(el.name, str) and el.name.lower().startswith("h") and el.name[1:].isdigit():
            level = int(el.name[1]) - 1
            level = max(0, min(level, 5))
            current_h[level] = el.get_text(strip=True)
            for i in range(level+1, 6):
                current_h[i] = ""
        elif getattr(el, "name", None) in ("p", "li"):
            txt = el.get_text(" ", strip=True)
            if not txt:
                continue
            title = " › ".join([h for h in current_h if h])
            sections.append({"title": title, "text": txt})
    return sections

def ensure_cache():
    DATA_DIR.mkdir(exist_ok=True, parents=True)
    if CACHE_PATH.exists():
        try:
            data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "sections" in data and data.get("source_url") == SOURCE_URL:
                return data
        except Exception:
            pass
    sections = fetch_release_notes(SOURCE_URL)
    data = {
        "source_url": SOURCE_URL,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sections": sections,
    }
    CACHE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data

def build_search_index(sections: List[dict]):
    docs = [s["text"] for s in sections]
    vectorizer = TfidfVectorizer(ngram_range=(1,2), stop_words="english", min_df=1, max_df=0.9)
    X = vectorizer.fit_transform(docs)
    return vectorizer, X

_cache = {"vectorizer": None, "X": None, "sections": None}

def load_index():
    data = ensure_cache()
    sections = data["sections"]
    vec, X = build_search_index(sections)
    _cache["vectorizer"] = vec
    _cache["X"] = X
    _cache["sections"] = sections

def search_sections(question: str, top_k: int = 5):
    if _cache["vectorizer"] is None:
        load_index()
    vec = _cache["vectorizer"]
    X = _cache["X"]; sections = _cache["sections"]
    qv = vec.transform([question])
    sims = cosine_similarity(qv, X).ravel()
    idxs = sims.argsort()[::-1][:top_k]
    pairs = [(float(sims[i]), sections[i]) for i in idxs]
    best = float(sims[idxs[0]]) if len(idxs) else 0.0
    return pairs, best

def craft_answer(question: str):
    pairs, best = search_sections(question, top_k=6)
    threshold = 0.10
    if best < threshold:
        return {
            "answer": None,
            "need_contact": True,
            "reason": "No encontramos información relevante en las notas de lanzamiento proporcionadas."
        }
    snippets = []
    used = set()
    for score, sec in pairs:
        if score < threshold:
            continue
        title = sec.get("title") or ""
        text = sec.get("text") or ""
        if not text:
            continue
        key = (title, text[:48])
        if key in used:
            continue
        used.add(key)
        snippet = f"- {text}"
        if title:
            snippet = f"- [{title}] {text}"
        snippets.append(snippet)
        if len(snippets) >= 4:
            break
    if not snippets:
        return {"answer": None, "need_contact": True, "reason": "No se encontraron fragmentos suficientemente relevantes."}
    answer = "Según las notas de lanzamiento oficiales de Relativity (fuente: {}):\n\n{}".format(
        SOURCE_URL, "\n".join(snippets)
    )
    return {"answer": answer, "need_contact": False, "reason": None}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def append_csv(row: dict):
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    new_file = not CSV_PATH.exists()
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["timestamp_utc","name","email","organization","user_question","notes"])
        if new_file:
            w.writeheader()
        w.writerow(row)

from flask import Response

@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(force=True)
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "La pregunta está vacía."}), 400
    result = craft_answer(question)
    return jsonify(result)

@app.route("/contact", methods=["POST"])
def contact():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    org = (data.get("organization") or "").strip()
    user_question = (data.get("user_question") or "").strip()

    errors = []
    if not name:
        errors.append("name")
    if not email or not EMAIL_RE.match(email):
        errors.append("email")
    if not org:
        errors.append("organization")

    if errors:
        return jsonify({"ok": False, "missing": errors}), 400

    append_csv({
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "name": name,
        "email": email,
        "organization": org,
        "user_question": user_question,
        "notes": "Contact request from unanswered question."
    })
    return jsonify({"ok": True})

@app.route("/download/submissions.csv")
def download_csv():
    if not CSV_PATH.exists():
        CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
        CSV_PATH.write_text("timestamp_utc,name,email,organization,user_question,notes\n", encoding="utf-8")
    return send_file(CSV_PATH, as_attachment=True, download_name="submissions.csv")

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    # Build index on startup (and cache source content)
    _ = craft_answer("Warm up index")
    app.run(host="0.0.0.0", port=8000, debug=False)
