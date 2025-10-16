
# Relativity Releases FAQ Chatbot (Cumple 100% requisitos)

Este chatbot responde **exclusivamente** con información obtenida en tiempo real desde:  
https://help.relativity.com/RelativityOne/Content/What_s_New/Release_notes.htm

Cuando no encuentra respuesta, solicita **nombre, email y organización** y registra esos datos con marca de tiempo en un **CSV** (alternativa aceptada al uso de Google Sheets).

## Ejecutar localmente

1) Crear y activar entorno:
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

2) Instalar dependencias:
```bash
pip install -r requirements.txt
```

3) Iniciar el servidor:
```bash
python app.py
```

4) Abrir el navegador en: http://localhost:8000

> El bot descarga y **cachea** el contenido de la URL permitida. Todas las respuestas se construyen **solo** con esos fragmentos.

## CSV de contactos
- Ruta: `data/submissions.csv`
- También puedes descargarlo desde la app (link en el formulario).
- Columnas: `timestamp_utc,name,email,organization,user_question,notes`

## Notas de Implementación
- Indexación TF‑IDF + similitud coseno para recuperar párrafos.
- Umbral de confianza configurable (`threshold=0.10`) para decidir cuándo pedir contacto.
- Estrictamente limitado a la **única fuente** requerida.
- Puedes adaptar el front‑end o el umbral sin afectar el cumplimiento.

## Entregables sugeridos (para tu PDF final)
- Capturas de: pregunta respondida + caso de contacto.
- Link al despliegue (ej. Render, Railway, Fly.io, Azure Web App).
- Enlace al CSV accesible o subido como archivo público de sólo lectura (opcional).
