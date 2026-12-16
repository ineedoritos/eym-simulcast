# Esquema de contenido del corpus EYM

> **Estado:** vigente (v1) · Última actualización: 2026-12-16
> Lo usan `20_segmentar.py`, `30_ejercicios.py`, `40_indexar.py`, la API y la web. Cualquier cambio aquí se refleja en `arquitectura-extraccion.md` y en el código.

## 1. Identificadores

| Entidad | Formato | Ejemplo |
|---|---|---|
| Documento (`doc`) | kebab-case ASCII estable | `semana-01-ley-de-coulomb`, `discusion-01`, `guia-lab-03`, `libro-sears-fisica-universitaria-v1` |
| Unidad | `<doc>::<ruta-unidad>` | `semana-01-ley-de-coulomb::slide-012`, `discusion-01::problema-07`, `libro-...::cap-01/sec-1-3` |
| Ejercicio | `<unit_id>#ej-NN` | `discusion-01::problema-07#ej-01` |
| Figura | `<doc>:fig:<página>:<n>` | `semana-01-ley-de-coulomb:fig:12:1` |

Reglas de slug: minúsculas, sin tildes, solo `[a-z0-9-]`, sin artículos innecesarios; una vez asignado **no cambia** (si cambia el título, se conserva el slug).

## 2. Documento (`catalogo.json`)

```json
{
  "slug": "semana-01-ley-de-coulomb",
  "kind": "presentacion",
  "title": "Semana 1 — Ley de Coulomb",
  "source_path": "EYM-20261216T210421Z-1-001/EYM/Presentaciones/Semana 1 - Ley de Coulomb.pdf",
  "raw_path": "data/raw/presentaciones/semana-01-ley-de-coulomb.pdf",
  "sha256": "…",
  "pages": 39,
  "clase": "diapositiva_visual",
  "nivel": 1,
  "toc": [{ "level": 1, "title": "Portada", "page": 1 }],
  "duplicates": [],
  "estado": "pendiente"
}
```

`kind` ∈ `libro | presentacion | clase | guia_lab | rubrica | discusion | repaso | evaluacion | imagen`.
`clase` ∈ `digital_texto | diapositiva_visual | escaneado | mixto | imagen`.
`estado` ∈ `pendiente | extrayendo | extraido | segmentado | indexado | ok | revisar | error`.

## 3. Unidad / lección (`manifest.json`)

```json
{
  "id": "discusion-01::problema-07",
  "doc": "discusion-01",
  "kind": "discusion",
  "order": 7,
  "title": "Problema 7 — Esferas de plata",
  "breadcrumb": ["Discusión N1 — EYM", "Unidad I: Campo eléctrico y ley de Gauss", "Problema 7"],
  "pages": [2, 2],
  "markdown_file": "data/units/discusion-01/007-problema-07.md",
  "figures": [],
  "temas": ["ley-de-coulomb", "carga-electrica"],
  "hash": "sha256:…"
}
```

- `markdown_file`: Markdown limpio de la unidad; empieza con `# {title}`; las figuras se referencian como `![{caption}](../../extracted/<doc>/images/<archivo>)` o vía `figures`.
- `temas`: etiquetas de tema en kebab-case (taxonomía libre, se normaliza en la BD).
- `order`: orden global dentro del documento (para navegación anterior/siguiente).

## 4. Figura (`figures.json`)

```json
{
  "id": "semana-01-ley-de-coulomb:fig:12:1",
  "doc": "semana-01-ley-de-coulomb",
  "page": 12,
  "file": "images/p0012_img01_ab12cd34ef.png",
  "url": "/media/semana-01-ley-de-coulomb/images/p0012_img01_ab12cd34ef.png",
  "kind": "vector",
  "caption": "Figura 1.3: Fuerza entre dos cargas puntuales",
  "caption_inferido": false,
  "bbox": [72.0, 180.5, 420.0, 380.0],
  "width": 696,
  "height": 399
}
```

`kind` ∈ `raster | vector | pagina_completa`. `caption_inferido: true` cuando no había pie y se dejó vacío o genérico.

## 5. Ejercicio con solución (`data/content/<doc>.ejercicios.json`)

```json
{
  "id": "discusion-01::problema-07#ej-01",
  "doc": "discusion-01",
  "unit_id": "discusion-01::problema-07",
  "numero": "7",
  "titulo": "Esferas de plata",
  "enunciado_md": "Dos pequeñas esferas de plata, cada una de $100\\,\\mathrm{g}$, están separadas $1.0\\,\\mathrm{m}$. Calcule…",
  "figuras": [],
  "temas": ["ley-de-coulomb"],
  "dificultad": null,
  "source": { "doc": "discusion-01", "page": 2, "bbox": null },
  "solucion": {
    "estado": "completa",
    "respuesta_final_latex": "F = 9.0\\times 10^{-3}\\,\\mathrm{N}",
    "pasos": [
      {
        "n": 1,
        "titulo": "Datos",
        "latex": "m = 100\\,\\mathrm{g},\\quad r = 1.0\\,\\mathrm{m}",
        "explicacion": "Se convierten las unidades al SI antes de sustituir."
      },
      {
        "n": 2,
        "titulo": "Ley de Coulomb",
        "latex": "F = k_e\\,\\frac{|q_1 q_2|}{r^2}",
        "explicacion": "Se aplica la ley de Coulomb para dos cargas puntuales."
      }
    ]
  },
  "metodo": "regex",
  "hash": "sha256:…"
}
```

- `solucion.estado` ∈ `completa | parcial | sin_solucion`. Si es `completa` o `parcial`, `pasos` no puede estar vacío. Si es `sin_solucion`, `pasos: []` y `respuesta_final_latex: null`.
- `metodo` ∈ `regex | llm | manual`.
- `dificultad` ∈ `null | basica | intermedia | avanzada` (no inventar: `null` si la fuente no lo indica).

## 6. Convenciones Markdown y LaTeX (render KaTeX)

- **Matemática en línea:** `$...$`. **Matemática en bloque:** `$$...$$` en líneas propias. Prohibido `\(...\)` y `\[...\]` en el contenido.
- Macros permitidas: las estándar de KaTeX (`\frac`, `\sqrt`, `\vec`, `\hat`, `\int`, `\sum`, `\partial`, `\times`, `\cdot`, `\left( … \right)`, `\begin{aligned}…\end{aligned}`, `\text{…}`).
- **Unidades** en romanas con espacio fino: `9.0\,\mathrm{N}`, `\mu\mathrm{C}`, `\mathrm{V/m}`, `\Omega\cdot\mathrm{m}`.
- Escapa `%` como `\%` y un dólar literal como `\$`. No dejes `$` impares ni `\left` sin `\right`.
- Figuras: `![{caption}](ruta)`. Si no hay pie, deja `caption` vacío en `figures.json`; no inventes texto.
- Encabezados: la unidad empieza con `# {title}`; dentro, `##` y `###`. No uses `#` para otra cosa.
- No incluyas HTML crudo salvo `<mark>` proveniente de resaltados de búsqueda (solo en respuestas de la API).

## 7. Validación

- Todo JSON se valida con modelos **Pydantic v2** en `pipeline/esquemas.py`; si un registro falla, no se indexa y se registra en el reporte de calidad.
- Chequeos de fórmula: `$` en cantidad par, `\left` ↔ `\right` balanceados, sin `\begin` sin `\end`. El script de calidad intenta renderizar con KaTeX (Node) o reporta las cadenas sospechosas.
- Los IDs son únicos y estables; reindexar con el mismo contenido produce exactamente los mismos IDs (idempotencia).
