"""Utilidades comunes para el pipeline de extracción del corpus EYM.

Incluye resolución de rutas respecto a la raíz del repositorio, generación
determinista de slugs ASCII, cálculo de hashes SHA-256 y lectura/escritura de
archivos JSON y texto en UTF-8 sin BOM.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import unicodedata
from hashlib import sha256
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = REPO_ROOT / "EYM-20261216T210421Z-1-001" / "EYM"
DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
EXTRACTED_DIR = DATA_DIR / "extracted"
UNITS_DIR = DATA_DIR / "units"
CONTENT_DIR = DATA_DIR / "content"
LLM_CACHE_DIR = DATA_DIR / "llm_cache"
CATALOGO_PATH = DATA_DIR / "catalogo.json"
DB_PATH = DATA_DIR / "eym.sqlite"

_NO_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def resolver_ruta(ruta: str | Path, *, base: Path = REPO_ROOT) -> Path:
    """Resuelve una ruta relativa respecto a ``base`` (por defecto ``REPO_ROOT``)."""
    destino = Path(ruta)
    if destino.is_absolute():
        return destino.resolve()
    return (base / destino).resolve()


def slugify(texto: str) -> str:
    """Convierte ``texto`` en un slug ASCII ``kebab-case`` estable."""
    normalizado = unicodedata.normalize("NFKD", texto)
    sin_acentos = "".join(
        caracter for caracter in normalizado if not unicodedata.combining(caracter)
    )
    limpio = _NO_ALNUM_RE.sub("-", sin_acentos.lower()).strip("-")
    return limpio


def sha256_texto(texto: str) -> str:
    """Devuelve el hash SHA-256 hexadecimal en minúsculas de ``texto`` (UTF-8)."""
    return sha256(texto.encode("utf-8")).hexdigest()


def sha256_archivo(ruta: str | Path, *, chunk_size: int = 1024 * 1024) -> str:
    """Calcula el hash SHA-256 de un archivo leyéndolo por bloques."""
    path = Path(ruta)
    digest = sha256()
    with path.open("rb") as fh:
        while bloque := fh.read(chunk_size):
            digest.update(bloque)
    return digest.hexdigest()


def leer_json(ruta: str | Path) -> Any:
    """Lee un archivo JSON codificado en UTF-8 sin BOM."""
    path = Path(ruta)
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def escribir_json(ruta: str | Path, datos: Any, *, indent: int = 2) -> Path:
    """Escribe ``datos`` como JSON UTF-8 sin BOM de forma atómica."""
    path = Path(ruta)
    path.parent.mkdir(parents=True, exist_ok=True)
    contenido = json.dumps(datos, ensure_ascii=False, indent=indent) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(contenido)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return path


def escribir_texto(ruta: str | Path, contenido: str) -> Path:
    """Escribe texto UTF-8 sin BOM creando directorios padre si faltan."""
    path = Path(ruta)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contenido, encoding="utf-8", newline="\n")
    return path
