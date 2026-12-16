#!/usr/bin/env python3
"""Modo texto provisional del corpus EYM.

Extrae SOLO la capa de texto de los 60 documentos canónicos (PDF/JPEG) usando
PyMuPDF, sin OCR, sin figuras y sin reconstruir fórmulas, y escribe un Markdown
por documento en `docs/corpus/texto/` para que el agente pueda consultarlos sin
abrir PDFs ni esperar al pipeline oficial de la Fase 1.

- 0 tokens de LLM: la extracción es local y determinista.
- No modifica el corpus original ni escribe en `data/`.
- Idempotente: solo reescribe archivos cuyo contenido cambió.

Uso:
    python pipeline/modo_texto.py
    python pipeline/modo_texto.py --fuente RUTA --salida RUTA
    python pipeline/modo_texto.py --doc discusion-01
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = REPO_ROOT / "EYM-20261216T210421Z-1-001" / "EYM"
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "corpus" / "texto"

# Manifiesto canónico (slug, kind, título, ruta relativa dentro de EYM/).
# Coincide con docs/corpus/inventario.md y docs/corpus/progreso.md.
MANIFIESTO: list[tuple[str, str, str, str]] = [
    # Discusiones (6)
    ("discusion-01", "discusion", "Discusión N1 — EYM", "Discusiones/DISCUSION N1 - EYM.pdf"),
    ("discusion-02", "discusion", "Discusión N2 — EYM", "Discusiones/DISCUSIÓN N2 - EYM.pdf"),
    ("discusion-03", "discusion", "Discusión N3 — EYM", "Discusiones/DISCUSIÓN N3 - EYM.pdf"),
    ("discusion-04", "discusion", "Discusión N4 — EYM", "Discusiones/DISCUSIÓN N4 - EYM.pdf"),
    ("discusion-05", "discusion", "Discusión N5 — EYM", "Discusiones/DISCUSION N5 - EYM.pdf"),
    ("discusion-06", "discusion", "Discusión N6 — EYM", "Discusiones/DISCUSION N6 - EYM.pdf"),
    # Guías de laboratorio (9)
    ("guia-lab-01", "guia_lab", "Guía de laboratorio 1", "Guías de lab/GUIA DE  LABORATORIO 1.pdf"),
    ("guia-lab-02", "guia_lab", "Guía de laboratorio 2", "Guías de lab/GUIA DE LABORATORIO 2.pdf"),
    ("guia-lab-03", "guia_lab", "Guía de laboratorio 3", "Guías de lab/GUIA DE LABORATORIO 3.pdf"),
    ("guia-lab-04", "guia_lab", "Guía de laboratorio 4", "Guías de lab/GUIA DE LABORATORIO  4.pdf"),
    ("guia-lab-05", "guia_lab", "Guía de laboratorio 5", "Guías de lab/GUIA DE LABORATORIO 5.pdf"),
    ("guia-lab-06", "guia_lab", "Guía de laboratorio 6", "Guías de lab/GUIA DE LABORATORIO 6.pdf"),
    ("guia-lab-07", "guia_lab", "Guía de laboratorio 7", "Guías de lab/GUIA DE LABORATORIO 7.pdf"),
    ("guia-lab-08", "guia_lab", "Guía de laboratorio 8", "Guías de lab/GUIA DE LABORATORIO 8.pdf"),
    ("guia-lab-09", "guia_lab", "Guía de laboratorio 9", "Guías de lab/GUIA DE LABORATORIO 9.pdf"),
    # Rúbricas (9)
    ("rubrica-lab-01", "rubrica", "Rúbrica de laboratorio 1", "V2/Lab/Guia 1/RUBRICA.pdf"),
    ("rubrica-lab-02", "rubrica", "Rúbrica de laboratorio 2", "V2/Lab/Guia 2/RUBRICA.pdf"),
    ("rubrica-lab-03", "rubrica", "Rúbrica de laboratorio 3", "V2/Lab/Guia 3/RUBRICA.pdf"),
    ("rubrica-lab-04", "rubrica", "Rúbrica de laboratorio 4", "V2/Lab/Guia 4/RUBRICA.pdf"),
    ("rubrica-lab-05", "rubrica", "Rúbrica de laboratorio 5", "V2/Lab/Guia 5/RUBRICA.pdf"),
    ("rubrica-lab-06", "rubrica", "Rúbrica de laboratorio 6", "V2/Lab/Guia 6/RUBRICA.pdf"),
    ("rubrica-lab-07", "rubrica", "Rúbrica de laboratorio 7", "V2/Lab/Guia 7/RUBRICA 7.pdf"),
    ("rubrica-lab-08", "rubrica", "Rúbrica de laboratorio 8", "V2/Lab/Guia 8/RUBRICA.pdf"),
    ("rubrica-lab-09", "rubrica", "Rúbrica de laboratorio 9", "V2/Lab/Guia 9/RUBRICA.pdf"),
    # Presentaciones (13)
    ("semana-01-ley-de-coulomb", "presentacion", "Semana 1 — Ley de Coulomb", "Presentaciones/Semana 1 - Ley de Coulomb.pdf"),
    ("semana-02-campo-electrico", "presentacion", "Semana 2 — Campo eléctrico", "Presentaciones/Semana 2 - Campo Eléctrico.pdf"),
    ("semana-03-campo-electrico-cont", "presentacion", "Semana 3 — Campo eléctrico (cont.)", "Presentaciones/Semana 3 Campo Eléctrico Cont.pdf"),
    ("semana-04-dipolo-flujo-gauss", "presentacion", "Semana 4 — Dipolo eléctrico, flujo y ley de Gauss", "Presentaciones/Semana 4 Dipolo Eléctrico - Flujo E - Ley de Gauss.pdf"),
    ("semana-05-potencial-cargas-puntuales", "presentacion", "Semana 5 — Potencial de cargas puntuales", "Presentaciones/Semana 5 Potencial E de Cargas Puntuales.pdf"),
    ("semana-07-potencial-distribucion-equipotenciales", "presentacion", "Semana 7 — Potencial de distribución y superficies equipotenciales", "Presentaciones/Semana 7 V de Distribución Homogenea y S Equipotenciales.pdf"),
    ("semana-08-capacitancia-c-eq", "presentacion", "Semana 8 — Capacitancia y capacitores equivalentes", "Presentaciones/Semana 8 Capacitancia y C Eq.pdf"),
    ("semana-10-corriente-resistencias", "presentacion", "Semana 10 — Corriente eléctrica y resistencias", "Presentaciones/Semana 10 Corriente Eléctrica y Resistencias.pdf"),
    ("semana-11-fem-circuitos-cd", "presentacion", "Semana 11 — FEM y circuitos de CD", "Presentaciones/Semana 11 FEM y Circuitos CD.pdf"),
    ("semana-12-circuitos-rc", "presentacion", "Semana 12 — Circuitos RC", "Presentaciones/Semana 12 Circuitos RC.pdf"),
    ("semana-13-campo-magnetico", "presentacion", "Semana 13 — Campo magnético", "Presentaciones/Semana 13 Campo Magnetico.pdf"),
    ("semana-14-fuentes-m-biot-savart", "presentacion", "Semana 14 — Fuentes de campo magnético y Biot-Savart", "Presentaciones/Semana 14 Fuentes de M y Biot-Savart.pdf"),
    ("semana-16-17-faraday-lenz-fem-mov", "presentacion", "Semana 16–17 — Faraday, Lenz y FEM de movimiento", "Presentaciones/Semana 16 y 17 Ley de Faraday, Lens y FEM de Mov.pdf"),
    # Clases de teórico (17)
    ("clase-1-s1", "clase", "Clase 1 — Semana 1", "V2/Teórico/EYM CLASE 1 S1.pdf"),
    ("clase-2-s1", "clase", "Clase 2 — Semana 1", "V2/Teórico/EYM CLASE 2 S1.pdf"),
    ("clase-1-s2", "clase", "Clase 1 — Semana 2", "V2/Teórico/EYM CLASE 1 S2.pdf"),
    ("clase-2-s2", "clase", "Clase 2 — Semana 2", "V2/Teórico/EYM CLASE 2 S2.pdf"),
    ("clase-1-2-s3", "clase", "Clases 1 y 2 — Semana 3", "V2/Teórico/CLASE 1 Y 2 S3 EYM.pdf"),
    ("clase-1-2-s4", "clase", "Clases 1 y 2 — Semana 4", "V2/Teórico/EYM CLASE 1 Y 2 S4.pdf"),
    ("clase-1-2-semana-05", "clase", "Clases 1 y 2 — Semana 5", "V2/Teórico/EYM CLASE 1 Y 2 SEMANA 5.pdf"),
    ("clase-1-semana-06", "clase", "Clase 1 — Semana 6", "V2/Teórico/EYM CLASE 1 SEMANA 6.pdf"),
    ("clase-energia-potencial-semana-07", "clase", "Energía y potencial eléctrico — Semana 7", "V2/Teórico/CLASES ENERGIA Y POTENCIAL ELECTRICO SEMANA 7.pdf"),
    ("clase-capacitores-i-semana-08", "clase", "Capacitores parte I — Semana 8", "V2/Teórico/CLASES CAPACITORES PARTE I SEMANA 8.pdf"),
    ("clase-capacitores-ii-semana-10", "clase", "Capacitores parte II — Semana 10", "V2/Teórico/CLASES CAPACITORES PARTE II SEMANA 10.pdf"),
    ("clase-corriente-fem-semana-11", "clase", "Corriente eléctrica y FEM — Semana 11", "V2/Teórico/CLASES CORRIENTE ELECTRICA Y FEM SEMANA 11.pdf"),
    ("clase-1-2-semana-12", "clase", "Clases 1 y 2 — Semana 12", "V2/Teórico/EYM CLASE 1 Y 2 SEMANA 12.pdf"),
    ("clase-1-2-semana-14", "clase", "Clases 1 y 2 — Semana 14", "V2/Teórico/EYM CLASES 1 Y 2 SEMANA 14.pdf"),
    ("clase-1-2-semana-16", "clase", "Clases 1 y 2 — Semana 16", "V2/Teórico/EYM CLASE 1 Y 2 SEMANA 16.pdf"),
    ("clase-1-semana-17", "clase", "Clase 1 — Semana 17", "V2/Teórico/EYM CLASE 1 SEMANA 17.pdf"),
    ("clase-ampere-faraday-i-semana-17", "clase", "Ley de Ampère y ley de Faraday (parte I) — Semana 17", "V2/Teórico/CONTINUACION LEY DE AMPERE Y LEY DE FARADAY PARTE I SEMANA 17.pdf"),
    # Repasos (2)
    ("repaso-parcial-1", "repaso", "Ejercicios de repaso — Parcial I", "V2/Teórico/Guías/EJERCICIOS REPASO PARCIAL I EYM.pdf"),
    ("repaso-parcial-2", "repaso", "Problemas de repaso — Parcial II", "V2/Teórico/Guías/PROBLEMAS REPASO PARCIAL II EYM.pdf"),
    # Evaluación escaneada (1)
    ("evaluaciones-eym-01-2025", "evaluacion", "Evaluaciones EYM 01-2025", "Parciales teóricos/Evaluaciones EYM 01-2025.pdf"),
    # Imágenes canónicas (3)
    ("trabajo-parcial-4-img-01", "imagen", "Trabajo autónomo Parcial IV — imagen 1", "Trabajos autónomos/Parcial IV/WhatsApp Image 2026-10-30 at 5.47.32 PM.jpeg"),
    ("trabajo-parcial-4-img-02", "imagen", "Trabajo autónomo Parcial IV — imagen 2", "Trabajos autónomos/Parcial IV/WhatsApp Image 2026-10-30 at 5.47.34 PM.jpeg"),
    ("trabajo-parcial-4-img-03", "imagen", "Trabajo autónomo Parcial IV — imagen 3", "Trabajos autónomos/Parcial IV/WhatsApp Image 2026-10-30 at 5.47.37 PlM.jpeg"),
]

ORDEN_KIND = [
    "discusion",
    "guia_lab",
    "rubrica",
    "presentacion",
    "clase",
    "repaso",
    "evaluacion",
    "imagen",
]


def limpiar_linea(linea: str) -> str:
    linea = linea.replace("\u00a0", " ").replace("\u00ad", "")
    linea = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", linea)
    return re.sub(r"[ \t]+", " ", linea).strip()


def limpiar_pagina(texto: str) -> list[str]:
    lineas = [limpiar_linea(l) for l in texto.splitlines()]
    salida: list[str] = []
    for linea in lineas:
        if linea == "" and (not salida or salida[-1] == ""):
            continue
        salida.append(linea)
    while salida and salida[-1] == "":
        salida.pop()
    return salida


def lineas_repetidas(paginas: list[list[str]], num_paginas: int) -> set[str]:
    """Detecta cabeceras/pies repetidos en la mayoría de páginas."""
    if num_paginas < 4:
        return set()
    contador: Counter[str] = Counter()
    for lineas in paginas:
        for linea in set(lineas):
            if 8 <= len(linea) <= 140:
                contador[linea] += 1
    umbral = max(3, int(num_paginas * 0.6 + 0.999))
    return {linea for linea, n in contador.items() if n >= umbral}


def extraer_documento(ruta: Path) -> tuple[list[list[str]], int, list[str]]:
    """Devuelve (páginas como líneas, nº páginas, líneas repetidas omitidas)."""
    if ruta.suffix.lower() == ".pdf":
        with pymupdf.open(ruta) as doc:
            paginas = [limpiar_pagina(pagina.get_text("text")) for pagina in doc]
        repetidas = lineas_repetidas(paginas, len(paginas))
        if repetidas:
            paginas = [[l for l in p if l not in repetidas] for p in paginas]
        return paginas, len(paginas), sorted(repetidas)
    # JPEG u otra imagen: sin capa de texto.
    return [[]], 1, []


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def construir_markdown(
    slug: str,
    kind: str,
    titulo: str,
    rel: str,
    ruta: Path,
    paginas: list[list[str]],
    repetidas: list[str],
) -> tuple[str, dict]:
    num_paginas = len(paginas)
    chars_por_pagina = [sum(len(l) for l in p) for p in paginas]
    chars_total = sum(chars_por_pagina)
    paginas_con_texto = sum(1 for c in chars_por_pagina if c > 0)
    if paginas_con_texto == 0:
        estado = "sin_texto"
    elif paginas_con_texto == num_paginas:
        estado = "completo"
    else:
        estado = "parcial"
    sha = sha256_archivo(ruta)

    lineas: list[str] = [
        f"# {slug} — {titulo}",
        "",
        f"> **Tipo:** `{kind}` · **Páginas:** {num_paginas} · **Caracteres de texto:** {chars_total} · **Estado:** `{estado}`",
        f"> **Fuente (no versionada):** `{rel}` · **SHA-256:** `{sha}`",
        "> **Modo provisional de solo texto:** extracción local con PyMuPDF (0 tokens de LLM), sin figuras ni reconstrucción de fórmulas; se conserva lo que está en la capa de texto. No sustituye al pipeline oficial de la Fase 1.",
    ]
    if repetidas:
        muestra = "; ".join(f"`{l}`" for l in repetidas[:5])
        if len(repetidas) > 5:
            muestra += f" (+{len(repetidas) - 5})"
        lineas.append(f"> **Cabeceras/pies repetidos omitidos:** {muestra}")
    lineas.append("")

    for i, bloque in enumerate(paginas, start=1):
        lineas.append(f"<!-- page: {i} -->")
        if bloque:
            lineas.extend(bloque)
        else:
            if ruta.suffix.lower() == ".pdf":
                lineas.append(
                    "> ⚠️ Página sin texto extraíble en la capa digital (probable imagen/escaneo). "
                    "Pendiente de OCR/visión; no se inventa contenido."
                )
            else:
                lineas.append(
                    "> ⚠️ Imagen (JPEG) sin capa de texto. Pendiente de OCR/visión; no se inventa contenido."
                )
        lineas.append("")

    meta = {
        "slug": slug,
        "kind": kind,
        "titulo": titulo,
        "rel": rel,
        "paginas": num_paginas,
        "chars": chars_total,
        "paginas_con_texto": paginas_con_texto,
        "estado": estado,
        "sha256": sha,
    }
    return "\n".join(lineas).rstrip() + "\n", meta


def construir_indice(metas: list[dict]) -> str:
    total_pag = sum(m["paginas"] for m in metas)
    total_chars = sum(m["chars"] for m in metas)
    con_texto = sum(1 for m in metas if m["estado"] == "completo")
    parcial = sum(1 for m in metas if m["estado"] == "parcial")
    sin_texto = sum(1 for m in metas if m["estado"] == "sin_texto")

    lineas = [
        "# Corpus EYM en texto plano (modo provisional)",
        "",
        "> **Estado:** provisional · Generado por `pipeline/modo_texto.py` · **No editar a mano** (reejecutar el script).",
        "> **Qué es:** un `.md` por documento canónico con la capa de texto extraída localmente (PyMuPDF, 0 tokens de LLM). Sin figuras ni fórmulas reconstruidas; solo se conserva el texto y las fórmulas que ya venían como texto.",
        "> **Qué no es:** el pipeline oficial de la Fase 1 (ver `docs/corpus/arquitectura-extraccion.md`). No hay OCR, segmentación por unidades, ejercicios estructurados ni SQLite/FTS5.",
        "",
        "## Cómo usarlo (agentes)",
        "",
        "- Busca por slug o tema con `grep`/`rg` dentro de `docs/corpus/texto/` antes de abrir nada más.",
        "- Cada archivo tiene metadatos arriba y marcas `<!-- page: N -->` para citar la página de origen.",
        "- Las páginas sin texto (escaneos, JPEG) llevan un aviso explícito; no contienen contenido inventado.",
        "- Para el detalle oficial y el estado real de ingesta, usa `docs/corpus/progreso.md`.",
        "",
        "## Resumen",
        "",
        "| Métrica | Valor |",
        "|---|---|",
        f"| Documentos canónicos | {len(metas)} |",
        f"| Páginas | {total_pag} |",
        f"| Caracteres de texto | {total_chars} |",
        f"| Texto completo | {con_texto} |",
        f"| Texto parcial (algunas páginas sin texto) | {parcial} |",
        f"| Sin texto extraíble (pendiente OCR/visión) | {sin_texto} |",
        "",
        "## Índice por tipo",
        "",
    ]

    for kind in ORDEN_KIND:
        grupo = [m for m in metas if m["kind"] == kind]
        if not grupo:
            continue
        lineas += [
            f"### `{kind}` ({len(grupo)})",
            "",
            "| slug | páginas | caracteres | estado | archivo |",
            "|---|---:|---:|---|---|",
        ]
        for m in grupo:
            lineas.append(
                f"| `{m['slug']}` | {m['paginas']} | {m['chars']} | `{m['estado']}` | [{m['slug']}.md]({m['slug']}.md) |"
            )
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def escribir_si_cambia(ruta: Path, contenido: str) -> bool:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.exists() and ruta.read_text(encoding="utf-8") == contenido:
        return False
    ruta.write_text(contenido, encoding="utf-8", newline="\n")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Genera Markdown de solo texto por documento canónico del corpus EYM (modo provisional)."
    )
    parser.add_argument("--fuente", type=Path, default=DEFAULT_SOURCE, help="Carpeta EYM/ del corpus original (solo lectura).")
    parser.add_argument("--salida", type=Path, default=DEFAULT_OUTPUT, help="Carpeta de salida de los .md (por defecto docs/corpus/texto).")
    parser.add_argument("--doc", action="append", default=None, help="Procesar solo este slug (repetible).")
    args = parser.parse_args(argv)

    if not args.fuente.is_dir():
        print(f"ERROR: no existe la carpeta fuente: {args.fuente}", file=sys.stderr)
        return 2

    seleccion = MANIFIESTO
    if args.doc:
        por_slug = {m[0]: m for m in MANIFIESTO}
        desconocidos = [s for s in args.doc if s not in por_slug]
        if desconocidos:
            print(f"ERROR: slugs desconocidos: {', '.join(desconocidos)}", file=sys.stderr)
            return 2
        seleccion = [por_slug[s] for s in args.doc]

    metas: list[dict] = []
    faltantes: list[str] = []
    for slug, kind, titulo, rel in seleccion:
        ruta = args.fuente / rel
        if not ruta.exists():
            faltantes.append(rel)
            continue
        paginas, _, repetidas = extraer_documento(ruta)
        md, meta = construir_markdown(slug, kind, titulo, rel, ruta, paginas, repetidas)
        meta["cambio"] = escribir_si_cambia(args.salida / f"{slug}.md", md)
        metas.append(meta)

    if faltantes:
        print("ERROR: faltan archivos del corpus:", file=sys.stderr)
        for rel in faltantes:
            print(f"  - {rel}", file=sys.stderr)
        return 1

    if not args.doc:
        # El índice siempre refleja los 60 canónicos.
        indice = construir_indice(metas)
        escribir_si_cambia(args.salida / "README.md", indice)

    cambios = sum(1 for m in metas if m["cambio"])
    print(
        f"Modo texto provisional: {len(metas)} documentos, "
        f"{sum(m['paginas'] for m in metas)} páginas, "
        f"{sum(m['chars'] for m in metas)} caracteres, "
        f"{cambios} archivos escritos/actualizados."
    )
    print(f"Salida: {args.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
