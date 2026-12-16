# Corpus EYM en texto plano (modo provisional)

> **Estado:** provisional · Generado por `pipeline/modo_texto.py` · **No editar a mano** (reejecutar el script).
> **Qué es:** un `.md` por documento canónico con la capa de texto extraída localmente (PyMuPDF, 0 tokens de LLM). Sin figuras ni fórmulas reconstruidas; solo se conserva el texto y las fórmulas que ya venían como texto.
> **Qué no es:** el pipeline oficial de la Fase 1 (ver `docs/corpus/arquitectura-extraccion.md`). No hay OCR, segmentación por unidades, ejercicios estructurados ni SQLite/FTS5.

## Cómo usarlo (agentes)

- Busca por slug o tema con `grep`/`rg` dentro de `docs/corpus/texto/` antes de abrir nada más.
- Cada archivo tiene metadatos arriba y marcas `<!-- page: N -->` para citar la página de origen.
- Las páginas sin texto (escaneos, JPEG) llevan un aviso explícito; no contienen contenido inventado.
- Para el detalle oficial y el estado real de ingesta, usa `docs/corpus/progreso.md`.

## Resumen

| Métrica | Valor |
|---|---|
| Documentos canónicos | 60 |
| Páginas | 731 |
| Caracteres de texto | 296223 |
| Texto completo | 44 |
| Texto parcial (algunas páginas sin texto) | 12 |
| Sin texto extraíble (pendiente OCR/visión) | 4 |

## Índice por tipo

### `discusion` (6)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `discusion-01` | 10 | 14488 | `completo` | [discusion-01.md](discusion-01.md) |
| `discusion-02` | 6 | 8410 | `completo` | [discusion-02.md](discusion-02.md) |
| `discusion-03` | 6 | 9150 | `completo` | [discusion-03.md](discusion-03.md) |
| `discusion-04` | 6 | 6926 | `completo` | [discusion-04.md](discusion-04.md) |
| `discusion-05` | 6 | 8171 | `completo` | [discusion-05.md](discusion-05.md) |
| `discusion-06` | 4 | 6456 | `completo` | [discusion-06.md](discusion-06.md) |

### `guia_lab` (9)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `guia-lab-01` | 7 | 14089 | `completo` | [guia-lab-01.md](guia-lab-01.md) |
| `guia-lab-02` | 5 | 8733 | `completo` | [guia-lab-02.md](guia-lab-02.md) |
| `guia-lab-03` | 5 | 13182 | `completo` | [guia-lab-03.md](guia-lab-03.md) |
| `guia-lab-04` | 6 | 10828 | `completo` | [guia-lab-04.md](guia-lab-04.md) |
| `guia-lab-05` | 5 | 9392 | `completo` | [guia-lab-05.md](guia-lab-05.md) |
| `guia-lab-06` | 6 | 10067 | `completo` | [guia-lab-06.md](guia-lab-06.md) |
| `guia-lab-07` | 4 | 6705 | `completo` | [guia-lab-07.md](guia-lab-07.md) |
| `guia-lab-08` | 7 | 17432 | `completo` | [guia-lab-08.md](guia-lab-08.md) |
| `guia-lab-09` | 6 | 9767 | `completo` | [guia-lab-09.md](guia-lab-09.md) |

### `rubrica` (9)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `rubrica-lab-01` | 2 | 2835 | `completo` | [rubrica-lab-01.md](rubrica-lab-01.md) |
| `rubrica-lab-02` | 2 | 3018 | `completo` | [rubrica-lab-02.md](rubrica-lab-02.md) |
| `rubrica-lab-03` | 2 | 2446 | `completo` | [rubrica-lab-03.md](rubrica-lab-03.md) |
| `rubrica-lab-04` | 2 | 2675 | `completo` | [rubrica-lab-04.md](rubrica-lab-04.md) |
| `rubrica-lab-05` | 2 | 2969 | `completo` | [rubrica-lab-05.md](rubrica-lab-05.md) |
| `rubrica-lab-06` | 2 | 2990 | `completo` | [rubrica-lab-06.md](rubrica-lab-06.md) |
| `rubrica-lab-07` | 2 | 2431 | `completo` | [rubrica-lab-07.md](rubrica-lab-07.md) |
| `rubrica-lab-08` | 2 | 3148 | `completo` | [rubrica-lab-08.md](rubrica-lab-08.md) |
| `rubrica-lab-09` | 2 | 1997 | `completo` | [rubrica-lab-09.md](rubrica-lab-09.md) |

### `presentacion` (13)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `semana-01-ley-de-coulomb` | 39 | 16847 | `completo` | [semana-01-ley-de-coulomb.md](semana-01-ley-de-coulomb.md) |
| `semana-02-campo-electrico` | 19 | 4652 | `completo` | [semana-02-campo-electrico.md](semana-02-campo-electrico.md) |
| `semana-03-campo-electrico-cont` | 12 | 4545 | `completo` | [semana-03-campo-electrico-cont.md](semana-03-campo-electrico-cont.md) |
| `semana-04-dipolo-flujo-gauss` | 26 | 7416 | `completo` | [semana-04-dipolo-flujo-gauss.md](semana-04-dipolo-flujo-gauss.md) |
| `semana-05-potencial-cargas-puntuales` | 20 | 5779 | `completo` | [semana-05-potencial-cargas-puntuales.md](semana-05-potencial-cargas-puntuales.md) |
| `semana-07-potencial-distribucion-equipotenciales` | 16 | 3555 | `completo` | [semana-07-potencial-distribucion-equipotenciales.md](semana-07-potencial-distribucion-equipotenciales.md) |
| `semana-08-capacitancia-c-eq` | 31 | 8568 | `completo` | [semana-08-capacitancia-c-eq.md](semana-08-capacitancia-c-eq.md) |
| `semana-10-corriente-resistencias` | 21 | 6186 | `completo` | [semana-10-corriente-resistencias.md](semana-10-corriente-resistencias.md) |
| `semana-11-fem-circuitos-cd` | 17 | 2596 | `completo` | [semana-11-fem-circuitos-cd.md](semana-11-fem-circuitos-cd.md) |
| `semana-12-circuitos-rc` | 19 | 4403 | `completo` | [semana-12-circuitos-rc.md](semana-12-circuitos-rc.md) |
| `semana-13-campo-magnetico` | 26 | 3930 | `completo` | [semana-13-campo-magnetico.md](semana-13-campo-magnetico.md) |
| `semana-14-fuentes-m-biot-savart` | 15 | 3167 | `completo` | [semana-14-fuentes-m-biot-savart.md](semana-14-fuentes-m-biot-savart.md) |
| `semana-16-17-faraday-lenz-fem-mov` | 31 | 5302 | `completo` | [semana-16-17-faraday-lenz-fem-mov.md](semana-16-17-faraday-lenz-fem-mov.md) |

### `clase` (17)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `clase-1-s1` | 15 | 2753 | `completo` | [clase-1-s1.md](clase-1-s1.md) |
| `clase-2-s1` | 16 | 3777 | `completo` | [clase-2-s1.md](clase-2-s1.md) |
| `clase-1-s2` | 10 | 1869 | `completo` | [clase-1-s2.md](clase-1-s2.md) |
| `clase-2-s2` | 7 | 954 | `parcial` | [clase-2-s2.md](clase-2-s2.md) |
| `clase-1-2-s3` | 7 | 807 | `completo` | [clase-1-2-s3.md](clase-1-2-s3.md) |
| `clase-1-2-s4` | 21 | 5885 | `completo` | [clase-1-2-s4.md](clase-1-2-s4.md) |
| `clase-1-2-semana-05` | 20 | 3292 | `parcial` | [clase-1-2-semana-05.md](clase-1-2-semana-05.md) |
| `clase-1-semana-06` | 10 | 1213 | `parcial` | [clase-1-semana-06.md](clase-1-semana-06.md) |
| `clase-energia-potencial-semana-07` | 37 | 5854 | `parcial` | [clase-energia-potencial-semana-07.md](clase-energia-potencial-semana-07.md) |
| `clase-capacitores-i-semana-08` | 13 | 670 | `parcial` | [clase-capacitores-i-semana-08.md](clase-capacitores-i-semana-08.md) |
| `clase-capacitores-ii-semana-10` | 14 | 2391 | `parcial` | [clase-capacitores-ii-semana-10.md](clase-capacitores-ii-semana-10.md) |
| `clase-corriente-fem-semana-11` | 23 | 2169 | `parcial` | [clase-corriente-fem-semana-11.md](clase-corriente-fem-semana-11.md) |
| `clase-1-2-semana-12` | 18 | 1537 | `parcial` | [clase-1-2-semana-12.md](clase-1-2-semana-12.md) |
| `clase-1-2-semana-14` | 28 | 3417 | `parcial` | [clase-1-2-semana-14.md](clase-1-2-semana-14.md) |
| `clase-1-2-semana-16` | 21 | 2211 | `parcial` | [clase-1-2-semana-16.md](clase-1-2-semana-16.md) |
| `clase-1-semana-17` | 16 | 795 | `parcial` | [clase-1-semana-17.md](clase-1-semana-17.md) |
| `clase-ampere-faraday-i-semana-17` | 11 | 1003 | `parcial` | [clase-ampere-faraday-i-semana-17.md](clase-ampere-faraday-i-semana-17.md) |

### `repaso` (2)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `repaso-parcial-1` | 1 | 168 | `completo` | [repaso-parcial-1.md](repaso-parcial-1.md) |
| `repaso-parcial-2` | 1 | 207 | `completo` | [repaso-parcial-2.md](repaso-parcial-2.md) |

### `evaluacion` (1)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `evaluaciones-eym-01-2025` | 40 | 0 | `sin_texto` | [evaluaciones-eym-01-2025.md](evaluaciones-eym-01-2025.md) |

### `imagen` (3)

| slug | páginas | caracteres | estado | archivo |
|---|---:|---:|---|---|
| `trabajo-parcial-4-img-01` | 1 | 0 | `sin_texto` | [trabajo-parcial-4-img-01.md](trabajo-parcial-4-img-01.md) |
| `trabajo-parcial-4-img-02` | 1 | 0 | `sin_texto` | [trabajo-parcial-4-img-02.md](trabajo-parcial-4-img-02.md) |
| `trabajo-parcial-4-img-03` | 1 | 0 | `sin_texto` | [trabajo-parcial-4-img-03.md](trabajo-parcial-4-img-03.md) |
