
const chat = document.getElementById("chat");
const form = document.getElementById("ask-form");
const input = document.getElementById("question");

const contactSection = document.getElementById("contact-section");
const contactForm = document.getElementById("contact-form");
const hiddenQuestion = document.getElementById("user_question_hidden");

function addMessage(text, who="bot") {
  const div = document.createElement("div");
  div.className = `message ${who}`;
  div.textContent = text;
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = input.value.trim();
  if (!q) return;
  addMessage(q, "user");
  input.value = "";
  try {
    const res = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: q }),
    });
    const data = await res.json();
    if (data.error) {
      addMessage(`Error: ${data.error}`);
      return;
    }
    if (data.need_contact) {
      addMessage("No encontré la respuesta en las notas de lanzamiento. ¿Podrías dejarme tu nombre, correo y organización para darte seguimiento?");
      hiddenQuestion.value = q;
      contactSection.classList.remove("hidden");
    } else {
      addMessage(data.answer);
    }
  } catch (err) {
    addMessage("Ocurrió un error al procesar tu pregunta.");
  }
});

contactForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = document.getElementById("name").value.trim();
  const email = document.getElementById("email").value.trim();
  const organization = document.getElementById("organization").value.trim();
  const user_question = hiddenQuestion.value;

  const payload = { name, email, organization, user_question };
  try {
    const res = await fetch("/contact", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      addMessage("¡Gracias! Registré tus datos y te contactaremos.");
      contactSection.classList.add("hidden");
      contactForm.reset();
    } else {
      const data = await res.json();
      const missing = (data && data.missing) ? data.missing.join(", ") : "algunos campos";
      addMessage(`Falta información válida: ${missing}. Por favor revisa e intenta de nuevo.`);
    }
  } catch (err) {
    addMessage("No se pudo enviar tu contacto. Intenta nuevamente.");
  }
});
