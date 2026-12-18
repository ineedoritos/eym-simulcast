#!/usr/bin/env python3
"""Etapa opcional del pipeline: evaluador LLM corto de calidad semántica.

Evalúa archivos ``doc.md`` extraídos en ``data/extracted/<slug>/doc.md`` usando
un endpoint compatible con OpenAI (por defecto **Google AI Studio / Gemini**).
Pide un JSON compacto (sin reescribir el documento) para gastar muy pocos
tokens de salida y recomendar una acción: ``ok``, ``revisar`` o ``escalar``.

Uso:
    python pipeline/55_evaluar_llm.py --doc discusion-01
    python pipeline/55_evaluar_llm.py --doc discusion-01 --dry-run
    python pipeline/55_evaluar_llm.py --json-out data/evaluacion_llm.json

Variables de entorno (o archivo ``.env`` en la raíz del repo):
    LLM_BASE_URL  (default: https://generativelanguage.googleapis.com/v1beta/openai)
    LLM_API_KEY   (obligatoria salvo con --dry-run)
    LLM_MODEL     (default: gemini-2.0-flash)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field, ValidationError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import EXTRACTED_DIR, REPO_ROOT, escribir_json

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-flash-lite-latest"
DEFAULT_MAX_CHARS = 100000

SYSTEM_PROMPT = (
    "Eres un evaluador estricto de calidad de extracción Markdown de apuntes y "
    "libros de Electricidad y Magnetismo (física universitaria). "
    "NO reescribas el documento. Responde ÚNICAMENTE con un objeto JSON válido "
    "con esta estructura exacta:\n"
    '{"estado": "ok|revisar|escalar", "puntaje": 1-10, '
    '"motivo": "frase breve", "secciones_malas": ["..."]}\n'
    "Criterios:\n"
    "- ok (8-10): texto claro, estructura legible, fórmulas íntegras.\n"
    "- revisar (5-7): detalles menores (pies faltantes, formato o cortes).\n"
    "- escalar (1-4): fórmulas rotas/perdidas, texto basura, OCR malo o muy incompleto."
)


class ResultadoEvaluacionLLM(BaseModel):
    """Salida estructurada y compacta del evaluador LLM."""

    estado: Literal["ok", "revisar", "escalar"]
    puntaje: int = Field(ge=1, le=10)
    motivo: str = Field(min_length=1, max_length=500)
    secciones_malas: list[str] = Field(default_factory=list, max_length=10)


def cargar_dotenv(ruta: Path = REPO_ROOT / ".env") -> None:
    """Carga variables KEY=VALUE desde ``.env`` sin sobrescribir el entorno."""
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        texto = linea.strip()
        if not texto or texto.startswith("#") or "=" not in texto:
            continue
        clave, valor = texto.split("=", 1)
        clave = clave.strip()
        valor = valor.strip().strip('"').strip("'")
        if clave and clave not in os.environ:
            os.environ[clave] = valor


def extraer_json_texto(respuesta: str) -> dict[str, Any]:
    """Extrae el primer objeto JSON de una respuesta de texto o bloque ```json."""
    limpio = respuesta.strip()
    bloque = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", limpio, flags=re.DOTALL)
    if bloque:
        limpio = bloque.group(1)
    else:
        inicio = limpio.find("{")
        fin = limpio.rfind("}")
        if inicio != -1 and fin != -1 and fin > inicio:
            limpio = limpio[inicio : fin + 1]
    return json.loads(limpio)


def llamar_chat_openai_compatible(
    *,
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    timeout: int = 60,
    max_retries: int = 3,
) -> tuple[str, dict[str, int]]:
    """Realiza una llamada POST /chat/completions sin dependencias externas."""
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 256,
    }
    data: dict[str, Any] | None = None
    for intento in range(max_retries + 1):
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            cuerpo = exc.read().decode("utf-8", errors="replace")[:300]
            if exc.code == 429 and intento < max_retries:
                espera = 15 * (2**intento)
                time.sleep(espera)
                continue
            raise RuntimeError(f"Error HTTP {exc.code} desde {endpoint}: {cuerpo}") from exc

    assert data is not None

    usage_raw = data.get("usage") or {}
    usage = {
        "prompt_tokens": int(usage_raw.get("prompt_tokens", 0) or 0),
        "completion_tokens": int(usage_raw.get("completion_tokens", 0) or 0),
        "total_tokens": int(usage_raw.get("total_tokens", 0) or 0),
    }

    try:
        return str(data["choices"][0]["message"]["content"]), usage
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Respuesta inesperada del proveedor LLM: {data}") from exc


def construir_mensajes(slug: str, contenido_md: str, max_chars: int = DEFAULT_MAX_CHARS) -> list[dict[str, str]]:
    """Prepara el prompt compacto para evaluar un documento Markdown."""
    recortado = contenido_md[:max_chars]
    user_msg = f"Documento: {slug}\n\n```markdown\n{recortado}\n```"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]


def evaluar_doc_llm(
    slug: str,
    *,
    extracted_dir: Path = EXTRACTED_DIR,
    base_url: str = DEFAULT_BASE_URL,
    api_key: str = "",
    model: str = DEFAULT_MODEL,
    max_chars: int = DEFAULT_MAX_CHARS,
    dry_run: bool = False,
    caller: Callable[..., str] = llamar_chat_openai_compatible,
) -> dict[str, Any]:
    """Evalúa ``data/extracted/<slug>/doc.md`` y devuelve un diccionario compacto."""
    doc_md_path = extracted_dir / slug / "doc.md"
    if not doc_md_path.is_file():
        return {
            "slug": slug,
            "ok": False,
            "error": f"No existe {doc_md_path}",
        }

    contenido = doc_md_path.read_text(encoding="utf-8")
    messages = construir_mensajes(slug, contenido, max_chars=max_chars)
    chars_enviados = min(len(contenido), max_chars)

    if dry_run:
        return {
            "slug": slug,
            "ok": True,
            "dry_run": True,
            "chars_total": len(contenido),
            "chars_enviados": chars_enviados,
            "model": model,
            "base_url": base_url,
        }

    if not api_key:
        return {
            "slug": slug,
            "ok": False,
            "error": "Falta LLM_API_KEY en el entorno o archivo .env.",
        }

    try:
        raw_resp = caller(
            base_url=base_url,
            api_key=api_key,
            model=model,
            messages=messages,
        )
    except Exception as exc:
        return {
            "slug": slug,
            "ok": False,
            "error": str(exc),
        }
    if isinstance(raw_resp, tuple):
        respuesta, usage = raw_resp
    else:
        respuesta, usage = raw_resp, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    try:
        datos = extraer_json_texto(respuesta)
        evaluacion = ResultadoEvaluacionLLM.model_validate(datos)
    except (json.JSONDecodeError, ValidationError) as exc:
        return {
            "slug": slug,
            "ok": False,
            "error": f"Salida LLM inválida: {exc}",
            "raw": respuesta[:300],
            "usage": usage,
        }

    return {
        "slug": slug,
        "ok": True,
        "model": model,
        "chars_total": len(contenido),
        "chars_enviados": chars_enviados,
        "usage": usage,
        **evaluacion.model_dump(),
    }


def _formatear_linea(rep: dict[str, Any]) -> str:
    if not rep.get("ok"):
        return f"[ERROR] {rep['slug']} | {rep.get('error', 'error desconocido')}"
    if rep.get("dry_run"):
        return (
            f"[DRY-RUN] {rep['slug']} | chars {rep['chars_enviados']}/{rep['chars_total']} "
            f"| model={rep['model']}"
        )
    secciones = ", ".join(rep.get("secciones_malas") or []) or "-"
    usage = rep.get("usage") or {}
    tokens_txt = f"{usage.get('total_tokens', 0)} tok" if usage else "0 tok"
    return (
        f"[{rep['estado'].upper()}] {rep['slug']} | {rep['puntaje']}/10 | {tokens_txt} "
        f"| {rep['motivo']} | secciones: {secciones}"
    )


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluador LLM corto (Google AI Studio / OpenAI-compatible) para doc.md."
    )
    parser.add_argument(
        "--doc",
        action="append",
        dest="docs",
        help="Slug del documento a evaluar (repetible). Si se omite, evalúa todos los doc.md.",
    )
    parser.add_argument("--extracted-dir", type=Path, default=EXTRACTED_DIR)
    parser.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS)
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--base-url", type=str, default=None)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="No llama a la API; solo muestra cuánto texto se enviaría.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=6.5,
        help="Segundos de espera entre cada documento (secuencial 1 a 1).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Ruta opcional para guardar el reporte JSON (p. ej. data/evaluacion_llm.json).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    cargar_dotenv()
    args = construir_parser().parse_args(argv)

    base_url = args.base_url or os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL)
    api_key = os.environ.get("LLM_API_KEY", "")
    model = args.model or os.environ.get("LLM_MODEL", DEFAULT_MODEL)

    if args.docs:
        slugs = list(dict.fromkeys(args.docs))
    else:
        slugs = (
            sorted(
                p.name
                for p in args.extracted_dir.iterdir()
                if p.is_dir() and (p / "doc.md").is_file()
            )
            if args.extracted_dir.is_dir()
            else []
        )

    reportes: list[dict[str, Any]] = []
    for idx, slug in enumerate(slugs):
        if idx > 0 and not args.dry_run and args.delay > 0:
            time.sleep(args.delay)
        rep = evaluar_doc_llm(
            slug,
            extracted_dir=args.extracted_dir,
            base_url=base_url,
            api_key=api_key,
            model=model,
            max_chars=args.max_chars,
            dry_run=args.dry_run,
        )
        reportes.append(rep)
        print(_formatear_linea(rep), flush=True)
        if args.json_out is not None:
            escribir_json(args.json_out, {"documentos": len(reportes), "reportes": reportes})

    if args.json_out is not None:
        print(f"Reporte JSON escrito en {args.json_out}")

    return 1 if any(not r.get("ok") for r in reportes) else 0


if __name__ == "__main__":
    raise SystemExit(main())
