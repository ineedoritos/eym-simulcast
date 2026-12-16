# Preguntas de descubrimiento — Web EYM

Hazlas en rondas de máximo 5, saltando las que ya estén respondidas en `docs/` o en la conversación.

## Ronda 1 — Uso y usuarios
1. ¿Quién usará la web: solo tú para estudiar, tus compañeros de la materia, o público general?
2. ¿El contenido se ve como **lecciones por tema** (unidades I–VI), **por libro/fuente** (cada libro con su índice), o ambas vistas?
3. ¿Quieres que cualquiera pueda **añadir/editar** lecciones y ejercicios (con cuenta), o solo tú desde un panel de administración?
4. ¿Se necesita progreso del estudiante (lecciones vistas, ejercicios resueltos, favoritos)? ¿En el navegador o con cuenta?
5. ¿Debe funcionar sin conexión / instalarse como PWA para estudiar en el celular?

## Ronda 2 — Contenido y ejercicios
6. ¿Qué tipos de contenido quieres mostrar en una lección: texto con fórmulas, figuras ampliables, videos de clase, diapositivas embebidas?
7. En los ejercicios: ¿solución oculta con botón "Ver solución" paso a paso, pistas opcionales, respuesta final aparte?
8. ¿Los ejercicios vienen de las discusiones/guías/exámenes existentes, de libros, o también se crearán nuevos desde la web?
9. ¿Quieres buscador global (por tema, fórmula, texto entre todos los libros y materiales)? ¿Basta con texto exacto o también búsqueda semántica?
10. ¿Qué pasa con el contenido que aún no tiene solución en la fuente: se muestra "sin solución", se pide resolver, o se oculta?

## Ronda 3 — Diseño
11. ¿Marca/colores/tono? (¿institucional UDB, oscuro tipo laboratorio, claro/minimalista?)
12. ¿La página de inicio es un catálogo de temas, una landing informativa o el dashboard de estudio?
13. ¿La interfaz es solo en español? ¿Necesitas modo claro/oscuro?
14. ¿Referencias visuales que te gusten (sitios o apps)?

## Ronda 4 — Técnico y operación
15. ¿Prefieres un stack simple (FastAPI + plantillas/HTML + KaTeX) o una SPA (React/Vite/Next)? ¿Lo mantenés tú con ayuda de IA?
16. ¿Debe publicarse en internet (dominio, hosting gratis como Vercel/Render/Fly) o basta con correrla en local y/o red local?
17. ¿Cuánto presupuesto mensual y quién administra la base de datos?
18. ¿Hay límites de tamaño (muchos libros = cientos de MB de Markdown e imágenes) que obliguen a servir archivos estáticos en lugar de meter todo en la BD?

## Ronda 5 — Prioridades
19. Si hay que lanzar un MVP en 1–2 semanas, ¿qué es imprescindible: ver lecciones, ejercicios con solución, buscador, o editor de contenido?
20. ¿Qué se puede quedar fuera de la primera versión?
