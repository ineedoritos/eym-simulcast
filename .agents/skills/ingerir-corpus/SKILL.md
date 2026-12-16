---
name: ingerir-corpus
description: "Ejecuta o implementa el pipeline de ingesta del corpus EYM de principio a fin: inventariar, extraer texto/fórmulas/figuras de PDFs, presentaciones, escaneos y libros largos, segmentar por unidades, extraer ejercicios con soluciones e indexar en SQLite. Úsala cuando haya que procesar, resumir, buscar o incorporar material de la materia. No usar para editar la web (escena B) ni para preguntas generales de Electricidad y Magnetismo."
---

# Ingerir corpus EYM (Escena A)

Especificación completa: `docs/corpus/arquitectura-extraccion.md`. Esquema de salida: `docs/corpus/esquema-contenido.md`. Estado por documento: `docs/corpus/progreso.md`.

## Reglas que no se negocian

- **Nunca leas un PDF, un libro completo ni `extracted_raw.json`.** Solo el ledger, manifiestos compactos y la unidad objetivo (por rango de líneas).
- **Si el pipeline aún no está y solo necesitas consultar texto:** usa `docs/corpus/texto/README.md` + el `.md` del slug (puente provisional de solo texto, ADR-007). Para regenerarlo: `python pipeline/modo_texto.py`; no confundir con la extracción oficial ni cambiar estados del ledger por ello.
- La extracción la hacen los scripts de `pipeline/` y escriben a `data/`; a la consola solo van contadores y rutas.
- Caché por hash: no se reprocesa lo que ya está `ok` para el mismo hash y versión de extractor.
- Si un script aún no existe, impleméntalo según la etapa correspondiente de la especificación y pruébalo con **1 documento pequeño** antes de lanzarlo a libros de 700–900 páginas.
- No instales torch, VLMs ni modelos pesados sin confirmación del usuario (disco libre ~18 GB).

## Flujo operativo

1. **Contexto:** sigue la skill `contexto-proyecto`. Lee la sección "Resumen" de `docs/corpus/progreso.md` y solo la fila del documento a procesar.
2. **Inventario (etapa 0):** `python pipeline/00_inventario.py` → actualiza `data/catalogo.json` y el resumen de `progreso.md`. Si el documento no aparece, se registra primero.
3. **Elegir extractor** según la clasificación del catálogo:
   - `digital_texto` (guías, rúbricas, discusiones, exámenes digitales, libros con capa de texto) → **Nivel 0** `pymupdf4llm`.
   - `diapositiva_visual` (presentaciones/clases: poco texto, muchas figuras vectoriales) → **Nivel 1** MinerU o Docling local en CPU, o render por página + OCR local si no está instalado.
   - `escaneado` (0 chars/pág., p. ej. `Evaluaciones EYM 01-2025.pdf`) → **Nivel 1** OCR local; si la calidad es baja, marcar para Nivel 3 (visión API) con tope de presupuesto.
   - `imagen` (JPEG de trabajos) → OCR/visión puntual.
4. **Extraer (etapa 2):** `python pipeline/10_extraer.py --doc <slug>` (o `--tipo`/`--lote`). Salida en `data/extracted/<slug>/`: `doc.md` con `<!-- page: N -->`, `figures.json`, `images/`, `state.json`.
5. **Segmentar (etapa 3):** `python pipeline/20_segmentar.py --doc <slug>` → unidades atómicas según el tipo de material (sección de libro, diapositiva, guía, problema, pregunta) en `data/units/<slug>/`.
6. **Ejercicios y soluciones (etapa 4):** `python pipeline/30_ejercicios.py --doc <slug>`. Primero heurística/regex; LLM solo por lotes pequeños con esquema JSON estricto, validación y caché (`data/llm_cache/`). Nunca mandes un capítulo entero si supera ~6 000 tokens de entrada.
7. **Indexar (etapa 5):** `python pipeline/40_indexar.py` → `data/eym.sqlite` (FTS5, incremental, idempotente).
8. **Verificar (etapa 7):** `python pipeline/50_calidad.py --doc <slug>` y actualiza la fila en `docs/corpus/progreso.md` (estado, unidades, incidencias).

## Consultas del agente (bajo costo)

Una vez indexado, consulta con el CLI compacto o SQL de una línea (nunca vuelques tablas completas):

```bash
python pipeline/kb.py buscar "ley de gauss" --limit 5
python pipeline/kb.py unidad <id>
python pipeline/kb.py ejercicio <id>
```

Pide solo las columnas necesarias y limita filas (`LIMIT 5`). Para leer una unidad, pide su rango de líneas.

## Cierre

Informa en pocas líneas: documento(s), estado, nº de unidades/ejercicios/figuras, incidencias y siguiente paso. Si detectas una regla o caso nuevo que se repite, propón actualizar `docs/corpus/arquitectura-extraccion.md` y `docs/corpus/progreso.md`.
