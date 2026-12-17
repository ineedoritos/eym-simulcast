# Plan maestro — EYM SIMULCAST

> **Estado:** vigente · Última actualización: 2026-12-16

## Objetivo del plan
Convertir el material de Electricidad y Magnetismo (material de cátedra + libros de 700–900 pp + recursos web) en una base de conocimiento local, barata en tokens y trazable, y publicar una web de estudio con lecciones, fórmulas (KaTeX) y ejercicios con soluciones paso a paso.

> **Criterio Lean UX (mock de contexto):** el corpus inicial (`EYM-20261216T210421Z-1-001/EYM/`) funciona como **mock / banco de pruebas** para validar el pipeline genérico. Lograr ingestar/scrapear ese mock completo es nuestra señal medible de Lean UX para confirmar que el programa puede ingestar y scrapear libros nuevos (`data/raw/libros/`) y URLs web a futuro.

## Fases

### Fase 0 — Fundaciones (completada)
- **Entregables:** sistema de contexto (AGENTS.md, reglas, skills, docs); inventario real del corpus; arquitectura de extracción detallada; esquema de contenido; decisiones de stack de la Escena A; repositorio GitHub (`main`), `.gitignore`, `.gitattributes`, plantilla de PR y skill `flujo-github`.
- **Criterios de aceptación:**
  - [x] Router, reglas, skills y docs base creados y enlazados.
  - [x] Inventario del corpus con clasificación y duplicados.
  - [x] `docs/corpus/arquitectura-extraccion.md`, `esquema-contenido.md` y `progreso.md` vigentes.
  - [x] Repositorio GitHub configurado con documentación inicial en `main`, skill `flujo-github` y plantilla de PR.
  - [x] ADR-001 a ADR-005 registrados.
- **Dependencias:** ninguna.

### Fase 1 — Pipeline base de corpus (Escena A) — completada
- **Puente provisional disponible:** `pipeline/modo_texto.py` → `docs/corpus/texto/` con el texto de los 60 canónicos (sin figuras/OCR/LLM; ADR-007).
- **Entregables:** `pipeline/comun.py`, `00_inventario.py`; `10_extraer.py` nivel 0 + mix con figuras raster y vectoriales; `40_indexar.py` + `kb.py`; `50_calidad.py` mínimo.
- **Criterios de aceptación:**
  - [x] `python pipeline/00_inventario.py` genera `data/catalogo.json` con 60 documentos canónicos, 8 duplicados exactos y 8 casi duplicados por texto mapeados a su canónico.
  - [x] Se extraen correctamente `discusion-01` y `guia-lab-02` (texto, páginas, figuras con pie) con estado `extraido`.
  - [x] `kb.py buscar "coulomb"` devuelve resultados desde `data/eym.sqlite`.
  - [x] Reejecutar sin cambios no reprocesa (caché por hash) ni duplica filas.
- **Dependencias:** ninguna (solo PyMuPDF, ya instalado).

### Fase 2 — Segmentación y ejercicios del material de cátedra — completada
- **Entregables:** `pipeline/esquemas.py` (Pydantic v2); `20_segmentar.py` (discusiones, guías, rúbricas, presentaciones por diapositiva, libros, imágenes); `30_ejercicios.py` heurístico sobre discusiones/repasos/evaluaciones digitales; integración en `40_indexar.py` + `kb.py` + ledger.
- **Criterios de aceptación:**
  - [x] Cada página de cada documento procesado pertenece a una unidad o figura como `ignorada`.
  - [x] `discusion-01` produce ejercicios numerados válidos según Pydantic, con figuras asociadas.
  - [x] Ejercicios sin solución en la fuente quedan `sin_solucion` (no se inventan).
- **Dependencias:** Fase 1.

### Fase 3 — Nivel 1: presentaciones, clases y escaneos
- **Entregables:** adaptador de MinerU (o Docling) en venv aparte, previa aprobación por descarga de modelos (~GB); render + RapidOCR/LaTeX-OCR como alternativa liviana; extracción de `evaluaciones-eym-01-2025` y de los 3 JPEG canónicos.
- **Criterios de aceptación:**
  - [ ] Al menos una presentación (`semana-01-ley-de-coulomb`) queda segmentada por diapositiva con fórmulas en LaTeX y figuras.
  - [ ] `evaluaciones-eym-01-2025` tiene OCR con estado por página y páginas dudosas marcadas `revisar`.
  - [ ] Disco libre se mantiene > 8 GB tras la instalación.
- **Dependencias:** Fase 2 + aprobación del usuario para instalar modelos.

### Fase 4 — Libros de 700–900 páginas
- **Entregables:** procesamiento por capítulos con checkpoints; nivel 0 completo y nivel 1 solo en páginas `needs_formula`; dedupe semántico entre materiales; ejercicios de fin de capítulo.
- **Criterios de aceptación:**
  - [ ] Un libro completo procesado de principio a fin sin exceder el presupuesto de tokens definido (0 tokens en extracción base).
  - [ ] Reanudar tras interrupción continúa desde la última página `ok`.
  - [ ] Se puede consultar un tema del libro vía `kb.py` sin abrir el PDF.
- **Dependencias:** Fase 3 (al menos nivel 1 operativo para páginas con fórmulas).

### Fase 5 — Web de estudio (Escena B) — implementada
- **Entregables:** API FastAPI (`backend/app.py`, `data/eym.sqlite` + `/media`) corriendo nativamente en local; frontend HTML/JS ligero (Jinja2/HTMX + KaTeX) con catálogo por temas y por fuente, lección, ejercicios con "Ver solución", buscador, progreso local, editor (`/editar/:id`, `/nuevo`) e ingesta/scraping (`/ingestar`, ver `docs/diseno/ingesta-web.md`).
- **Criterios de aceptación:**
  - [x] Estudiante ve una lección completa con fórmulas y figuras en móvil y escritorio (modo claro/oscuro).
  - [x] Ejercicio oculta la solución y la revela paso a paso (o marca *"Sin solución en la fuente"*).
  - [x] Buscador global conectado a FTS5.
  - [x] Contenido nuevo creado desde `/editar/:id` o ingestado/scrapeado desde `/ingestar` persiste y se navega sin login.
- **Dependencias:** Fase 2 (para tener datos reales) en adelante.

## Riesgos y mitigación
| Riesgo | Impacto | Mitigación |
|---|---|---|
| Modelos de nivel 1 pesan varios GB y el disco libre es ~18.7 GB | Alto | Venv aparte, instalar solo tras aprobación, borrar cachés, empezar por material digital |
| Libros con fórmulas vectoriales que el nivel 0 extrae rotas | Medio | Marcar `needs_formula` y procesar solo esas páginas con nivel 1; revisión por muestreo |
| Escaneos de baja calidad | Medio | OCR local + estado `revisar`; nivel 3 solo con tope y aprobación |
| Tiempo de CPU en libros escaneados (horas) | Medio | Procesar por capítulos, en segundo plano, con checkpoints |
| Alcance web demasiado amplio | Medio | Priorizar lecciones + ejercicios + buscador; admin al final |
| Material con derechos de autor | Medio | Uso académico local, `data/` fuera de git, no publicar PDFs originales |

## Decisiones pendientes
- [ ] Aprobación para instalar MinerU/Docling (nivel 1) y cuál usar.
- [x] Stack del frontend y gestión de contenido (ADR-008: FastAPI + Jinja2/HTMX + KaTeX, sin admin ni login, rutas `/editar/:id` e `/ingestar`).
- [x] ¿Web pública o local? ¿Progreso local o con cuenta? (Uso personal 100 % local en `localhost`, progreso en `localStorage`, sin cuentas).
- [ ] Lista de libros que se incorporarán (títulos, edición, PDF).

## Supuestos
- El proyecto lo mantiene una persona con ayuda de IA.
- Todo el contenido y la interfaz van en español.
- Los libros se añadirán más adelante en `data/raw/libros/`.
