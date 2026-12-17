"""Adaptador para ejecutar datalab-to/marker desde el entorno aislado .venv-nivel1."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from pipeline.comun import REPO_ROOT


def localizar_marker_single(repo_root: Path = REPO_ROOT) -> Path | None:
    """Devuelve la ruta al ejecutable ``marker_single`` si está disponible."""
    candidatos = [
        repo_root / ".venv-nivel1" / "Scripts" / "marker_single.exe",
        repo_root / ".venv-nivel1" / "bin" / "marker_single",
    ]
    for ruta in candidatos:
        if ruta.is_file():
            return ruta
    en_path = shutil.which("marker_single")
    return Path(en_path) if en_path else None


def extraer_pagina_marker(
    pdf_path: Path,
    page_index: int,
    *,
    mode: str = "fast",
    repo_root: Path = REPO_ROOT,
    timeout_s: int = 240,
) -> str | None:
    """Ejecuta ``marker_single`` sobre una página (base 0) y devuelve el Markdown."""
    exe = localizar_marker_single(repo_root=repo_root)
    if exe is None or not pdf_path.is_file():
        return None

    with tempfile.TemporaryDirectory(prefix="eym_marker_") as tmp_dir:
        out_dir = Path(tmp_dir)
        cmd = [
            str(exe),
            str(pdf_path),
            "--page_range",
            str(page_index),
            "--output_format",
            "markdown",
            "--mode",
            mode,
            "--disable_image_extraction",
            "--disable_multiprocessing",
            "--output_dir",
            str(out_dir),
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

        if proc.returncode != 0:
            return None

        md_files = list(out_dir.rglob("*.md"))
        if not md_files:
            return None
        contenido = md_files[0].read_text(encoding="utf-8", errors="replace").strip()
        return contenido or None
