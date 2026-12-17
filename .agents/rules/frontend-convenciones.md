---
trigger: glob
globs: "frontend/**, web/**, src/**, app/**, components/**, templates/**, *.html, *.css, *.tsx, *.jsx, *.vue"
description: "Convenciones de frontend para la web de estudio EYM; se activa al tocar archivos de interfaz o estilos."
---

# Convenciones de frontend (Escena B)

> Stack web vigente (ADR-008): **FastAPI + Jinja2/HTMX + KaTeX** servido localmente desde `backend/` (`backend/templates/`, `backend/static/`), sin build de Node separado ni panel admin.

- Sigue las guías visuales de `docs/diseno/ui-guidelines.md` y el mapa de páginas de `docs/diseno/paginas.md`.
- Las fórmulas se renderizan con **KaTeX** a partir de `$...$` (en línea) y `$$...$$` (bloque). No inventes otro delimitador.
- Toda lección debe mostrar: título, migas de pan, contenido, figuras ampliables, ejercicios asociados y navegación anterior/siguiente.
- Ejercicios: enunciado visible y **solución oculta tras un botón** ("Ver solución"), mostrada paso a paso. Nunca muestres la solución por defecto.
- Mobile-first y accesible: HTML semántico, foco visible, contraste suficiente, `alt` en imágenes y etiquetas en inputs.
- Los textos de la interfaz van en español.
- Si una pantalla necesita un dato o una acción que no existe en `docs/diseno/paginas.md`, primero actualiza el doc.
