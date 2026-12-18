# Comandos y operación

> **Estado:** vigente (GitHub, pipeline Fases 1–2 y web Escena B implementados) · Última actualización: 2026-12-16

## Entorno (verificado)
- Python 3.12.5 / 3.13.5 · `uv` 0.13.1 · Node 26 · `sqlite3` CLI disponible (WinGet).
- Dependencias declaradas en `pyproject.toml` (`pymupdf`, `pymupdf4llm`, `markitdown[pdf]`, `pydantic`, `pillow`, `fastapi`, `uvicorn`, `jinja2`, `python-multipart`, `httpx`, `beautifulsoup4`, `markdown`, sin `torch`/`CUDA`) y grupo `dev` (`pytest`).
- Crear entorno virtual e instalar dependencias (incluido `pytest` en `dev`) desde la raíz del repo:

```powershell
uv sync --locked
# o manualmente en .venv:
# uv venv .venv
# .venv\Scripts\Activate.ps1
# uv pip install --python .venv\Scripts\python.exe -r pyproject.toml --group dev
```

- Pruebas unitarias locales (sin red, sin corpus original ni modelos pesados; también corren en CI vía `.github/workflows/ci.yml`):

```powershell
uv run pytest -v
# o directo con el intérprete del entorno:
.venv\Scripts\python.exe -m pytest -v
```

## Repositorio GitHub (configurado)

- **URL:** <https://github.com/ineedoritos/eym-simulcast> (`origin`, HTTPS; rama base `main`).
- **Flujo completo:** skill `flujo-github` (ramas, Conventional Commits, PRs con plantilla y prueba humana obligatoria, releases). Decisión: ADR-005 (actualizado 2026-12-16).
- **Issues y tareas de agentes:** skills `gestionar-issues` y `tareas-agentes`; protocolo en `docs/operacion/issues-y-tareas-agentes.md` (ADR-006).
- **Autenticación:** `gh auth status` (cuenta `ineedoritos`, credenciales en el keyring de Windows). Nunca guardar tokens en el repo.
- **Fuera de git (`.gitignore`):** `EYM-20261216T210421Z-1-001/`, `data/`, `*.sqlite*`, `.venv/`, `node_modules/`, `.env`.

```powershell
gh auth status
git switch main; git pull --ff-only origin main
git switch -c docs/mi-cambio
# editar, actualizar docs según actualizar-contexto, probar
git add <archivos>
git commit -m "docs(agentes): describe el cambio"
git push -u origin docs/mi-cambio
# cuerpo del PR con la plantilla: Qué cambia / Verificaciones automáticas o de agente /
# Guion de prueba E2E / Prueba humana (esta última se deja vacía para la persona)
gh pr create --base main --title "docs(agentes): describe el cambio" --body-file pr.md
gh pr checks --watch
# El merge lo hace una persona después de completar la prueba humana:
# gh pr merge --squash --delete-branch
git switch main; git pull --ff-only origin main
```

Plantilla de PR: `.github/pull_request_template.md`. Todo PR debe usar sus cuatro secciones; los agentes rellenan solo las tres primeras y dejan `Prueba humana (Human in the loop)` vacía (sin campos, sin casillas marcadas y sin evidencia). Ningún agente hace merge a `main`, activa auto-merge, hace push directo a `main` ni aprueba PRs; si hay un push posterior al SHA probado, la prueba humana queda vencida y debe repetirse. Si no hay CI configurado, la verificación es manual y se indica en el PR.

### Issues y Discussions (resumen)

```powershell
# Ver issues abiertas con sus bloqueos
gh issue list --state open --label agente --json number,title,blockedBy,blocking,url
gh issue view 12 --json number,title,state,issueType,labels,blockedBy,blocking,url

# Crear una issue de agente (el cuerpo sigue la plantilla del doc de issues)
gh issue create --title "..." --body-file issue.md --type Task --label agente --label "area:corpus"

# Dependencia: la 20 queda bloqueada por la 12
gh issue edit 20 --add-blocked-by 12

# Discussions de tareas (categoría General; una por issue con label agente)
gh discussion list --category "General" --json number,title,url,labels,closed
gh discussion create --category "General" --title "[Tarea #12] ..." --body-file discusion.md --label agente
gh discussion comment 12 --body "TOMO T1"
```

Detalle: `docs/operacion/issues-y-tareas-agentes.md`.

## Pipeline de corpus (Escena A)
```powershell
# Puente provisional de solo texto (0 tokens LLM): actualiza docs/corpus/texto/
python pipeline/modo_texto.py
python pipeline/modo_texto.py --doc discusion-01
python pipeline/modo_texto.py --help

# Etapa 0 (implementada): inventario y dedupe → data/catalogo.json
python pipeline/00_inventario.py
python pipeline/00_inventario.py --help

# Etapas 1–2 (implementadas, nivel 0 + mix con Marker): normalización a data/raw/ y extracción → data/extracted/<slug>/
python pipeline/10_extraer.py --solo-normalizar
python pipeline/10_extraer.py --doc discusion-01 --doc guia-lab-02
python pipeline/10_extraer.py --doc rubrica-lab-01 --estrategia mix
python pipeline/10_extraer.py --doc semana-01-ley-de-coulomb --estrategia marker --marker-mode fast
python pipeline/10_extraer.py --solo-pendientes --tipo guia_lab --limite 3
python pipeline/10_extraer.py --doc discusion-01 --forzar
# Regenerar data/ completa si fue borrada (inventario + normalización + extracción):
python pipeline/regenerar_data.py
python pipeline/regenerar_data.py --sin-extraer
# MinerU 4 opcional (detrás de feature flag --usar-mineru; requiere .venv-mineru o EYM_MINERU_BIN):
python pipeline/10_extraer.py --doc evaluaciones-eym-01-2025 --usar-mineru --mineru-tier standard
python pipeline/10_extraer.py --doc semana-01-ley-de-coulomb --usar-mineru --mineru-solo-formulas --mineru-tier basic
python pipeline/10_extraer.py --doc clase-1-s1 --usar-mineru --mineru-bin .\.venv-mineru\Scripts\mineru-kit.exe
# Instalación de .venv-mineru (laptop CPU sin GPU NVIDIA):
#   uv venv .venv-mineru --python 3.12
#   uv pip install --python .\.venv-mineru\Scripts\python.exe -U "mineru>=4.0,<5"
#   .\.venv-mineru\Scripts\mineru-kit.exe models download --tier standard --source huggingface
# En PC con GTX 1660 Ti (6 GB VRAM, sin vLLM): usar "mineru[torch]>=4.0,<5".
# Nota: si está instalado .venv-nivel1 con marker-pdf, --estrategia mix escala automáticamente
# páginas ilegibles, con fórmulas o diapositivas/escaneos; si siguen ilegibles genera revisar_manual.pdf.

# Etapas 3–7 (implementadas)
# Segmentación en unidades → data/units/<slug>/manifest.json + *.md
python pipeline/20_segmentar.py --doc discusion-01 --doc guia-lab-02
python pipeline/20_segmentar.py --todos

# Ejercicios y soluciones heurísticos (validados con Pydantic) → data/content/<slug>.ejercicios.json
python pipeline/30_ejercicios.py --doc discusion-01
python pipeline/30_ejercicios.py --todos

# Indexación SQLite + FTS5 incremental (WAL + foreign_keys) → data/eym.sqlite
python pipeline/40_indexar.py
python pipeline/40_indexar.py --doc discusion-01 --actualizar-ledger

# Control de calidad determinista (exit != 0 ante errores graves)
python pipeline/50_calidad.py --doc discusion-01 --json-out data/calidad.json
python pipeline/50_calidad.py

# Clases en video y escenas ManimCE (guiones, verificación, esqueletos y render)
python pipeline/60_videos.py estado-entorno
python pipeline/60_videos.py verificar --guion videos/guiones/discusion-01/problema-01-ej-01.md --duracion 270
# Voz TTS opcional sincronizada por etapa (requiere edge-tts en .venv-manim)
python pipeline/60_videos.py sintetizar-tts --narracion videos/guiones/discusion-01/problema-01-ej-01.narracion.json --salida-dir data/videos/_tts/discusion-01/problema_01_ej_01
python pipeline/60_videos.py adjuntar-guion --doc discusion-01 --exercise-id discusion-01::problema-01#ej-01 --guion videos/guiones/discusion-01/problema-01-ej-01.md --titulo "Cuantización de la carga en una moneda de cobre" --duracion 220 --indexar-bd
python pipeline/60_videos.py generar-escena --doc discusion-01 --exercise-id discusion-01::problema-01#ej-01
# Render local (requiere .venv-manim + ffmpeg + LaTeX; verificar espacio libre antes):
python pipeline/60_videos.py render --escena videos/escenas/discusion-01/problema_01_ej_01.py --clase ClaseCuantizacionCarga --calidad l
# Gate de revisión visual (extraer PNG por etapa para subagente o evaluar con VLM):
python pipeline/65_revisar_video_llm.py extraer --video data/videos/discusion-01/problema_01_ej_01.mp4 --tts-manifest data/videos/_tts/discusion-01/problema_01_ej_01/manifest.json --salida-dir data/videos/_qa/discusion-01/problema_01_ej_01
python pipeline/65_revisar_video_llm.py evaluar --frames-dir data/videos/_qa/discusion-01/problema_01_ej_01 --narracion videos/guiones/discusion-01/problema-01-ej-01.narracion.json --dry-run

# Consultas del agente (bajo costo, 0 PDFs abiertos)
python pipeline/kb.py buscar "coulomb" --limit 5
python pipeline/kb.py indice discusion-01
python pipeline/kb.py unidad discusion-01::problema-07 --max-chars 4000
python pipeline/kb.py ejercicio discusion-01::problema-07#ej-01
python pipeline/kb.py stats
```

## Backend y web local (Escena B) — implementado
```powershell
uv run uvicorn backend.app:app --reload --port 8000
# Abrir en navegador:
#   http://127.0.0.1:8000/           (Catálogo por unidades I–VI y por fuente)
#   http://127.0.0.1:8000/buscar     (Buscador global FTS5)
#   http://127.0.0.1:8000/ejercicios (Banco de ejercicios)
#   http://127.0.0.1:8000/progreso   (Progreso local en localStorage)
#   http://127.0.0.1:8000/nuevo      (Crear lección con vista previa KaTeX)
#   http://127.0.0.1:8000/ingestar   (Subir PDF/imágenes y scrapear URLs públicas)
```

## Variables de entorno (valores reales nunca en el repo)
- `EYM_DB_PATH` (por defecto `data/eym.sqlite`)
- `EYM_MEDIA_DIR` (por defecto `data/extracted`)
- `EYM_VIDEOS_DIR` (por defecto `data/videos`)
- `EYM_VISION_API_KEY` (solo si se activa el nivel 3 de visión por API)
Ver `.env.example`; `.env` está en `.gitignore`.

## Reglas de datos
- `data/` no se versiona (ver `.gitignore`).
- `EYM-20261216T210421Z-1-001/EYM/` es la fuente original: **solo lectura**, nunca se modifica.
- No instalar torch, modelos VLM ni paquetes pesados sin confirmar con el usuario.
