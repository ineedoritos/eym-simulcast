---
trigger: model_decision
description: "Aplica al tocar credenciales, claves de API, formularios, autenticación, material con derechos de autor del corpus, o cualquier secreto."
---

# Seguridad y material sensible

- Ningún secreto real (API keys de modelos de visión, contraseñas de BD, tokens) se escribe en el repo, en docs, en logs ni en el chat. Solo variables de entorno; documenta los nombres en `.env.example`.
- **Material del corpus:** los PDFs originales de libros y material de cátedra son de uso académico local. No se suben al repositorio ni se publican; `data/raw/` y `data/extracted/` van en `.gitignore`. Las citas a libros siempre llevan referencia (título, autor, página).
- No ejecutes comandos de shell construidos con texto no confiable (nada de `os.system` con nombres de archivo); usa `subprocess` con listas de argumentos.
- En la web: valida toda entrada en el servidor, escapa la salida y protege las rutas de administración (quien añade o edita lecciones y ejercicios debe estar autenticado).
- Antes de añadir una dependencia o servicio externo, comprueba que la decisión esté en `docs/arquitectura/stack.md`; si no, propónla y regístrala.
