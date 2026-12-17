# Arquitectura de extracción del corpus EYM (de principio a fin)

> **Estado:** vigente · Última actualización: 2026-12-16
> Sustituye como documento operativo al resumen `arquitectura_de_extracci_n_...md` de la raíz (se conserva como referencia).
> **Puente provisional:** mientras la Fase 1 no esté implementada, el texto plano del corpus está en `docs/corpus/texto/` (ver §10 y ADR-007).
> Regla asociada: `.agents/rules/optimizacion-tokens.md` · Skill: `ingerir-corpus` · Esquema de salida: `esquema-contenido.md`.

## 1. Qué hace y qué produce

Convierte el material de la materia (libros de 700–900 pp, presentaciones, guías de laboratorio, rúbricas, discusiones, evaluaciones escaneadas, fotos) en:

1. **Markdown limpio por unidad** con texto, fórmulas en LaTeX (`$...$`, `$$...$$`) y referencias a figuras.
2. **Figuras** Extraídas como archivos de imagen con pie y página de origen.
3. **JSON estructurado** de lecciones, ejercicios y soluciones paso a paso.
4. **Base SQLite + FTS5** (`data/eym.sqlite`) que alimenta al agente (consultas de 1 línea) y a la web (API).

**Objetivo de costo:** la extracción base consume **0 tokens de LLM** (corre local en CPU). El LLM solo se usa, si acaso, para tareas semánticas puntuales sobre texto ya compactado (etapa 4) y con presupuesto y caché.

## 2. Principios

1. **Determinista primero:** scripts locales hacen el trabajo pesado. El agente no "lee" PDFs.
2. **Divulgación progresiva:** el agente lee el ledger (estado) → manifiesto del documento → unidad objetivo. Nunca el libro completo.
3. **Caché por contenido:** todo resultado se indexa por `sha256(archivo) + versión del extractor`. Si el hash no cambia, no se rehace.
4. **Procedencia total:** cada lección, ejercicio, figura y fórmula guarda `source` (documento, página, y `bbox` si existe).
5. **Incremental e idempotente:** se puede añadir un libro nuevo o reprocesar uno sin rehacer los demás. Nada de `DROP TABLE` en cada corrida.
6. **Local-first con escalón opcional:** niveles 0–2 son locales y gratis; el nivel 3 (visión por API) solo para páginas que fallen, con tope y aprobación del usuario.

## 3. Restricciones reales del entorno

| Recurso | Valor | Consecuencia de diseño |
|---|---|---|
| CPU | AMD Ryzen 5 5500U (6 núcleos / 12 hilos) | Modelos ONNX/CPU ligeros; evitar torch+CUDA |
| RAM | 19.3 GB | Un modelo mediano a la vez; procesar documento por documento |
| GPU | No NVIDIA (Radeon integrada) | Sin vLLM/CUDA; MinerU en modo CPU (ONNX/llama.cpp) |
| Disco libre | ~18.7 GB | Prohibido instalar stacks pesados sin confirmar; limpiar cachés temporales; modelos medianos solo si aportan |
| Python | 3.12.5 + `uv` 0.13.1 | `uv venv` para aislar dependencias |
| Ya instalado | `pymupdf`/`pymupdf4llm` 2.1, `markitdown[pdf]` (tablas), `onnxruntime`, `pillow`, `pydantic`, `uvicorn`, `sqlite3` CLI, Node 26 | Nivel 0 + tablas funcionan hoy mismo |

## 4. Formas baratas de extraer texto, fórmulas e imágenes (estado 2026)

Ninguna herramienta sirve para todo. La arquitectura usa una **cascada** y elige por página, no por documento entero.

| Herramienta | Tipo | Texto | Fórmulas → LaTeX | Figuras | Costo tokens | CPU/liviano | Licencia / nota |
|---|---|---|---|---|---|---|---|
| **PyMuPDF4LLM** (nivel 0) | Extracción de capa de texto | Muy bueno si hay texto digital | Solo si el PDF ya trae LaTeX/texto matemático; no reconstruye fórmulas dibujadas | Imágenes embebidas (no vectoriales) | 0 | Excelente (rápido, ya instalado) | AGPL/comercial (Artifex) |
| **Docling** (nivel 1) | Parser de documentos con modelos | Muy bueno | Sí: layout + modelo de fórmulas → LaTeX | Sí, con clasificación | 0 | Bueno en CPU (Python ≥3.10) | Código MIT; modelos con licencias propias |
| **MinerU 4.x** (nivel 1) | Parser VLM/OCR de documentos | Muy bueno en diapositivas/escaneos | Sí, con delimitadores y reparación de `\left`/`\right` | Sí (figuras/tablas) | 0 | Base ONNX + llama.cpp corre en CPU; `mineru-kit parse ... --tier flash\|basic\|standard\|advanced` | Licencia propia basada en Apache 2.0 + condiciones; descarga modelos en el primer uso (~GB) |
| **RapidOCR** (nivel 2) | OCR ONNX | Bueno en texto impreso | No (texto plano) | No | 0 | Muy bueno (~27 MB) | Apache-2.0 |
| **LaTeX-OCR / pix2tex** (nivel 2) | Recorte de fórmula → LaTeX | — | Modelo pequeño dedicado | — | 0 | Bueno en CPU | MIT |
| **Marker** (`.venv-nivel1`) | Parser ONNX/VLM (`indra-ocr` / `surya`) | Muy bueno | Sí | Sí | 0 | Bueno en `--mode fast` (ONNX CPU, ~510 MB) | GPL/comercial; aislado en `.venv-nivel1` (ADR-010) |
| **Visión por API** (nivel 3) | LLM multimodal | Excelente | Excelente | Describe/extrae | **Alto** (por página) | No requiere local | Pago por uso; solo páginas fallidas, con tope y caché |

### Clasificación por página (para elegir nivel)

| Clase | Heurística (muestra de 10 páginas) | Nivel |
|---|---|---|
| `digital_texto` | ≥ 800 chars/pág. y texto legible | 0 (PyMuPDF4LLM) |
| `diapositiva_visual` | 50–700 chars/pág. y muchas imágenes/vectores (`get_drawings`) | 1 (MinerU/Docling) o render + OCR |
| `escaneado` | < 50 chars/pág. | 1 (OCR) y si la calidad es baja → 3 |
| `mixto` | Resto | 0 y marcar páginas dudosas para nivel 1 |

> En el corpus actual (60 documentos canónicos: 57 PDFs + 3 JPEG; ver `inventario.md`): guías, rúbricas, discusiones y repasos son `digital_texto`; las presentaciones y clases de `V2/Teórico` son `diapositiva_visual` (poco texto, muchas figuras vectoriales); `Evaluaciones EYM 01-2025.pdf` (40 pp.) es `escaneado`; los 3 JPEG canónicos son `imagen`.

### Presupuesto estimado (referencia)

| Material | Nivel | Tiempo CPU aprox. | Tokens LLM |
|---|---|---|---|
| Libro digital 800 pp | 0 (+1 en páginas con fórmulas difíciles) | 1–5 min (nivel 0) + 10–40 min (páginas al nivel 1) | 0 |
| Libro escaneado 800 pp | 1 | 2–6 h (procesar por capítulos, reanudable) | 0 |
| Presentación 20–40 láminas | 1 | 1–5 min por archivo | 0 |
| Guía/discusión/examen digital | 0 | segundos | 0 |
| Página fallida | 3 | — | ~1–3 mil tokens/página, tope 25 páginas/lote |

## 5. Estructura de carpetas

```text
EYM SIMULCAST/
├── pipeline/                      # scripts (se implementan en Fase 1)
│   ├── comun.py                   # slugs, hashes, io, config
│   ├── 00_inventario.py
│   ├── 10_extraer.py
│   ├── 20_segmentar.py
│   ├── 30_ejercicios.py
│   ├── 40_indexar.py
│   ├── 50_calidad.py
│   └── kb.py                      # CLI compacto para el agente
├── data/                          # (gitignored)
│   ├── raw/                       # copias normalizadas: libros/, presentaciones/, guias/, rubricas/, discusiones/, evaluaciones/, imagenes/
│   ├── catalogo.json              # inventario + clasificación + hashes
│   ├── extracted/<slug>/          # doc.md, figures.json, images/, state.json
│   ├── units/<slug>/              # manifest.json + una carpeta/archivo por unidad
│   ├── content/                   # ejercicios y soluciones JSON validados
│   ├── llm_cache/                 # respuestas LLM por hash de prompt (si se usan)
│   └── eym.sqlite                 # base de conocimiento (FTS5)
├── backend/                       # API (Escena B)
├── frontend/                      # interfaz web (Escena B)
└── docs/corpus/                   # esta arquitectura, inventario, esquema y progreso
```

## 6. Etapas del pipeline

Cada script acepta `--help`, imprime solo un resumen (contadores + rutas) y escribe sus resultados en disco.

### Etapa 0 — Inventario (`00_inventario.py`)

- **Entrada:** carpeta fuente `EYM-20261216T210421Z-1-001/EYM/` (solo lectura).
- **Hace:** recorre archivos, calcula SHA-256, detecta duplicados exactos por hash y **casi duplicados por texto** (para PDFs: normalizar espacios del texto extraído y comparar similitud/token-set; p. ej. las guías de `V2/Lab` respecto a `Guías de lab`), extrae metadatos del PDF (páginas, TOC, chars en muestra, imágenes, dibujos vectoriales, ¿cifrado?), clasifica (tabla de la sección 4), deriva `slug` estable (`kebab-case` del nombre sin acentos) y `kind` (`libro`, `presentacion`, `clase`, `guia_lab`, `rubrica`, `discusion`, `repaso`, `evaluacion`, `imagen`).
- **Salida:** `data/catalogo.json` (lista de documentos canónicos con `hash`, `source_path`, `kind`, `pages`, `clase`, `toc`, `duplicates`, `casi_duplicados`, `estado: "pendiente"`) y resumen en `docs/corpus/progreso.md`.
- **Aceptación:** todo archivo fuente aparece una vez (como canónico, duplicado exacto o casi duplicado); los duplicados quedan mapeados a su canónico; ninguno se copia ni modifica aún.

### Etapa 1 — Normalización de fuentes

- Copia los únicos a `data/raw/<grupo>/<slug>.pdf` (o `.jpg`); los JPEG se convierten a PNG para OCR si hace falta.
- No se toca el original. `data/raw/` queda en `.gitignore`.
- **Aceptación:** `data/raw/` contiene exactamente los documentos únicos del catálogo.

### Etapa 2 — Extracción a Markdown + figuras (`10_extraer.py`)

Comando: `python pipeline/10_extraer.py --doc <slug>` (o `--solo-pendientes`, `--tipo <kind>`, `--limite N`).

1. **Router por página:** por cada página se consulta la clase; se despacha al extractor del nivel correspondiente.
2. **Nivel 0 (digital_texto):**
   - `pymupdf4llm.to_markdown(doc, pages=[n], page_chunks=True, write_images=False, use_ocr=False)` o `page.get_text("blocks")` ordenado por `(y, x)`.
   - **Tablas:** si la página contiene tablas (detectadas por `page.find_tables()`, tabla Markdown o `kind == "rubrica"`), se delega automáticamente a **Microsoft MarkItDown** (`markitdown[pdf]`, 0 tokens) y se registra `"table_extractor": "markitdown"` en `state.json` (ADR-009).
   - Figuras raster: `page.get_images(full=True)` → extraer, dedupe por hash MD5, filtrar `< 120×120 px` (iconos), convertir a RGB, guardar en `images/`.
   - Figuras vectoriales: `page.get_drawings()` agrupado por cercanía; si el cúmulo es grande (> umbral), renderizar el rectángulo con `page.get_pixmap(clip=rect, dpi=150)` y guardar como PNG. **Importante en diapositivas**, donde `get_images()` no ve los diagramas vectoriales.
   - Insertar en el Markdown un marcador por figura: `![<caption>](images/<archivo>)` con el pie detectado en el bloque de texto más cercano (`Figura N.N`, `Fig. N`, `Tabla N`, o texto contiguo).
   - Ecuaciones: el nivel 0 conserva el texto tal cual. Se marca la página con `needs_formula=true` si hay indicios (símbolos `∫ Σ √ ∂ μ ε`, fuentes matemáticas, fracciones rotas) para pasarla al nivel 1.
3. **Subsistema mix, MinerU 4 opcional (`--usar-mineru`) y verificador de legibilidad:**
   - **Feature flag `--usar-mineru` (`pipeline/mineru_adaptador.py`):** MinerU 4 es estrictamente opcional y vive aislado en `.venv-mineru/` (sin `mineru` ni `torch` en `pyproject.toml`). Sin `--usar-mineru`, el pipeline nunca busca `mineru-kit`. Con `--usar-mineru`, valida `mineru-kit` al inicio (código `2` si falta), recorta un sub-PDF temporal solo con las páginas objetivo (`--mineru-solo-formulas` para enviar solo páginas `needs_formula=true`), ejecuta `mineru-kit parse --tier <flash|basic|standard|advanced> --format zip`, mapea las páginas a `<!-- page: N -->` y audita las fórmulas LaTeX con `validar_formulas_latex` (marcando `revisar` + `formula_warnings` si hay errores).
   - `pipeline/verificador.py` compara el Markdown extraído contra la capa de texto del PDF normal (`evaluar_legibilidad`), detectando corrupción (`cid:`, `\ufffd`), pérdida de cobertura o páginas sin texto.
   - En `mix` (por defecto), si una página falla legibilidad, tiene `needs_formula` o es `diapositiva_visual` / `escaneado` / `mixto`, escala automáticamente a `pipeline/marker_adapter.py` (`.venv-nivel1`). En `marker`, usa Marker como extractor principal y verifica contra el PDF normal.
   - Si tras Marker la página sigue ilegible, genera `revisar_nivel3.json`, `revisar_pages/pNNNN.png` y `revisar_manual.pdf` para transcripción asistida o revisión manual (Nivel 3).
   - Preferido: parser local de documentos (MinerU 4.x en CPU con `--tier basic` o `standard`, o Docling como alternativa) sobre el **rango de páginas** problemático, no necesariamente todo el libro.
   - Los parsers devuelven Markdown con LaTeX (`$...$`, `$$...$$`), tablas y figuras con página; se normaliza la salida al mismo formato que el nivel 0.
   - Si no hay parser instalado (disco/tiempo): render de página a PNG (`get_pixmap(dpi=200)`) + **RapidOCR** para texto; los recortes de fórmulas detectados se convierten con LaTeX-OCR si está disponible; si no, la página queda `revisar`.
4. **Nivel 2 (reparación):** OCR local sobre imagen completa o sobre recortes; LaTeX-OCR sobre recortes de fórmula; sin LLM.
5. **Nivel 3 (opcional, solo con aprobación):** enviar la imagen de la página fallida a un modelo de visión con un prompt fijo que devuelva JSON `{markdown, formulas, figures}`; se guarda en `data/llm_cache/` por hash de imagen. Tope por lote: 25 páginas; al agotarse, detener y reportar.
6. **Salida por documento:**
   ```text
   data/extracted/<slug>/
   ├── doc.md            # Markdown completo con <!-- page: N --> entre páginas
   ├── figures.json      # [{id, page, file, caption, bbox, kind: raster|vector, width, height}]
   ├── images/           # pNNNN_hash.ext
   └── state.json        # {hash, extractor_version, pages: {n: {nivel, estado, chars, needs_formula}}, updated_at}
   ```
   - `doc.md` debe ser reconstruible página a página; el estado se guarda por página para reanudar.
- **Aceptación:** 100 % de páginas con estado (`ok`, `revisar` o `error`); cada página tiene su marcador; ninguna figura huérfana; reejecutar no reprocesa páginas `ok` con el mismo hash.
- **No hacer:** no trocear por TOC aquí, no usar el TOC de diapositivas (1 marcador por lámina) como si fueran capítulos.

### Etapa 3 — Segmentación por unidades (`20_segmentar.py`)

Cada tipo de material tiene su propio segmentador; la unidad atómica cambia:

| `kind` | Unidad atómica | Regla |
|---|---|---|
| `libro` | Sección (p. ej. 3.2) | TOC del PDF (nivel 1/2) → si no hay TOC, regex de capítulos (`CAPÍTULO n`, `CHAPTER n`) y secciones (`n.m Título`). Front matter (prólogo, índice, apéndices) aparte. |
| `presentacion`, `clase` | Diapositiva; se agrupan por semana/unidad | Cortar por `<!-- page: N -->`; título = primer encabezado o texto principal de la lámina; no confiar en TOC por diapositiva. |
| `guia_lab` | Sección de la guía (objetivos, marco teórico, material, procedimiento, análisis, conclusiones) | Encabezados numerados o mayúsculas; si no, párrafos completos. |
| `rubrica` | Tabla/criterios | Extraer como tabla Markdown o JSON de criterios. |
| `discusion` / `repaso` | Problema numerado | Regex `^\d+\.\s` al inicio de párrafo; conservar figuras del problema. |
| `evaluacion` | Pregunta/sección según el examen | Igual que discusión; si es escaneado, tras OCR. |
| `imagen` | 1 unidad (la foto) | OCR/visión puntual. |

- **Salida:** `data/units/<slug>/manifest.json` + `data/units/<slug>/<unidad>.md` (encabezado con título, páginas, figuras) y un `units` global en la BD. Cada unidad tiene `id` estable `"{slug}::{jerarquía}"`, `title`, `pages:[ini,fin]`, `breadcrumb`, `figures`, `hash`.
- **Aceptación:** cada página del documento pertenece a exactamente una unidad (o queda listada como `ignorada`); sin unidades vacías; títulos legibles.

### Etapa 4 — Ejercicios y soluciones (`30_ejercicios.py`)

- **Entrada:** unidades de tipo problema/pregunta y, en libros, secciones con ejercicios al final.
- **Detección determinista primero:** numeración, etiquetas (`Problema`, `Ejercicio`, `Pregunta`, `Solución`, `Respuesta`, `Desarrollo`, `a)`, `b)`), y bloques de solución inmediatamente posteriores.
- **Uso de LLM (opcional y acotado):** solo cuando la heurística no separa enunciado/solución o hay que normalizar pasos. Se envía **una unidad o un lote de ejercicios ya recortado** (≤ ~6 000 tokens de entrada), con salida JSON estricta según `esquema-contenido.md`, validada por Pydantic; si falla, 1 reintento; caché por hash del prompt en `data/llm_cache/`.
- **Reglas:** nunca mandar un capítulo o libro completo; nunca pedir al LLM texto que ya está resuelto por regex; registrar `metodo: "regex" | "llm" | "manual"`.
- **Salida:** `data/content/<slug>.ejercicios.json` con `source` (doc, página, `bbox` si existe), `figuras`, `enunciado_md`, `solucion` (pasos con `latex` y `explicacion`) y `estado` (`completa`, `parcial`, `sin_solucion`).
- **Aceptación:** todos los ejercicios validan contra el esquema; los que no tienen solución en la fuente quedan `sin_solucion` (no se inventan).

### Etapa 5 — Indexación SQLite + FTS5 (`40_indexar.py`)

- **Tablas:** `documents`, `units`, `figures`, `exercises`, `solutions`, `exercises_fts` (FTS5, `unicode61 remove_diacritics 1`, columnas: título, breadcrumb, texto, tags), `ingest_runs`.
- **Incremental:** `UPSERT` por `id`/`hash`; borra solo lo que ya no existe para ese documento; `PRAGMA journal_mode=WAL; foreign_keys=ON`.
- **Rutas de imágenes:** `/media/<slug>/images/<archivo>` servidas por API o como estáticos.
- **Aceptación:** reindexar sin cambios no altera conteos; búsqueda con y sin tildes devuelve resultados; `PRAGMA integrity_check` = `ok`.

### Etapa 6 — Acceso de bajo costo (`kb.py` + API)

- **Agente:** CLI `kb.py` con salidas compactas y truncadas por defecto:
  - `kb.py buscar "<consulta>" [--doc slug] [--limit 5]` → lista de `{unit_id, titulo, doc, pagina, extracto}`.
  - `kb.py unidad <id> [--max-chars 4000]` → contenido de una unidad (recortado).
  - `kb.py ejercicio <id>` → JSON del ejercicio y su solución.
  - `kb.py indice <slug>` → solo títulos y páginas (mapa para ubicar una unidad).
- **Web:** API REST (`/api/books`, `/api/documents`, `/api/units/{id}`, `/api/search?q=`, `/api/exercises?unit=`, admin) sobre la misma BD.

### Etapa 7 — Control de calidad (`50_calidad.py`)

Métricas por documento (se anotan en `docs/corpus/progreso.md`): páginas totales vs. procesadas, % en cada nivel, páginas `revisar`/`error`, figuras con pie, fórmulas balanceadas (`$` pares, `\left`/`\right`, render de prueba con KaTeX), unidades vacías, ejercicios válidos y % con solución. Revisión humana por muestreo (2–3 páginas al azar por documento).

## 7. Contrato del ledger (`docs/corpus/progreso.md`)

- El agente **solo** lee el resumen y la fila del documento que va a procesar.
- Estados: `pendiente` → `extrayendo` → `extraido` → `segmentado` → `indexado` → `ok` (o `revisar` / `error`).
- Cada fila: `slug | kind | págs | clase | nivel | estado | unidades | ejercicios | notas`.
- Al cerrar una unidad se actualiza esa fila; nunca se reescribe toda la tabla a mano si se puede evitar.

## 8. Manejo de casos especiales

| Caso | Decisión |
|---|---|
| PDF con capa de texto pero fórmulas como vectorial (típico en libros de física) | Nivel 0 para el texto; detectar páginas con `needs_formula` y pasar **solo esas páginas** al nivel 1. |
| Libro de 800–900 pp | Procesar por capítulos (rangos de páginas); checkpoint por página; nunca cargar el libro entero en memoria del agente. |
| PDF cifrado / con contraseña | Registrar en el catálogo como `error: cifrado`; pedir al usuario. |
| Escaneo torcido o de baja calidad | Nivel 1; si la confianza OCR es baja, marcar `revisar` y contar para el tope del nivel 3. |
| Diapositivas con animaciones/objetos superpuestos | Renderizar la página (no solo extraer texto) y segmentar por página. |
| Foto de WhatsApp (JPEG) | Convertir, OCR/visión puntual; guardar como unidad de tipo `imagen`. |
| Pies de figura ausentes | `caption` = `""` y `caption_inferido: true`; la figura se mantiene en su página. |
| Duplicados exactos | Solo se procesa el canónico; los demás se referencian en `duplicates`. |
| Tablas complejas (rúbricas) | Tabla Markdown si es simple; JSON de celdas si el parser lo permite; si no, imagen + texto alternativo. |

## 9. Orden de implementación (resumen)

1. `comun.py` + `00_inventario.py` → catálogo y ledger reales.
2. `10_extraer.py` nivel 0 + figuras raster → probar con una discusión y una guía; luego con un libro digital.
3. `20_segmentar.py` para `discusion`, `guia_lab`, `presentacion` → validar con un archivo de cada tipo.
4. `40_indexar.py` + `kb.py` → búsqueda funcionando sobre lo ya extraído.
5. Nivel 1 (MinerU/Docling en venv aparte) solo si el usuario aprueba la descarga de modelos → diapositivas y escaneos.
6. `30_ejercicios.py` (heurística primero; LLM acotado después) y `50_calidad.py`.
7. Libros largos: procesar por capítulos al final, cuando los anteriores estén estables.

## 10. Modo texto provisional (puente mientras no exista el pipeline)

Mientras la Fase 1 siga pendiente y el agente necesite consultar el material sin abrir PDFs, existe un puente **provisional** de solo texto (ADR-007):

- **Script:** `python pipeline/modo_texto.py` (0 tokens de LLM, solo PyMuPDF). No modifica el corpus original ni escribe en `data/`.
- **Salida versionada:** `docs/corpus/texto/README.md` (índice) + un `.md` por documento canónico (60) con metadatos, SHA-256 de la fuente, marcas `<!-- page: N -->` y aviso explícito en páginas sin texto.
- **Qué extrae:** solo la capa de texto existente (incluidas las fórmulas que ya venían como texto). Omite cabeceras/pies repetidos y no guarda figuras, imágenes, OCR ni reconstrucción de fórmulas.
- **Limitaciones:** las presentaciones/clases pueden perder fórmulas vectoriales; `evaluaciones-eym-01-2025` y los 3 JPEG quedan `sin_texto` hasta el OCR/visión de la Fase 3. No sustituye al pipeline oficial ni cambia los estados del ledger (`docs/corpus/progreso.md`).
- **Uso por agentes:** buscar con `rg`/`grep` en `docs/corpus/texto/` y leer solo el fragmento necesario; no volcar archivos completos al chat.
