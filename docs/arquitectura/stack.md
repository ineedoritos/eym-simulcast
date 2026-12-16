# Stack y arquitectura

> **Estado:** decidido para la Escena A (corpus) · frontend de la Escena B por decidir · Última actualización: 2026-12-16

## Entorno real (restricciones)
- Windows, AMD Ryzen 5 5500U (6c/12t), 19.3 GB RAM, **sin GPU NVIDIA**, ~18.7 GB libres en disco.
- Python 3.12.5, `uv` 0.13.1, Node 26, `sqlite3` CLI, Git no inicializado.
- Ya instalado: `pymupdf`/`pymupdf4llm` 2.1, `onnxruntime`, `pillow`, `pydantic`, `uvicorn`.

## Escena A — Pipeline de corpus (decidido)
| Pieza | Elección | Nota |
|---|---|---|
| Lenguaje | Python 3.12 en `.venv` con `uv` | |
| Extracción nivel 0 | **PyMuPDF + PyMuPDF4LLM** | Digital y rápido; ya instalado |
| Extracción nivel 1 (diapositivas, escaneos, fórmulas difíciles) | **MinerU 4.x CPU** (preferido) o **Docling** como alternativa | Requiere venv aparte y descarga de modelos (~GB); **pendiente de aprobación del usuario** |
| OCR nivel 2 | **RapidOCR** (ONNX, Apache-2.0) + **LaTeX-OCR/pix2tex** para recortes de fórmulas | Livianos, CPU; instalar cuando haga falta |
| Nivel 3 (opcional) | Visión por API solo para páginas fallidas | Tope 25 páginas/lote, caché, requiere API key y aprobación |
| Validación | Pydantic v2 | `pipeline/esquemas.py` |
| Base de conocimiento | **SQLite + FTS5** (`unicode61 remove_diacritics 1`, WAL) | `data/eym.sqlite`, incremental |
| Consulta del agente | CLI `pipeline/kb.py` + SQL de 1 línea | Salidas compactas |
| Evitar | torch/CUDA, Marker (licencia GPL/comercial y pesado), instalaciones grandes sin confirmar | Disco limitado |
| Puente provisional | `pipeline/modo_texto.py` → `docs/corpus/texto/*.md` | Solo texto, sin figuras/OCR/LLM; ver ADR-007 |

## Escena B — Web (por decidir en la entrevista)
| Pieza | Estado |
|---|---|
| Backend/API | Propuesta base: **FastAPI + uvicorn** (`fastapi` por instalar) sirviendo `data/eym.sqlite` y `/media` estáticos |
| Frontend | Por decidir: (a) HTML+JS vanilla con plantillas, (b) Vite+React/Vue, (c) Next.js/Astro. Debe renderizar KaTeX y Markdown y funcionar bien en móvil |
| Render de fórmulas | **KaTeX** (`$...$` en línea, `$$...$$` en bloque) |
| Autenticación admin | Por decidir (sesión simple con contraseña en variable de entorno o proveedor OAuth) |
| Hosting | Por decidir (local / red local / nube gratuita) |

## Estructura de datos
- Archivos: `data/raw/` (originales), `data/extracted/` (Markdown + imágenes + figuras), `data/units/` (unidades), `data/content/` (ejercicios JSON), `data/eym.sqlite` (índice).
- Los archivos de `data/` no se versionan (ver `.gitignore`).
