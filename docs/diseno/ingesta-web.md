# Ingesta y scraping desde la web (`/ingestar`)

> **Estado:** vigente · Última actualización: 2026-12-16 · Detalla el flujo de Escena B definido en `planear-web` (ADR-008).

## 1. Propósito
Permitir que el usuario incorpore material nuevo desde la interfaz local —subiendo archivos (**PDF, PNG, JPEG**) o pegando **URLs web** para extraer su contenido— reutilizando el mismo pipeline de la Escena A (`data/raw/` → `data/eym.sqlite`) sin duplicar lógica ni pasar por un panel admin.

## 2. Flujo A — Subida de archivos (PDF e imágenes)
1. **Formulario (`POST /api/ingest/file`):** recibe archivo, `kind` (`libro`, `presentacion`, `clase`, `guia_lab`, `rubrica`, `discusion`, `repaso`, `evaluacion`, `imagen`), `collection` (carpeta lógica destino, p. ej. `libros`, `mock-eym`, o una carpeta nueva definida por el usuario), unidad temática opcional y título opcional.
2. **Validación y guardado:** verifica extensión y tamaño; calcula `sha256` y verifica en `data/catalogo.json` / `data/eym.sqlite` si ya existe (si es duplicado exacto, avisa y no reprocesa). Guarda el archivo en `data/raw/<grupo>/<slug>.<ext>`. Nunca modifica `EYM-20261216T210421Z-1-001/EYM/`.
3. **Ejecución en segundo plano:** registra un trabajo en `ingest_runs` y ejecuta en orden:
   - Extracción (`10_extraer`): nivel 0 (PyMuPDF4LLM) por defecto; si detecta `diapositiva_visual` o `escaneado` y el nivel 1 no está instalado, deja las páginas marcadas `revisar` para no bloquear el servidor.
   - Segmentación (`20_segmentar`) → Ejercicios heurísticos (`30_ejercicios`) → Indexación incremental (`40_indexar`) → Calidad (`50_calidad`).
4. **Libros largos (700–900 pp.):** si supera un umbral de páginas (p. ej. > 100 pp.), la subida lo registra en `data/raw/libros/` y permite lanzar la extracción por rango de páginas/capítulos o desde CLI (`pipeline/10_extraer.py --doc <slug>`) para cuidar RAM y disco.

## 3. Flujo B — Scraping de URLs web
1. **Formulario (`POST /api/ingest/url`):** recibe URL (`http://` o `https://`), `kind` (por defecto `recurso_web` o `leccion`), unidad temática (I–VI) y título opcional.
2. **Captura y limpieza:** descarga la página con timeout acotado y límite de tamaño, extrae el contenido principal (artículo/sección), convierte a **Markdown + LaTeX** y descarga imágenes referenciadas a `data/extracted/<slug>/images/`. Guarda `source_url` y fecha de captura en los metadatos para trazabilidad.
3. **Indexación:** segmenta por encabezados, detecta ejercicios si los hay e indexa en `data/eym.sqlite` (FTS5) igual que un documento del corpus.
4. **Límites:** solo páginas HTML públicas accesibles directamente (no evade CAPTCHAs, muros de pago ni logins externos).

## 4. Seguimiento en la UI (`/ingestar`)
- **Cola de trabajos (`GET /api/ingest/jobs`):** lista trabajos recientes con estado (`en_cola` → `guardando` → `extrayendo` → `segmentando` → `indexando` → `ok` | `revisar` | `error`), etapa actual, contadores (páginas/unidades/ejercicios) y enlace directo a la lección o libro resultante.
- **Actualización ligera:** polling con HTMX cada 2–3 s únicamente mientras existan trabajos activos.

## 5. Operación local
- Corre nativamente en `localhost` sin login ni contraseñas.
- Todo archivo subido o scrapeado vive en `data/` (excluido de Git por `.gitignore`).
