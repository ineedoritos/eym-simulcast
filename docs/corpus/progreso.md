# Progreso de ingesta del corpus (ledger)

> **Cómo leerlo (agentes):** lee solo este resumen y la fila del documento que vas a procesar. No releas la tabla completa si no es necesario.
> **Cómo actualizarlo:** cambia solo la fila del documento afectado y el contador del resumen. Estados: `pendiente → extrayendo → extraido → segmentado → indexado → ok` (o `revisar` / `error`).
> Generado por el análisis inicial del 2026-12-16. Los scripts de la etapa 0 crearán `data/catalogo.json` como fuente para el detalle fino.
> **Puente provisional de solo texto (ADR-007):** `docs/corpus/texto/README.md` tiene el texto extraído de los 60 canónicos (sin figuras ni OCR). No cambia los estados oficiales de este ledger; los documentos con `sin_texto` allí son `evaluaciones-eym-01-2025` y los 3 JPEG.

## Resumen

| Estado | Docs |
|---|---|
| `pendiente` | 36 |
| `extraido` | 0 |
| `indexado` | 24 |
| `ok` | 0 |
| `revisar` / `error` | 0 |

Reparto: 6 discusiones · 9 guías de lab · 9 rúbricas · 13 presentaciones · 17 clases · 2 repasos · 1 evaluación escaneada · 3 imágenes · **0 libros (por incorporar, 700–900 pp c/u)**.
Aparte: 8 duplicados exactos y 8 casi duplicados por texto (ignorados; ver final).

## Discusiones (`Discusiones/`)

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| discusion-01 | discusion | 10 | digital_texto | 0 | indexado | 47 unidades, 47 ejercicios, 16 figuras |
| discusion-02 | discusion | 6 | digital_texto | 0 | indexado | 33 unidades, 33 ejercicios, 10 figuras |
| discusion-03 | discusion | 6 | digital_texto | 0 | indexado | 27 unidades, 27 ejercicios, 8 figuras |
| discusion-04 | discusion | 6 | digital_texto | 0 | indexado | 32 unidades, 32 ejercicios, 7 figuras |
| discusion-05 | discusion | 6 | digital_texto | 0 | indexado | 32 unidades, 32 ejercicios, 8 figuras |
| discusion-06 | discusion | 4 | digital_texto | 0 | indexado | 18 unidades, 18 ejercicios, 6 figuras |

## Guías de laboratorio (`Guías de lab/`)

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| guia-lab-01 | guia_lab | 7 | digital_texto | 0 | indexado | 24 unidades, 3 ejercicios, 21 figuras |
| guia-lab-02 | guia_lab | 5 | digital_texto | 0 | indexado | 14 unidades, 4 ejercicios, 21 figuras |
| guia-lab-03 | guia_lab | 5 | digital_texto | 0 | indexado | 19 unidades, 4 ejercicios, 6 figuras |
| guia-lab-04 | guia_lab | 6 | digital_texto | 0 | indexado | 14 unidades, 6 ejercicios, 18 figuras |
| guia-lab-05 | guia_lab | 5 | digital_texto | 0 | indexado | 20 unidades, 7 ejercicios, 10 figuras |
| guia-lab-06 | guia_lab | 6 | digital_texto | 0 | indexado | 14 unidades, 6 ejercicios, 14 figuras |
| guia-lab-07 | guia_lab | 4 | digital_texto | 0 | indexado | 17 unidades, 5 ejercicios, 17 figuras |
| guia-lab-08 | guia_lab | 7 | digital_texto | 0 | indexado | 23 unidades, 3 ejercicios, 21 figuras |
| guia-lab-09 | guia_lab | 6 | digital_texto | 0 | indexado | 19 unidades, 0 ejercicios, 14 figuras |

## Rúbricas (`V2/Lab/Guia N/RUBRICA*.pdf`)

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| rubrica-lab-01 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 7 figuras |
| rubrica-lab-02 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 5 figuras |
| rubrica-lab-03 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 5 figuras |
| rubrica-lab-04 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 7 figuras |
| rubrica-lab-05 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 4 figuras |
| rubrica-lab-06 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 6 figuras |
| rubrica-lab-07 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 6 figuras |
| rubrica-lab-08 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 4 figuras |
| rubrica-lab-09 | rubrica | 2 | digital_texto | 0 | indexado | 1 unidades, 0 ejercicios, 11 figuras |

## Presentaciones (`Presentaciones/`)

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| semana-01-ley-de-coulomb | presentacion | 39 | diapositiva_visual | 1 | pendiente | TOC = 1 entrada/lámina |
| semana-02-campo-electrico | presentacion | 19 | diapositiva_visual | 1 | pendiente | |
| semana-03-campo-electrico-cont | presentacion | 12 | diapositiva_visual | 1 | pendiente | |
| semana-04-dipolo-flujo-gauss | presentacion | 26 | diapositiva_visual | 1 | pendiente | |
| semana-05-potencial-cargas-puntuales | presentacion | 20 | diapositiva_visual | 1 | pendiente | |
| semana-07-potencial-distribucion-equipotenciales | presentacion | 16 | diapositiva_visual | 1 | pendiente | |
| semana-08-capacitancia-c-eq | presentacion | 31 | diapositiva_visual | 1 | pendiente | |
| semana-10-corriente-resistencias | presentacion | 21 | diapositiva_visual | 1 | pendiente | |
| semana-11-fem-circuitos-cd | presentacion | 17 | diapositiva_visual | 1 | pendiente | |
| semana-12-circuitos-rc | presentacion | 19 | diapositiva_visual | 1 | pendiente | |
| semana-13-campo-magnetico | presentacion | 26 | diapositiva_visual | 1 | pendiente | |
| semana-14-fuentes-m-biot-savart | presentacion | 15 | diapositiva_visual | 1 | pendiente | |
| semana-16-17-faraday-lenz-fem-mov | presentacion | 31 | diapositiva_visual | 1 | pendiente | |

## Clases de teórico (`V2/Teórico/`)

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| clase-1-s1 | clase | 15 | diapositiva_visual | 1 | pendiente | |
| clase-2-s1 | clase | 16 | diapositiva_visual | 1 | pendiente | |
| clase-1-s2 | clase | 10 | diapositiva_visual | 1 | pendiente | |
| clase-2-s2 | clase | 7 | diapositiva_visual | 1 | pendiente | |
| clase-1-2-s3 | clase | 7 | diapositiva_visual | 1 | pendiente | |
| clase-1-2-s4 | clase | 21 | diapositiva_visual | 1 | pendiente | |
| clase-1-2-semana-05 | clase | 20 | diapositiva_visual | 1 | pendiente | |
| clase-1-semana-06 | clase | 10 | diapositiva_visual | 1 | pendiente | |
| clase-energia-potencial-semana-07 | clase | 37 | diapositiva_visual | 1 | pendiente | |
| clase-capacitores-i-semana-08 | clase | 13 | diapositiva_visual | 1 | pendiente | |
| clase-capacitores-ii-semana-10 | clase | 14 | diapositiva_visual | 1 | pendiente | |
| clase-corriente-fem-semana-11 | clase | 23 | diapositiva_visual | 1 | pendiente | |
| clase-1-2-semana-12 | clase | 18 | diapositiva_visual | 1 | pendiente | |
| clase-1-2-semana-14 | clase | 28 | diapositiva_visual | 1 | pendiente | |
| clase-1-2-semana-16 | clase | 21 | diapositiva_visual | 1 | pendiente | |
| clase-1-semana-17 | clase | 16 | diapositiva_visual | 1 | pendiente | |
| clase-ampere-faraday-i-semana-17 | clase | 11 | diapositiva_visual | 1 | pendiente | |

## Repasos, evaluaciones e imágenes

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| repaso-parcial-1 | repaso | 1 | revisar | 1 | pendiente | 1 pág., 177 chars: probablemente figuras/enunciados como imagen |
| repaso-parcial-2 | repaso | 1 | revisar | 1 | pendiente | 1 pág., 221 chars |
| evaluaciones-eym-01-2025 | evaluacion | 40 | escaneado | 1 | pendiente | ~0 texto (8 chars); OCR local; nivel 3 si falla |
| trabajo-parcial-4-img-01 | imagen | 1 | imagen | OCR | pendiente | JPEG WhatsApp |
| trabajo-parcial-4-img-02 | imagen | 1 | imagen | OCR | pendiente | JPEG WhatsApp |
| trabajo-parcial-4-img-03 | imagen | 1 | imagen | OCR | pendiente | JPEG WhatsApp |

## Libros de texto

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| (por incorporar) | libro | 700–900 c/u | por confirmar | 0 + 1 | — | Serway, Sears, Resnick… se añaden a `data/raw/libros/` |

## Duplicados ignorados (no procesar)

- **Exactos por hash (8 archivos):** 6 discusiones en `V2/Teórico/Guías/`, `V2/Lab/Guia 1/GUIA 1.pdf` y un JPEG repetido (`...5.47.34 PM.jpeg` / `...dPM.jpeg`). Detalle en `inventario.md` §2.
- **Casi duplicados por texto (8 archivos):** `V2/Lab/Guia 2..9/GUIA*.pdf` son la misma guía que `Guías de lab/GUIA DE LABORATORIO 2..9.pdf` (similitud ≥ 0.993; diferencias mínimas en guías 5 y 8). Detalle en `inventario.md` §3.
