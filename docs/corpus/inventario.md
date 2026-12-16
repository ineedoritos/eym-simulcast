# Inventario del corpus EYM

> **Estado:** vigente · Última actualización: 2026-12-16 · Fuente: `EYM-20261216T210421Z-1-001/EYM/` (solo lectura)
> Análisis hecho con PyMuPDF sobre los PDFs y SHA-256 sobre todos los archivos.
> **72 PDFs + 4 JPEG** → 65 PDFs únicos por hash + 3 JPEG únicos por hash → al descontar 8 guías de `V2/Lab` con texto casi idéntico a las de `Guías de lab/`, quedan **60 documentos canónicos (57 PDFs + 3 JPEG)**.

## 1. Resumen por grupo

| Grupo | Docs canónicos | `kind` | Páginas (rango) | Texto/pág. (muestra) | Clase | Nivel de extracción |
|---|---|---|---|---|---|---|
| `Discusiones/` (N1–N6) | 6 | `discusion` | 4–10 | ~2 000–2 500 | `digital_texto` | 0 |
| `Guías de lab/` (1–9) | 9 | `guia_lab` | 4–7 | ~1 800–2 900 | `digital_texto` | 0 |
| `V2/Lab/Guia N/RUBRICA*.pdf` | 9 | `rubrica` | 2 c/u | ~1 200–1 800 | `digital_texto` | 0 |
| `Presentaciones/` (semanas 1–17; faltan algunas) | 13 | `presentacion` | 12–39 | 214–484 | `diapositiva_visual` | 1 |
| `V2/Teórico/` clases | 17 | `clase` | 7–37 | 58–275 | `diapositiva_visual` | 1 |
| `V2/Teórico/Guías/` repasos (Parcial I y II) | 2 | `repaso` | 1 c/u | 177–221 | `revisar` (probable visual) | 1 si hace falta |
| `Parciales teóricos/Evaluaciones EYM 01-2025.pdf` | 1 | `evaluacion` | 40 | **~0 (8 chars en total)** | `escaneado` | 1 (OCR) → 3 si falla |
| `Trabajos autónomos/Parcial IV/*.jpeg` | 3 | `imagen` | 1 c/u | — | `imagen` | OCR/visión puntual |
| **Libros de texto (por incorporar)** | — | `libro` | **700–900** | por confirmar | por confirmar | 0 + nivel 1 por páginas con fórmulas |

## 2. Duplicados exactos por hash (8 archivos; se ignora la copia)

| Canónico | Duplicado |
|---|---|
| `Discusiones/DISCUSION N1 - EYM.pdf` | `V2/Teórico/Guías/DISCUSION N1 - EYM.pdf` |
| `Discusiones/DISCUSIÓN N2 - EYM.pdf` | `V2/Teórico/Guías/DISCUSIÓN N2 - EYM.pdf` |
| `Discusiones/DISCUSIÓN N3 - EYM.pdf` | `V2/Teórico/Guías/DISCUSIÓN N3 - EYM.pdf` |
| `Discusiones/DISCUSIÓN N4 - EYM.pdf` | `V2/Teórico/Guías/DISCUSIÓN N4 - EYM.pdf` |
| `Discusiones/DISCUSION N5 - EYM.pdf` | `V2/Teórico/Guías/DISCUSION N5 - EYM.pdf` |
| `Discusiones/DISCUSION N6 - EYM.pdf` | `V2/Teórico/Guías/DISCUSION N6 - EYM.pdf` |
| `Guías de lab/GUIA DE  LABORATORIO 1.pdf` | `V2/Lab/Guia 1/GUIA 1.pdf` |
| `Trabajos autónomos/Parcial IV/WhatsApp Image 2026-10-30 at 5.47.34 PM.jpeg` | `... at 5.47.34 dPM.jpeg` |

## 3. Casi duplicados por texto (8 archivos; no se reprocesan)

Las guías de `V2/Lab/Guia 2..9` tienen el mismo texto que `Guías de lab/GUIA DE LABORATORIO 2..9` tras normalizar espacios (similitud ≥ 0.993). Se conserva como canónico el de `Guías de lab/` y las copias de `V2/Lab` se marcan como `casi_duplicado` en el catálogo. Las únicas diferencias detectadas están en las guías 5 y 8 (pocos caracteres). Las **rúbricas** de `Guia 1..9` sí son documentos únicos.

## 4. Hallazgos que condicionan la extracción

- **No hay libros todavía en la carpeta.** Las presentaciones citan como bibliografía a Serway/Jewett, Sears/Zemansky y Resnick/Halliday/Krane. Cuando se agreguen, van a `data/raw/libros/` y se procesan con el mismo pipeline (sección 6 de `arquitectura-extraccion.md`).
- **Presentaciones y clases son visuales:** poco texto por lámina, muchas figuras vectoriales (`get_drawings`) y algunas imágenes embebidas. PyMuPDF plano se pierde la mayoría del contenido; necesitan nivel 1 (parser de documentos local) o render + OCR.
- **Las presentaciones traen un marcador de TOC por lámina.** No usar el TOC como capítulos: segmentar por página/diapositiva.
- **`Evaluaciones EYM 01-2025.pdf` es escaneado puro** (40 páginas, 8 caracteres extraíbles): requiere OCR local.
- **Los 3 JPEG canónicos de `Trabajos autónomos/Parcial IV`** son fotos de WhatsApp: OCR/visión puntual.
- **Guías, rúbricas y discusiones** son el mejor punto de partida: texto digital limpio, pocas páginas, con tablas y ejercicios. Sirven para validar el pipeline antes de tocar libros largos.

## 5. Cobertura temática observada (unidades de la materia)

U1 Campo eléctrico y ley de Gauss · U2 Potencial eléctrico · U3 Capacitancia y dieléctricos · U4 Corriente eléctrica y circuitos CD · U5 Campo magnético · U6 Inducción electromagnética y circuitos CA.
