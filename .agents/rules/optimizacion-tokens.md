---
trigger: model_decision
description: "Aplica al ingerir o extraer libros, presentaciones, guías, rúbricas, discusiones, evaluaciones o imágenes del corpus EYM hacia Markdown, JSON o la base de conocimiento. Define cómo trabajar con muy pocos tokens."
---

# Optimización de tokens en el corpus

## Regla de oro
El agente **nunca** lee PDFs crudos, `extracted_raw.json`, ni el texto completo de un libro o capítulo. La extracción pesada la hacen scripts deterministas y locales; el agente solo lee manifiestos compactos, fragmentos pequeños y resultados ya validados.

## Reglas

1. **Scripts primero, LLM después.** Prohibido pegar contenido de un PDF en el chat para "que el modelo lo procese". Si un paso se puede resolver con regex, PyMuPDF, SQLite o un parser local, se resuelve con script.
2. **Salida a archivo, no a consola.** Los scripts escriben en `data/` y en consola imprimen solo un resumen (contadores y rutas). Nada de volcar Markdown, JSON completos ni páginas enteras.
3. **Caché por hash.** Toda extracción se guarda indexada por SHA-256 del archivo + versión del extractor. Si el hash no cambió, no se repite.
4. **Una unidad a la vez.** Al trabajar con un documento se lee únicamente su fila del ledger y la unidad objetivo (capítulo, diapositiva, ejercicio), por rango de líneas. Nunca dos capítulos largos en el mismo turno.
5. **Lecturas acotadas.** Usa `offset`/`limit` o `head`/`grep` para leer un archivo; si un doc supera ~300 líneas, lee solo lo necesario.
6. **Presupuesto de visión/API.** Si se usa un modelo de visión por API como último recurso, se hace por página individual, con caché del resultado y un tope explícito (por defecto **máx. 25 páginas por lote**); al agotarlo, detente y reporta.
7. **Cascada de extracción.** Nivel 0 PyMuPDF4LLM (digital) → Nivel 1 Docling/MinerU local CPU solo para páginas difíciles (diapositivas, escaneos, fórmulas) → Nivel 2 OCR/fórmula local (RapidOCR / LaTeX-OCR) → Nivel 3 visión por API solo si el usuario lo aprueba.
8. **Cierra cada unidad** actualizando `docs/corpus/progreso.md` (o el ledger que lo sustituya) con estado y ruta de salida.
9. **Resúmenes cortos.** Al reportar al usuario: qué se procesó, cuántas unidades, incidencias y siguiente comando. Máximo unas pocas líneas por documento.
10. **Sin instalaciones pesadas por iniciativa propia.** No instalar torch, modelos VLM ni paquetes grandes sin confirmar (disco libre limitado). Preferir ONNX/CPU y lo ya instalado (`pymupdf`, `pymupdf4llm`, `onnxruntime`, `pillow`, `pydantic`).
