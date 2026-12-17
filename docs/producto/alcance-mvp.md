# Alcance del MVP

> **Estado:** vigente · Última actualización: 2026-12-16 · Entrevista `planear-web` cerrada.

## Escena A — MVP del corpus (prioridad 1)

> **Rol del corpus inicial (mock y señal Lean UX):** la carpeta `EYM-20261216T210421Z-1-001/EYM/` actúa como **mock / banco de pruebas de contexto**, no como el fin último del sistema. El producto está pensado para ingestar/scrapear cualquier material nuevo del usuario (libros en `data/raw/libros/`, PDFs sueltos y URLs web). **Señal medible de Lean UX:** si el programa logra ingestar/scrapear ese corpus mock de extremo a extremo (extracción, ejercicios, SQLite y visualización/gestión en la web), queda validado para procesar cualquier fuente real a futuro.

**Dentro:**
- Inventario y dedupe del material fuente (`data/catalogo.json`, ledger en `docs/corpus/progreso.md`).
- Extracción **nivel 0** (PyMuPDF4LLM) de guías de laboratorio, rúbricas, discusiones y repasos → Markdown + figuras.
- Extracción **nivel 1** de presentaciones, clases y la evaluación escaneada con parser local en CPU (previa aprobación de descarga de modelos) → Markdown con LaTeX + figuras.
- Segmentación por unidades: diapositiva (presentaciones/clases), sección (libros), problema (discusiones/evaluaciones), secciones de guía, rúbrica.
- Extracción de ejercicios y soluciones (heurística primero; LLM acotado solo si hace falta).
- Base SQLite + FTS5 incremental y CLI compacto `kb.py` para el agente.
- Libros de 700–900 pp: procesamiento por capítulos con caché por hash y reanudación; nivel 0 en todo el libro y nivel 1 solo en páginas con fórmulas difíciles.

**Fuera del MVP de corpus:**
- OCR de manuscritos.
- Visión por API a gran escala (solo como nivel 3 opcional y con tope).
- Traducción de contenido.

**Criterios de aceptación:**
- [ ] `docs/corpus/progreso.md` refleja el estado real de cada documento.
- [ ] 100 % de páginas de los documentos procesados tienen estado (`ok`/`revisar`/`error`).
- [ ] Búsqueda FTS5 con y sin tildes funciona sobre el corpus indexado.
- [ ] Un documento de ejemplo de cada tipo (discusión, guía, presentación, escaneo, imagen) tiene unidad y ejercicio válidos según `esquema-contenido.md`.
- [ ] Reejecutar el pipeline sin cambios no reprocesa ni duplica nada.
- [ ] El agente responde una consulta del corpus leyendo solo el CLI (sin abrir PDFs).

## Escena B — MVP de la web (prioridad 2, tras el corpus base)
**Dentro:**
- Catálogo y navegación doble: por temas (unidades I–VI) y por fuente (documento/libro).
- Vista de lección: Markdown + KaTeX, figuras ampliables (lightbox), navegación anterior/siguiente, migas de pan.
- Ejercicios asociados a la lección con solución oculta paso a paso ("Ver solución"). Los ejercicios `sin_solucion` en la fuente se muestran marcados como *"Sin solución en la fuente"* y son editables directamente desde la app.
- Buscador global (FTS5).
- Progreso local (lecciones vistas / ejercicios resueltos) en `localStorage`.
- Gestión directa de contenido (sin login ni panel admin; uso personal en local):
  - Crear y editar lecciones/ejercicios en Markdown + KaTeX (`/editar/:id`).
  - Módulo `/ingestar`: subir archivos (PDF, imágenes) y pegar URLs web para extraer/scrapear contenido y procesarlo con el pipeline hacia `data/eym.sqlite`.

**Fuera del MVP:**
- Apps móviles nativas, PWA offline, videos embebidos, foros, chat, gamificación avanzada, pagos.
- Cuentas de usuario y edición colaborativa en tiempo real.

**Criterios de aceptación:**
- [ ] Se puede estudiar una lección completa con fórmulas y figuras desde el navegador (móvil y escritorio).
- [ ] Los ejercicios muestran primero el enunciado y revelan la solución paso a paso (o indican *"Sin solución en la fuente"*).
- [ ] El buscador devuelve resultados de todos los documentos indexados.
- [ ] Desde la web (`/editar/:id` e `/ingestar`) se puede crear contenido manual y subir PDF/imágenes o pegar una URL para ingestar/scrapear, quedando persistido y navegable.

## No objetivos
- Sustituir a un libro de texto o a un LMS universitario completo.
- Generar automáticamente soluciones inventadas: si la fuente no trae solución, queda `sin_solucion`.
