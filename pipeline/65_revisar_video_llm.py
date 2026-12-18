#!/usr/bin/env python3
"""Gate de revisión visual para videos ManimCE (subagente o VLM externo).

Extrae 1 frame clave por etapa pedagógica desde un ``.mp4`` usando ``ffmpeg``
y el ``manifest.json`` del TTS (para capturar el momento en que la etapa ya
mostró sus elementos). Los PNG resultantes en ``data/videos/_qa/...`` pueden:

1. Ser inspeccionados por un **subagente revisor visual** local (sin API key),
   siguiendo la rúbrica de 6 criterios definida en ``SYSTEM_PROMPT``.
2. Ser evaluados automáticamente con un endpoint compatible con OpenAI con
   visión (por defecto Google AI Studio / Gemini, reutilizando ``.env`` de
   ``pipeline/55_evaluar_llm.py``).

Uso:
    # Solo extraer frames (para revisión por subagente local):
    python pipeline/65_revisar_video_llm.py extraer --video data/videos/discusion-01/problema_01_ej_01.mp4 --tts-manifest data/videos/_tts/discusion-01/problema_01_ej_01/manifest.json --salida-dir data/videos/_qa/discusion-01/problema_01_ej_01

    # Evaluar frames con VLM (o --dry-run sin gastar tokens):
    python pipeline/65_revisar_video_llm.py evaluar --frames-dir data/videos/_qa/discusion-01/problema_01_ej_01 --narracion videos/guiones/discusion-01/problema-01-ej-01.narracion.json --dry-run
"""
from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import REPO_ROOT, escribir_json

# Reutilizar utilidades de .env y JSON de pipeline/55_evaluar_llm.py sin duplicar
_EVAL_PATH = REPO_ROOT / "pipeline" / "55_evaluar_llm.py"
_SPEC = importlib.util.spec_from_file_location("_eym_evaluar_llm", _EVAL_PATH)
assert _SPEC and _SPEC.loader
_mod_eval = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_mod_eval)

DEFAULT_BASE_URL = _mod_eval.DEFAULT_BASE_URL
DEFAULT_MODEL = _mod_eval.DEFAULT_MODEL
cargar_dotenv = _mod_eval.cargar_dotenv
extraer_json_texto = _mod_eval.extraer_json_texto

UMBRAL_PUNTAJE_ALTO = 8.5
UMBRAL_APROBACION_PCT = 85.0
MAX_ITER_BASE = 2
MAX_ITER_TOTAL = 3

SYSTEM_PROMPT = (
    "Eres un revisor pedagógico y de diseño visual estricto de clases en video "
    "de Electricidad y Magnetismo (nivel universitario tipo MIT/3Blue1Brown). "
    "Recibirás un fotograma de una etapa del video y el texto narrado en esa "
    "etapa. Evalúa estos 6 criterios:\n"
    "1. Encuadre y visibilidad: encabezado visible, sin cortes ni superposiciones.\n"
    "2. Símbolos explicados: toda variable nueva (Q, e, Z, M, m, N_A, etc.) tiene "
    "una etiqueta o leyenda comprensible.\n"
    "3. Sin saltos mágicos: en álgebra se muestra el paso intermedio antes del resultado.\n"
    "4. Coherencia con la narración: lo que se ve coincide con lo que se dice.\n"
    "5. Valor visual: usa colores, diagramas, flechas o cajas que ayuden a entender "
    "(no solo texto o ecuaciones flotando solas).\n"
    "6. Legibilidad: contraste, tamaño y espaciado cómodos en escritorio y móvil.\n"
    "Responde ÚNICAMENTE con un JSON válido con esta estructura:\n"
    '{"etapa": 1, "estado": "aprobar|corregir", "puntaje": 1-10, '
    '"problemas": ["..."], "correcciones": ["..."]}'
)


class VeredictoEtapa(BaseModel):
    """Resultado compacto de inspección visual para una etapa del video."""

    etapa: int = Field(ge=1, le=20)
    estado: Literal["aprobar", "corregir"]
    puntaje: int = Field(ge=1, le=10)
    problemas: list[str] = Field(default_factory=list, max_length=10)
    correcciones: list[str] = Field(default_factory=list, max_length=10)


def evaluar_regla_parada(
    veredictos: list[dict[str, Any]],
    *,
    iteracion: int,
    umbral_puntaje: float = UMBRAL_PUNTAJE_ALTO,
    umbral_pct: float = UMBRAL_APROBACION_PCT,
    max_iter_base: int = MAX_ITER_BASE,
    max_iter_total: int = MAX_ITER_TOTAL,
) -> dict[str, Any]:
    """Decide si aprobar, volver a iterar o escalar a revisión humana.

    Regla acordada:
    - Si todas las etapas están >= ``umbral_puntaje`` (8.5) O el porcentaje de
      etapas aprobadas es >= ``umbral_pct`` (85 %) sin bloqueantes, basta con
      ``max_iter_base`` (2) iteraciones y se aprueba.
    - Si no se alcanza ese umbral tras la iteración 2, se permite hasta
      ``max_iter_total`` (3) iteraciones en total.
    - En la iteración ``max_iter_total`` (3) siempre se detiene el bucle: si
      no cumple el umbral, queda en ``revision_humana``.
    """
    if not veredictos:
        return {
            "accion": "revision_humana",
            "promedio": 0.0,
            "porcentaje_aprobado": 0.0,
            "todas_sobre_umbral": False,
            "motivo": "Sin veredictos para evaluar.",
        }

    total = len(veredictos)
    aprobadas = sum(1 for v in veredictos if v.get("estado") == "aprobar")
    puntajes = [float(v.get("puntaje", 0)) for v in veredictos]
    promedio = round(sum(puntajes) / total, 2)
    pct_aprobado = round((aprobadas * 100.0) / total, 1)
    todas_sobre = all(p >= umbral_puntaje for p in puntajes)
    sin_rechazos = aprobadas == total

    if sin_rechazos and (todas_sobre or promedio >= umbral_puntaje):
        return {
            "accion": "aprobar",
            "promedio": promedio,
            "porcentaje_aprobado": pct_aprobado,
            "todas_sobre_umbral": todas_sobre,
            "motivo": f"Aprobado: {aprobadas}/{total} ({pct_aprobado}%), promedio {promedio}/10.",
        }

    if iteracion >= max_iter_base and (todas_sobre or pct_aprobado >= umbral_pct):
        return {
            "accion": "aprobar",
            "promedio": promedio,
            "porcentaje_aprobado": pct_aprobado,
            "todas_sobre_umbral": todas_sobre,
            "motivo": (
                f"Cierre tras iteración {iteracion}: cumple umbral "
                f"({pct_aprobado}% aprobado, promedio {promedio}/10)."
            ),
        }

    if iteracion >= max_iter_total:
        return {
            "accion": "revision_humana",
            "promedio": promedio,
            "porcentaje_aprobado": pct_aprobado,
            "todas_sobre_umbral": todas_sobre,
            "motivo": (
                f"Límite máximo de {max_iter_total} iteraciones alcanzado "
                f"({aprobadas}/{total} aprobadas, promedio {promedio}/10)."
            ),
        }

    return {
        "accion": "iterar",
        "promedio": promedio,
        "porcentaje_aprobado": pct_aprobado,
        "todas_sobre_umbral": todas_sobre,
        "motivo": (
            f"Iteración {iteracion}/{max_iter_total}: "
            f"{aprobadas}/{total} aprobadas ({pct_aprobado}%), promedio {promedio}/10."
        ),
    }


def calcular_timestamps_etapas(
    manifest_tts: dict[str, Any],
    *,
    offset_fin_seg: float = 2.0,
    pausa_transicion_seg: float = 1.3,
) -> list[dict[str, Any]]:
    """Calcula el segundo representativo de cada etapa (cerca del final, ya completa)."""
    etapas = sorted(manifest_tts.get("etapas", []), key=lambda e: int(e["etapa"]))
    cursor = 0.0
    puntos: list[dict[str, Any]] = []
    for item in etapas:
        num = int(item["etapa"])
        dur = float(item.get("duracion_seg") or 0.0)
        ts = max(cursor + 1.0, cursor + max(0.0, dur - offset_fin_seg))
        puntos.append(
            {
                "etapa": num,
                "inicio_seg": round(cursor, 2),
                "duracion_seg": round(dur, 2),
                "timestamp_seg": round(ts, 2),
            }
        )
        cursor += dur + pausa_transicion_seg
    return puntos


def extraer_frames_etapas(
    video_path: Path,
    salida_dir: Path,
    *,
    manifest_tts_path: Path | None = None,
    num_etapas: int = 6,
    pausa_transicion_seg: float = 1.3,
) -> dict[str, Any]:
    """Extrae un PNG ligero por etapa desde ``video_path`` usando ``ffmpeg``."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg no está disponible en PATH.")
    if not video_path.is_file():
        raise FileNotFoundError(f"Video no encontrado: {video_path}")

    salida_dir.mkdir(parents=True, exist_ok=True)
    if manifest_tts_path and manifest_tts_path.is_file():
        manifest_tts = json.loads(manifest_tts_path.read_text(encoding="utf-8"))
        puntos = calcular_timestamps_etapas(
            manifest_tts, pausa_transicion_seg=pausa_transicion_seg
        )
    else:
        # Sin manifest TTS: muestreo uniforme usando duración real de ffprobe
        ffprobe = shutil.which("ffprobe")
        dur_total = 30.0
        if ffprobe:
            pr = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(video_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if pr.returncode == 0 and pr.stdout.strip():
                dur_total = float(pr.stdout.strip())
        paso = dur_total / max(1, num_etapas)
        puntos = [
            {
                "etapa": i + 1,
                "inicio_seg": round(i * paso, 2),
                "duracion_seg": round(paso, 2),
                "timestamp_seg": round(min(dur_total - 0.5, (i + 0.72) * paso), 2),
            }
            for i in range(num_etapas)
        ]

    frames_out: list[dict[str, Any]] = []
    for p in puntos:
        nombre = f"etapa_{p['etapa']}.png"
        destino = salida_dir / nombre
        cmd = [
            ffmpeg,
            "-y",
            "-ss",
            str(p["timestamp_seg"]),
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(destino),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not destino.is_file():
            raise RuntimeError(
                f"No se pudo extraer {nombre} en t={p['timestamp_seg']}s: {res.stderr[:240]}"
            )
        frames_out.append({**p, "archivo": nombre, "ruta": str(destino)})

    indice = {
        "video": str(video_path),
        "salida_dir": str(salida_dir),
        "frames": frames_out,
    }
    escribir_json(salida_dir / "frames.json", indice)
    return indice


def _llamar_vlm_openai_compatible(
    *,
    base_url: str,
    api_key: str,
    model: str,
    imagen_path: Path,
    etapa: int,
    texto_narracion: str,
    timeout: int = 60,
) -> str:
    img_b64 = base64.b64encode(imagen_path.read_bytes()).decode("ascii")
    endpoint = base_url.rstrip("/") + "/chat/completions"
    user_content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                f"Etapa {etapa}.\n"
                f"Narración que escucha el estudiante:\n{texto_narracion or '(sin narración)'}"
            ),
        },
        {
            "type": "image_url",
            "image_url": {"url": f"data:image/png;base64,{img_b64}"},
        },
    ]
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.1,
        "max_tokens": 512,
    }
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
    except urllib.error.HTTPError as exc:
        cuerpo = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"Error HTTP {exc.code} desde {endpoint}: {cuerpo}") from exc
    return str(data["choices"][0]["message"]["content"])


def evaluar_frames_vlm(
    frames_dir: Path,
    *,
    narracion_path: Path | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    iteracion: int = 1,
    dry_run: bool = False,
    caller: Callable[..., str] | None = None,
) -> dict[str, Any]:
    """Evalúa los PNG de ``frames_dir`` con VLM (o valida sin red con ``dry_run``)."""
    cargar_dotenv()
    resolved_url = base_url or os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL)
    resolved_model = model or os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    resolved_key = api_key if api_key is not None else os.environ.get("LLM_API_KEY", "")

    narr_map: dict[int, str] = {}
    if narracion_path and narracion_path.is_file():
        datos_n = json.loads(narracion_path.read_text(encoding="utf-8"))
        for item in datos_n.get("etapas", []):
            narr_map[int(item["etapa"])] = str(item.get("texto", ""))

    imagenes = sorted(frames_dir.glob("etapa_*.png"))
    if not imagenes:
        raise FileNotFoundError(f"No hay archivos etapa_*.png en {frames_dir}")

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "frames": [p.name for p in imagenes],
            "model": resolved_model,
        }

    if not resolved_key and caller is None:
        return {
            "ok": False,
            "error": "Falta LLM_API_KEY (o usa un subagente revisor visual local).",
            "veredictos": [],
        }

    fn = caller or _llamar_vlm_openai_compatible
    veredictos: list[dict[str, Any]] = []
    for img in imagenes:
        num = int(img.stem.split("_")[-1])
        raw = fn(
            base_url=resolved_url,
            api_key=resolved_key,
            model=resolved_model,
            imagen_path=img,
            etapa=num,
            texto_narracion=narr_map.get(num, ""),
        )
        veredicto = VeredictoEtapa.model_validate(extraer_json_texto(raw))
        veredictos.append(veredicto.model_dump())

    aprobadas = all(v["estado"] == "aprobar" for v in veredictos)
    decision = evaluar_regla_parada(veredictos, iteracion=iteracion)
    return {
        "ok": aprobadas or decision["accion"] == "aprobar",
        "aprobadas": sum(1 for v in veredictos if v["estado"] == "aprobar"),
        "total": len(veredictos),
        "iteracion": iteracion,
        "decision": decision,
        "veredictos": veredictos,
    }


def _cmd_extraer(args: argparse.Namespace) -> int:
    indice = extraer_frames_etapas(
        Path(args.video),
        Path(args.salida_dir),
        manifest_tts_path=Path(args.tts_manifest) if args.tts_manifest else None,
        num_etapas=args.num_etapas,
    )
    print(f"Frames extraídos ({len(indice['frames'])}) en {args.salida_dir}:")
    for f in indice["frames"]:
        print(f"  - {f['archivo']} (t={f['timestamp_seg']}s)")
    return 0


def _cmd_evaluar(args: argparse.Namespace) -> int:
    rep = evaluar_frames_vlm(
        Path(args.frames_dir),
        narracion_path=Path(args.narracion) if args.narracion else None,
        model=args.model,
        iteracion=args.iteracion,
        dry_run=args.dry_run,
    )
    if args.json_out:
        escribir_json(Path(args.json_out), rep)
    if rep.get("dry_run"):
        print(f"[DRY-RUN] {len(rep['frames'])} frames listos para {rep['model']}: {rep['frames']}")
        return 0
    if not rep.get("veredictos"):
        print(f"[ERROR] {rep.get('error', 'Sin veredictos')}", file=sys.stderr)
        return 1
    for v in rep["veredictos"]:
        etq = "APROBAR" if v["estado"] == "aprobar" else "CORREGIR"
        print(f"[{etq}] Etapa {v['etapa']} (puntaje {v['puntaje']}/10)")
        for pr in v["problemas"]:
            print(f"   ! {pr}")
        for cor in v["correcciones"]:
            print(f"   -> {cor}")
    dec = rep.get("decision") or {}
    if dec:
        print(f"Decisión ({dec['accion']}): {dec['motivo']}")
    return 0 if rep["ok"] else 1


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Gate de revisión visual de diapositivas/frames de videos ManimCE."
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p_ext = sub.add_parser("extraer", help="Extrae 1 PNG clave por etapa usando ffmpeg.")
    p_ext.add_argument("--video", required=True)
    p_ext.add_argument("--salida-dir", required=True)
    p_ext.add_argument("--tts-manifest", default=None)
    p_ext.add_argument("--num-etapas", type=int, default=6)
    p_ext.set_defaults(func=_cmd_extraer)

    p_ev = sub.add_parser("evaluar", help="Evalúa los PNG con VLM (o --dry-run).")
    p_ev.add_argument("--frames-dir", required=True)
    p_ev.add_argument("--narracion", default=None)
    p_ev.add_argument("--model", default=None)
    p_ev.add_argument("--iteracion", type=int, default=1, help="Número de iteración actual (1–3).")
    p_ev.add_argument("--dry-run", action="store_true")
    p_ev.add_argument("--json-out", default=None)
    p_ev.set_defaults(func=_cmd_evaluar)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
