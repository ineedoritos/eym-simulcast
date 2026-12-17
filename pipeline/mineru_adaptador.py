"""Adaptador aislado de MinerU 4 (Nivel 1) detrás de feature flag (--usar-mineru).

No importa ``mineru`` ni ``torch`` en el proceso principal: invoca ``mineru-kit``
como subproceso externo sobre un sub-PDF temporal con solo las páginas objetivo
y valida las fórmulas LaTeX devueltas.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf

from pipeline.comun import REPO_ROOT

TIERS_VALIDOS = ("flash", "basic", "standard", "advanced")
_BLOQUE_LATEX_RE = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)
_INLINE_LATEX_RE = re.compile(r"(?<!\\)\$(?!\$)([^\n$]+?)(?<!\\)\$")
_DOLAR_NO_ESCAPADO_RE = re.compile(r"(?<!\\)\$")
_LEFT_RE = re.compile(r"\\left(?![A-Za-z])")
_RIGHT_RE = re.compile(r"\\right(?![A-Za-z])")
_PAGE_MARKER_RE = re.compile(r"<!--\s*page:\s*(\d+)\s*-->")


class MinerUNoDisponibleError(RuntimeError):
    """Se lanza cuando se solicita --usar-mineru pero no existe el binario."""


@dataclass(frozen=True)
class ResultadoPaginaMinerU:
    """Resultado estructurado de una página procesada con MinerU 4."""

    pagina_original: int
    markdown: str
    formulas_detectadas: int
    formula_warnings: list[str]
    figuras: list[dict[str, Any]]
    tier: str


def resolver_binario_mineru(
    mineru_bin: str | Path | None = None, *, repo_root: Path = REPO_ROOT
) -> Path:
    """Resuelve el ejecutable ``mineru-kit`` según el orden de prioridad oficial."""
    if mineru_bin is not None:
        ruta = Path(mineru_bin)
        if ruta.is_file():
            return ruta
        raise MinerUNoDisponibleError(
            f"El binario indicado en --mineru-bin no existe: {ruta}. "
            "Crea .venv-mineru o verifica la ruta."
        )

    env_bin = os.environ.get("EYM_MINERU_BIN", "").strip()
    if env_bin:
        ruta_env = Path(env_bin)
        if ruta_env.is_file():
            return ruta_env
        raise MinerUNoDisponibleError(
            f"El binario indicado en EYM_MINERU_BIN no existe: {ruta_env}."
        )

    candidatos = [
        repo_root / ".venv-mineru" / "Scripts" / "mineru-kit.exe",
        repo_root / ".venv-mineru" / "bin" / "mineru-kit",
    ]
    for candidato in candidatos:
        if candidato.is_file():
            return candidato

    en_path = shutil.which("mineru-kit")
    if en_path:
        return Path(en_path)

    raise MinerUNoDisponibleError(
        "No se encontró 'mineru-kit'. Crea el entorno aislado .venv-mineru "
        "(uv venv .venv-mineru --python 3.12 && uv pip install --python "
        ".\\.venv-mineru\\Scripts\\python.exe -U \"mineru>=4.0,<5\") "
        "o define EYM_MINERU_BIN / --mineru-bin."
    )


def _llaves_balanceadas(expr: str) -> bool:
    """Verifica balance de ``{`` y ``}`` ignorando llaves escapadas."""
    profundidad = 0
    i = 0
    while i < len(expr):
        ch = expr[i]
        if ch == "\\" and i + 1 < len(expr):
            i += 2
            continue
        if ch == "{":
            profundidad += 1
        elif ch == "}":
            profundidad -= 1
            if profundidad < 0:
                return False
        i += 1
    return profundidad == 0


def _localizar_katex(repo_root: Path = REPO_ROOT) -> Path | None:
    """Devuelve el CLI de KaTeX si está disponible en el entorno."""
    candidatos = [
        repo_root / "node_modules" / ".bin" / "katex.cmd",
        repo_root / "node_modules" / ".bin" / "katex",
    ]
    for c in candidatos:
        if c.is_file():
            return c
    en_path = shutil.which("katex")
    return Path(en_path) if en_path else None


def _extraer_formulas(markdown: str) -> list[tuple[str, bool]]:
    """Extrae pares ``(formula, es_bloque)`` de ``markdown``."""
    formulas: list[tuple[str, bool]] = []
    sin_bloques = markdown
    for match in _BLOQUE_LATEX_RE.finditer(markdown):
        formulas.append((match.group(1).strip(), True))
    sin_bloques = _BLOQUE_LATEX_RE.sub(" ", sin_bloques)
    for match in _INLINE_LATEX_RE.finditer(sin_bloques):
        formulas.append((match.group(1).strip(), False))
    return formulas


def validar_formulas_latex(
    markdown: str, *, repo_root: Path = REPO_ROOT
) -> list[dict[str, str]]:
    """Audita expresiones ``$...$`` y ``$$...$$`` y devuelve errores detectados."""
    errores: list[dict[str, str]] = []

    sin_bloques = _BLOQUE_LATEX_RE.sub(" ", markdown)
    dolares_sueltos = len(_DOLAR_NO_ESCAPADO_RE.findall(sin_bloques))
    if dolares_sueltos % 2 != 0:
        errores.append(
            {
                "formula": "",
                "error": "Delimitadores '$' impares en el bloque Markdown.",
            }
        )

    katex_bin = _localizar_katex(repo_root=repo_root)
    for expr, es_bloque in _extraer_formulas(markdown):
        if not expr:
            continue
        if not _llaves_balanceadas(expr):
            errores.append({"formula": expr, "error": "Llaves '{' y '}' desbalanceadas."})
        n_left = len(_LEFT_RE.findall(expr))
        n_right = len(_RIGHT_RE.findall(expr))
        if n_left != n_right:
            errores.append(
                {
                    "formula": expr,
                    "error": f"Pares \\left ({n_left}) y \\right ({n_right}) desbalanceados.",
                }
            )
        if katex_bin is not None:
            args = [str(katex_bin)]
            if es_bloque:
                args.append("--display-mode")
            try:
                proc = subprocess.run(
                    args,
                    input=expr,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=5,
                    check=False,
                )
                if proc.returncode != 0:
                    msg = (proc.stderr or proc.stdout or "Error KaTeX").strip()
                    errores.append({"formula": expr, "error": f"KaTeX: {msg}"})
            except (OSError, subprocess.TimeoutExpired):
                pass

    return errores


def _texto_desde_middle_json(
    middle_data: dict[str, Any], mapa_paginas: dict[int, int]
) -> dict[int, str]:
    """Reconstruye Markdown por página original a partir de ``middle_json.json``."""
    por_pagina: dict[int, str] = {}
    pdf_info = middle_data.get("pdf_info")
    if not isinstance(pdf_info, list):
        return por_pagina

    for temp_idx, page_obj in enumerate(pdf_info):
        orig_page = mapa_paginas.get(temp_idx)
        if orig_page is None or not isinstance(page_obj, dict):
            continue
        partes: list[str] = []
        for block in page_obj.get("para_blocks", []) or page_obj.get("preproc_blocks", []):
            if not isinstance(block, dict):
                continue
            if isinstance(block.get("markdown"), str) and block["markdown"].strip():
                partes.append(block["markdown"].strip())
                continue
            lineas_txt: list[str] = []
            for line in block.get("lines", []):
                spans_txt = [
                    str(sp.get("content", ""))
                    for sp in line.get("spans", [])
                    if sp.get("content")
                ]
                if spans_txt:
                    lineas_txt.append("".join(spans_txt))
            if lineas_txt:
                partes.append(" ".join(lineas_txt).strip())
        if partes:
            por_pagina[orig_page] = "\n\n".join(partes)
    return por_pagina


def _dividir_markdown_por_paginas(
    markdown_total: str, mapa_paginas: dict[int, int]
) -> dict[int, str]:
    """Asigna ``markdown_total`` a sus páginas originales cuando no hay ``middle_json``."""
    if not mapa_paginas:
        return {}
    if len(mapa_paginas) == 1:
        orig = next(iter(mapa_paginas.values()))
        return {orig: markdown_total.strip()}

    marcadores = list(_PAGE_MARKER_RE.finditer(markdown_total))
    if marcadores:
        resultado: dict[int, str] = {}
        for i, match in enumerate(marcadores):
            num = int(match.group(1))
            orig = mapa_paginas.get(num - 1, mapa_paginas.get(num))
            if orig is None:
                continue
            ini = match.end()
            fin = marcadores[i + 1].start() if i + 1 < len(marcadores) else len(markdown_total)
            resultado[orig] = markdown_total[ini:fin].strip()
        if resultado:
            return resultado

    # Si no hay marcadores por página, asigna todo al primer índice del lote
    primera = mapa_paginas[0]
    return {primera: markdown_total.strip()}


def extraer_paginas_mineru(
    pdf_path: Path,
    page_indices: list[int],
    *,
    slug: str,
    images_dir: Path,
    tier: str = "standard",
    mineru_bin: str | Path | None = None,
    repo_root: Path = REPO_ROOT,
    timeout_s: int = 600,
) -> dict[int, ResultadoPaginaMinerU]:
    """Extrae un subconjunto de páginas con ``mineru-kit parse`` y valida LaTeX."""
    if not page_indices:
        return {}
    if tier not in TIERS_VALIDOS:
        raise ValueError(f"Tier MinerU inválido: {tier}")

    exe = resolver_binario_mineru(mineru_bin, repo_root=repo_root)
    indices_unicos = sorted(set(page_indices))
    mapa_paginas = {temp_i: orig_i + 1 for temp_i, orig_i in enumerate(indices_unicos)}

    with tempfile.TemporaryDirectory(prefix="eym_mineru_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        pdf_temporal = tmp_path / f"{slug}_subset.pdf"
        out_dir_temp = tmp_path / "salida"
        out_dir_temp.mkdir(parents=True, exist_ok=True)

        src = pymupdf.open(pdf_path)
        sub = pymupdf.open()
        try:
            for idx in indices_unicos:
                sub.insert_pdf(src, from_page=idx, to_page=idx)
            sub.save(pdf_temporal)
        finally:
            sub.close()
            src.close()

        cmd = [
            str(exe),
            "parse",
            str(pdf_temporal),
            "-o",
            str(out_dir_temp),
            "--tier",
            tier,
            "--format",
            "zip",
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            detalle = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"mineru-kit falló (código {proc.returncode}): {detalle}")

        extract_dir = tmp_path / "unzipped"
        extract_dir.mkdir(parents=True, exist_ok=True)
        zips = list(out_dir_temp.rglob("*.zip"))
        if zips:
            with zipfile.ZipFile(zips[0], "r") as zf:
                zf.extractall(extract_dir)
            raiz_salida = extract_dir
        else:
            raiz_salida = out_dir_temp

        md_files = list(raiz_salida.rglob("markdown.md")) or list(raiz_salida.rglob("*.md"))
        middle_files = list(raiz_salida.rglob("middle_json.json")) or list(
            raiz_salida.rglob("*_middle.json")
        )
        content_list_files = list(raiz_salida.rglob("*_content_list.json"))

        markdown_total = (
            md_files[0].read_text(encoding="utf-8", errors="replace") if md_files else ""
        )

        images_dir.mkdir(parents=True, exist_ok=True)
        figuras_copiadas: list[dict[str, Any]] = []
        primera_pag = mapa_paginas[0]
        reemplazos_img: dict[str, str] = {}
        for idx_img, img_path in enumerate(sorted(raiz_salida.rglob("images/*")), start=1):
            if not img_path.is_file():
                continue
            raw_bytes = img_path.read_bytes()
            digest = hashlib.md5(raw_bytes).hexdigest()[:10]
            rel_file = f"images/p{primera_pag:04d}_mineru{idx_img:02d}_{digest}{img_path.suffix}"
            (images_dir.parent / rel_file).write_bytes(raw_bytes)
            reemplazos_img[f"images/{img_path.name}"] = rel_file
            reemplazos_img[img_path.name] = rel_file
            figuras_copiadas.append(
                {
                    "id": f"{slug}:fig:{primera_pag}:{idx_img}",
                    "doc": slug,
                    "page": primera_pag,
                    "file": rel_file,
                    "url": f"/media/{slug}/{rel_file}",
                    "kind": "raster",
                    "caption": "",
                    "caption_inferido": True,
                    "bbox": [0.0, 0.0, 0.0, 0.0],
                    "width": 0,
                    "height": 0,
                }
            )

        for orig_ref, nuevo_ref in reemplazos_img.items():
            if f"({orig_ref})" in markdown_total:
                markdown_total = markdown_total.replace(f"({orig_ref})", f"({nuevo_ref})")

        por_pagina: dict[int, str] = {}
        if middle_files:
            middle_data = json.loads(
                middle_files[0].read_text(encoding="utf-8", errors="replace")
            )
            por_pagina = _texto_desde_middle_json(middle_data, mapa_paginas)

        if not por_pagina and content_list_files:
            clist = json.loads(
                content_list_files[0].read_text(encoding="utf-8", errors="replace")
            )
            if isinstance(clist, list):
                bloques_por_pag: dict[int, list[str]] = {}
                for item in clist:
                    if not isinstance(item, dict):
                        continue
                    t_idx = item.get("page_idx")
                    if not isinstance(t_idx, int) or t_idx not in mapa_paginas:
                        continue
                    orig_p = mapa_paginas[t_idx]
                    txt = str(item.get("text") or item.get("latex") or "").strip()
                    if item.get("img_path"):
                        ref_img = reemplazos_img.get(
                            str(item["img_path"]), str(item["img_path"])
                        )
                        txt = f"![]({ref_img})"
                    if txt:
                        bloques_por_pag.setdefault(orig_p, []).append(txt)
                por_pagina = {p: "\n\n".join(parts) for p, parts in bloques_por_pag.items()}

        if not por_pagina and markdown_total.strip():
            por_pagina = _dividir_markdown_por_paginas(markdown_total, mapa_paginas)

        resultados: dict[int, ResultadoPaginaMinerU] = {}
        for orig_page in mapa_paginas.values():
            md_pag = por_pagina.get(orig_page, "")
            warnings_raw = validar_formulas_latex(md_pag, repo_root=repo_root)
            warnings = [
                f"{w['error']} ({w['formula'][:40]})" if w["formula"] else w["error"]
                for w in warnings_raw
            ]
            figs_pag = [f for f in figuras_copiadas if f["page"] == orig_page]
            resultados[orig_page] = ResultadoPaginaMinerU(
                pagina_original=orig_page,
                markdown=md_pag,
                formulas_detectadas=len(_extraer_formulas(md_pag)),
                formula_warnings=warnings,
                figuras=figs_pag,
                tier=tier,
            )
        return resultados
