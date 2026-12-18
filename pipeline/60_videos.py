#!/usr/bin/env python3
"""CLI para guiones pedagógicos y escenas ManimCE de soluciones por problema.

Implementa el flujo definido en ``docs/diseno/explicaciones-video.md`` y
``docs/arquitectura/pipeline-video-manim.md`` sin exigir GPU ni instalar
dependencias pesadas en el entorno base.

Ejemplos:
    python pipeline/60_videos.py estado-entorno
    python pipeline/60_videos.py verificar --guion videos/guiones/discusion-01/problema-01-ej-01.md
    python pipeline/60_videos.py adjuntar-guion --doc discusion-01 --exercise-id discusion-01::problema-01#ej-01 --guion videos/guiones/discusion-01/problema-01-ej-01.md --titulo "Cuantización de la carga en una moneda de cobre" --duracion 270 --indexar-bd
    python pipeline/60_videos.py generar-escena --doc discusion-01 --exercise-id discusion-01::problema-01#ej-01
    python pipeline/60_videos.py render --escena videos/escenas/discusion-01/problema_01_ej_01.py --clase ClaseCuantizacionCarga --calidad l
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import (
    CONTENT_DIR,
    DATA_DIR,
    DB_PATH,
    REPO_ROOT,
    escribir_json,
    leer_json,
)
from pipeline.esquemas import (
    ConjuntoEjercicios,
    EstadoVideo,
    OrigenVideo,
    VideoExplicacion,
    validar_formulas_latex,
    verificar_etapas_guion,
)

VIDEOS_REPO_DIR = REPO_ROOT / "videos"
ESCENAS_DIR = VIDEOS_REPO_DIR / "escenas"
VIDEOS_OUT_DIR = DATA_DIR / "videos"
TTS_OUT_DIR = VIDEOS_OUT_DIR / "_tts"
VENV_MANIM_DIR = REPO_ROOT / ".venv-manim"
DEFAULT_TTS_VOICE = "es-SV-RodrigoNeural"
MIN_FREE_GB_RENDER = 2.0
DURACION_MIN_SEG = 180
DURACION_MAX_SEG = 480


def id_a_ruta_escena(exercise_id: str, scenes_root: Path = ESCENAS_DIR) -> Path:
    """Convierte ``<slug>::<unidad>#ej-NN`` en ``videos/escenas/<slug>/<unidad>_ej_NN.py``."""
    if "::" not in exercise_id:
        raise ValueError(f"ID de ejercicio inválido: {exercise_id!r}")
    slug, resto = exercise_id.split("::", 1)
    nombre = re.sub(r"[^a-zA-Z0-9]+", "_", resto).strip("_").lower()
    return scenes_root / slug / f"{nombre}.py"


def id_a_nombre_clase(exercise_id: str) -> str:
    """Genera un nombre de clase PascalCase válido para ManimCE."""
    partes = [p for p in re.split(r"[^a-zA-Z0-9]+", exercise_id) if p]
    return "Clase" + "".join(p.capitalize() for p in partes)


def inspeccionar_entorno(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Revisa espacio libre en disco y herramientas requeridas por ManimCE."""
    disco = shutil.disk_usage(repo_root)
    free_gb = round(disco.free / (1024**3), 2)

    candidatos_manim = [
        repo_root / ".venv-manim" / "Scripts" / "manim.exe",
        repo_root / ".venv-manim" / "bin" / "manim",
    ]
    manim_venv = next((str(p) for p in candidatos_manim if p.is_file()), None)
    manim_path = shutil.which("manim")
    ffmpeg_path = shutil.which("ffmpeg")
    latex_path = shutil.which("latex") or shutil.which("pdflatex") or shutil.which("xelatex")

    candidatos_tts = [
        repo_root / ".venv-manim" / "Scripts" / "edge-tts.exe",
        repo_root / ".venv-manim" / "bin" / "edge-tts",
    ]
    tts_venv = next((str(p) for p in candidatos_tts if p.is_file()), None)
    tts_path = shutil.which("edge-tts")

    listo = bool((manim_venv or manim_path) and ffmpeg_path and latex_path)
    return {
        "free_gb": free_gb,
        "venv_manim": (repo_root / ".venv-manim").is_dir(),
        "manim_bin": manim_venv or manim_path,
        "edge_tts_bin": tts_venv or tts_path,
        "ffmpeg_bin": ffmpeg_path,
        "latex_bin": latex_path,
        "listo_para_render": listo,
    }


def _medir_duracion_audio(ruta_audio: Path) -> float:
    """Obtiene la duración real en segundos de un audio usando ``ffprobe``."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return 0.0
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(ruta_audio),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return 0.0
    try:
        return round(float(proc.stdout.strip()), 3)
    except ValueError:
        return 0.0


def sintetizar_narracion(
    narracion_path: Path,
    salida_dir: Path,
    *,
    voz_override: str | None = None,
    velocidad_override: str | None = None,
) -> dict[str, Any]:
    """Sintetiza MP3 por etapa usando ``edge-tts`` y genera ``manifest.json``."""
    info = inspeccionar_entorno()
    tts_bin = info["edge_tts_bin"]
    if not tts_bin:
        raise RuntimeError(
            "edge-tts no está instalado. Instálalo en .venv-manim con: "
            "uv pip install --python .\\.venv-manim\\Scripts\\python.exe edge-tts"
        )

    spec = json.loads(narracion_path.read_text(encoding="utf-8"))
    voz = voz_override or str(spec.get("voz") or DEFAULT_TTS_VOICE)
    velocidad = velocidad_override or str(spec.get("velocidad") or "+0%")
    etapas_spec = spec.get("etapas") or []
    if not etapas_spec:
        raise ValueError(f"El archivo {narracion_path} no contiene 'etapas'.")

    salida_dir.mkdir(parents=True, exist_ok=True)
    etapas_out: list[dict[str, Any]] = []
    duracion_total = 0.0

    for item in etapas_spec:
        num = int(item["etapa"])
        texto = str(item["texto"]).strip()
        if not texto:
            continue
        nombre_mp3 = f"etapa_{num}.mp3"
        ruta_mp3 = salida_dir / nombre_mp3
        cmd = [
            str(tts_bin),
            "--voice",
            voz,
            f"--rate={velocidad}",
            "--text",
            texto,
            "--write-media",
            str(ruta_mp3),
        ]
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Falló edge-tts en etapa {num} (código {res.returncode}).")
        dur = _medir_duracion_audio(ruta_mp3)
        duracion_total += dur
        etapas_out.append(
            {
                "etapa": num,
                "archivo": nombre_mp3,
                "duracion_seg": dur,
                "chars": len(texto),
            }
        )

    manifest = {
        "exercise_id": spec.get("exercise_id", ""),
        "voz": voz,
        "velocidad": velocidad,
        "duracion_total_seg": round(duracion_total, 2),
        "etapas": etapas_out,
    }
    escribir_json(salida_dir / "manifest.json", manifest)
    return manifest


def verificar_guion_texto(
    guion_md: str,
    *,
    duracion_seg: int | None = None,
) -> dict[str, Any]:
    """Valida etapas pedagógicas (1–6), fórmulas LaTeX y duración objetivo."""
    etapas_faltantes = verificar_etapas_guion(guion_md)
    errores_latex = validar_formulas_latex(guion_md)
    advertencias: list[str] = []

    if not guion_md.strip():
        advertencias.append("El guion está vacío.")
    if duracion_seg is not None:
        if duracion_seg < DURACION_MIN_SEG or duracion_seg > DURACION_MAX_SEG:
            advertencias.append(
                f"Duración {duracion_seg}s fuera del rango objetivo ({DURACION_MIN_SEG}–{DURACION_MAX_SEG}s)."
            )

    ok = len(etapas_faltantes) == 0 and len(errores_latex) == 0 and bool(guion_md.strip())
    return {
        "ok": ok,
        "etapas_faltantes": etapas_faltantes,
        "errores_latex": errores_latex,
        "advertencias": advertencias,
        "chars": len(guion_md),
    }


def _extraer_secciones_markdown(guion_md: str) -> list[tuple[str, str]]:
    """Extrae pares ``(titulo, resumen_linea)`` de encabezados ``##``."""
    secciones: list[tuple[str, str]] = []
    actual_titulo: str | None = None
    actual_lineas: list[str] = []

    for ln in guion_md.splitlines():
        if ln.startswith("## "):
            if actual_titulo is not None:
                resumen = next(
                    (x.strip() for x in actual_lineas if x.strip() and not x.strip().startswith("#")),
                    "",
                )
                secciones.append((actual_titulo, resumen[:110]))
            actual_titulo = ln[3:].strip()
            actual_lineas = []
        elif actual_titulo is not None:
            actual_lineas.append(ln)

    if actual_titulo is not None:
        resumen = next(
            (x.strip() for x in actual_lineas if x.strip() and not x.strip().startswith("#")),
            "",
        )
        secciones.append((actual_titulo, resumen[:110]))
    return secciones


def construir_codigo_escena(
    exercise_id: str,
    titulo: str,
    guion_md: str,
    *,
    duracion_seg: int | None = None,
) -> str:
    """Genera un esqueleto Python limpio de escena ManimCE listo para refinar."""
    clase = id_a_nombre_clase(exercise_id)
    secciones = _extraer_secciones_markdown(guion_md)
    if not secciones:
        secciones = [
            ("1. Lectura estratégica e intuición física", "Describir fenómeno y datos."),
            ("2. Modelo físico y leyes aplicables", "Justificar la ley principal."),
            ("3. Derivación paso a paso", "Resolver en símbolos primero."),
            ("4. Cálculo numérico y unidades", "Sustituir valores en SI."),
            ("5. Verificación de nivel universitario", "Dimensiones, límites y magnitud."),
            ("6. Errores comunes y extensión", "Trampas típicas de examen."),
        ]

    dur = duracion_seg or 270
    etapas_repr = repr([(idx + 1, t, r) for idx, (t, r) in enumerate(secciones[:6])])
    return f'''"""Escena ManimCE autogenerada para {exercise_id}.

Título: {titulo}
Revisa rigor físico, ecuaciones MathTex y transiciones antes de renderizar.
"""
from __future__ import annotations

from videos.plantillas.componentes_eym import (
    PALETA_EYM,
    crear_encabezado_etapa,
)

EJERCICIO_ID = {exercise_id!r}
DURACION_OBJETIVO_SEG = {dur}
ETAPAS = {etapas_repr}

try:
    from manim import DOWN, FadeIn, FadeOut, Scene, Text, VGroup
except ImportError:  # Permite validar sintaxis sin ManimCE instalado
    Scene = object  # type: ignore[misc,assignment]


class {clase}(Scene):
    """Borrador estructurado de 6 etapas para {exercise_id}."""

    def construct(self) -> None:
        self.camera.background_color = PALETA_EYM["fondo"]
        for numero, titulo_etapa, resumen in ETAPAS:
            encabezado = crear_encabezado_etapa(numero, titulo_etapa)
            cuerpo = Text(resumen or titulo_etapa, font_size=24, color=PALETA_EYM["texto"])
            cuerpo.shift(DOWN * 0.2)
            bloque = VGroup(encabezado, cuerpo)
            self.play(FadeIn(encabezado), FadeIn(cuerpo))
            self.wait(1.5)
            self.play(FadeOut(bloque))
'''


def adjuntar_guion_a_json(
    *,
    doc_slug: str,
    exercise_id: str,
    guion_md: str,
    titulo: str,
    duracion_seg: int | None = 270,
    estado: EstadoVideo = "guion",
    origen: OrigenVideo = "ia_asistida",
    url_video: str | None = None,
    ruta_local: str | None = None,
    content_dir: Path = CONTENT_DIR,
) -> dict[str, Any]:
    """Valida y adjunta ``video_explicacion`` a un ejercicio en ``content_dir``."""
    ej_path = content_dir / f"{doc_slug}.ejercicios.json"
    if not ej_path.is_file():
        raise FileNotFoundError(f"No existe {ej_path}")

    conjunto = ConjuntoEjercicios.model_validate(leer_json(ej_path))
    objetivo = next((e for e in conjunto.ejercicios if e.id == exercise_id), None)
    if objetivo is None:
        raise ValueError(f"No se encontró {exercise_id!r} en {ej_path}")

    video = VideoExplicacion(
        estado=estado,
        titulo=titulo,
        duracion_seg=duracion_seg,
        guion_md=guion_md,
        url_video=url_video,
        ruta_local=ruta_local,
        origen=origen,
    )
    objetivo.video_explicacion = video
    escribir_json(ej_path, conjunto.model_dump())
    return video.model_dump()


def _cmd_estado_entorno(_args: argparse.Namespace) -> int:
    info = inspeccionar_entorno()
    print(f"Espacio libre en disco: {info['free_gb']} GB")
    print(f".venv-manim: {'OK' if info['venv_manim'] else 'no instalado'}")
    print(f"manim:       {info['manim_bin'] or 'no encontrado'}")
    print(f"edge-tts:    {info['edge_tts_bin'] or 'no encontrado'}")
    print(f"ffmpeg:      {info['ffmpeg_bin'] or 'no encontrado'}")
    print(f"LaTeX:       {info['latex_bin'] or 'no encontrado'}")
    print(f"Listo para render local: {'SÍ' if info['listo_para_render'] else 'NO'}")
    return 0


def _cmd_verificar(args: argparse.Namespace) -> int:
    texto = Path(args.guion).read_text(encoding="utf-8")
    rep = verificar_guion_texto(texto, duracion_seg=args.duracion)
    estado = "OK" if rep["ok"] else "ERROR"
    print(f"[{estado}] {args.guion} ({rep['chars']} chars)")
    for ef in rep["etapas_faltantes"]:
        print(f"  ! Etapa faltante: {ef}")
    for el in rep["errores_latex"]:
        print(f"  ! LaTeX: {el}")
    for adv in rep["advertencias"]:
        print(f"  * Aviso: {adv}")
    return 0 if rep["ok"] else 1


def _cmd_adjuntar_guion(args: argparse.Namespace) -> int:
    guion_md = Path(args.guion).read_text(encoding="utf-8")
    rep = verificar_guion_texto(guion_md, duracion_seg=args.duracion)
    if not rep["ok"] and not args.forzar:
        print("Guion inválido (usa --forzar si es borrador):", file=sys.stderr)
        for item in rep["etapas_faltantes"] + rep["errores_latex"]:
            print(f"  - {item}", file=sys.stderr)
        return 1

    video_dict = adjuntar_guion_a_json(
        doc_slug=args.doc,
        exercise_id=args.exercise_id,
        guion_md=guion_md,
        titulo=args.titulo,
        duracion_seg=args.duracion,
        estado=args.estado,
        origen=args.origen,
        url_video=args.url_video,
        ruta_local=args.ruta_local,
        content_dir=args.content_dir,
    )
    print(f"Guion adjuntado a {args.exercise_id} en {args.content_dir / (args.doc + '.ejercicios.json')}")

    if args.indexar_bd:
        from backend.db import abrir_bd, guardar_video_explicacion

        conn = abrir_bd(args.db)
        try:
            guardar_video_explicacion(
                conn, args.exercise_id, VideoExplicacion.model_validate(video_dict)
            )
            print(f"VideoExplicacion sincronizado en {args.db}")
        finally:
            conn.close()
    return 0


def _cmd_generar_escena(args: argparse.Namespace) -> int:
    ej_path = args.content_dir / f"{args.doc}.ejercicios.json"
    if not ej_path.is_file():
        print(f"No existe {ej_path}", file=sys.stderr)
        return 1
    conjunto = ConjuntoEjercicios.model_validate(leer_json(ej_path))
    ej = next((e for e in conjunto.ejercicios if e.id == args.exercise_id), None)
    if ej is None:
        print(f"Ejercicio no encontrado: {args.exercise_id}", file=sys.stderr)
        return 1

    guion_md = ej.video_explicacion.guion_md if ej.video_explicacion else ""
    titulo = ej.video_explicacion.titulo if ej.video_explicacion else ej.titulo
    dur = ej.video_explicacion.duracion_seg if ej.video_explicacion else 270
    if args.guion:
        guion_md = Path(args.guion).read_text(encoding="utf-8")

    destino = Path(args.salida) if args.salida else id_a_ruta_escena(ej.id)
    destino.parent.mkdir(parents=True, exist_ok=True)
    codigo = construir_codigo_escena(ej.id, titulo, guion_md, duracion_seg=dur)
    destino.write_text(codigo, encoding="utf-8")
    print(f"Escena ManimCE generada en {destino}")
    return 0


def _cmd_sintetizar_tts(args: argparse.Namespace) -> int:
    manifest = sintetizar_narracion(
        Path(args.narracion),
        Path(args.salida_dir),
        voz_override=args.voz,
        velocidad_override=args.velocidad,
    )
    print(
        f"TTS listo ({manifest['voz']}, {len(manifest['etapas'])} etapas, "
        f"{manifest['duracion_total_seg']}s) -> {args.salida_dir}"
    )
    return 0


def _cmd_render(args: argparse.Namespace) -> int:
    info = inspeccionar_entorno()
    if info["free_gb"] < MIN_FREE_GB_RENDER:
        print(
            f"Espacio libre insuficiente ({info['free_gb']} GB < {MIN_FREE_GB_RENDER} GB).",
            file=sys.stderr,
        )
        return 1
    if not info["listo_para_render"]:
        print(
            "Entorno de render incompleto. Falta manim, ffmpeg o LaTeX.\n"
            "Ejecuta `python pipeline/60_videos.py estado-entorno` para ver el detalle.",
            file=sys.stderr,
        )
        return 1

    calidad_flag = {"l": "-ql", "m": "-qm", "h": "-qh"}[args.calidad]
    media_out = Path(args.media_dir)
    media_out.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(info["manim_bin"]),
        calidad_flag,
        "--media_dir",
        str(media_out),
        str(args.escena),
        str(args.clase),
    ]
    print("Ejecutando:", " ".join(cmd))
    env = dict(os.environ)
    prev_py = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{REPO_ROOT}{os.pathsep}{prev_py}" if prev_py else str(REPO_ROOT)
    )
    return subprocess.run(cmd, check=False, env=env).returncode


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Gestión de guiones pedagógicos y escenas ManimCE de EYM SIMULCAST."
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p_env = sub.add_parser("estado-entorno", help="Comprueba disco libre, ManimCE, ffmpeg y LaTeX.")
    p_env.set_defaults(func=_cmd_estado_entorno)

    p_ver = sub.add_parser("verificar", help="Valida etapas (1–6), fórmulas LaTeX y duración.")
    p_ver.add_argument("--guion", required=True, help="Ruta al archivo Markdown del guion.")
    p_ver.add_argument("--duracion", type=int, default=None, help="Duración estimada en segundos.")
    p_ver.set_defaults(func=_cmd_verificar)

    p_adj = sub.add_parser("adjuntar-guion", help="Adjunta un guion a <slug>.ejercicios.json.")
    p_adj.add_argument("--doc", required=True, help="Slug del documento (p. ej. discusion-01).")
    p_adj.add_argument("--exercise-id", required=True, help="ID completo del ejercicio.")
    p_adj.add_argument("--guion", required=True, help="Ruta al archivo .md del guion.")
    p_adj.add_argument("--titulo", required=True, help="Título corto de la clase.")
    p_adj.add_argument("--duracion", type=int, default=270, help="Duración en segundos.")
    p_adj.add_argument(
        "--estado",
        choices=["pendiente", "guion", "generado", "revisado"],
        default="guion",
    )
    p_adj.add_argument(
        "--origen",
        choices=["docente", "ia_asistida", "curado"],
        default="ia_asistida",
    )
    p_adj.add_argument("--url-video", default=None)
    p_adj.add_argument("--ruta-local", default=None)
    p_adj.add_argument("--content-dir", type=Path, default=CONTENT_DIR)
    p_adj.add_argument("--indexar-bd", action="store_true")
    p_adj.add_argument("--db", type=Path, default=DB_PATH)
    p_adj.add_argument("--forzar", action="store_true")
    p_adj.set_defaults(func=_cmd_adjuntar_guion)

    p_gen = sub.add_parser("generar-escena", help="Genera esqueleto ManimCE para un ejercicio.")
    p_gen.add_argument("--doc", required=True)
    p_gen.add_argument("--exercise-id", required=True)
    p_gen.add_argument("--guion", default=None, help="Guion .md opcional si no está en el JSON.")
    p_gen.add_argument("--salida", default=None, help="Ruta de salida opcional.")
    p_gen.add_argument("--content-dir", type=Path, default=CONTENT_DIR)
    p_gen.set_defaults(func=_cmd_generar_escena)

    p_tts = sub.add_parser(
        "sintetizar-tts",
        help="Genera audios MP3 por etapa con edge-tts y su manifest.json.",
    )
    p_tts.add_argument("--narracion", required=True, help="Archivo JSON con texto por etapa.")
    p_tts.add_argument("--salida-dir", required=True, help="Carpeta destino en data/videos/_tts/...")
    p_tts.add_argument("--voz", default=None, help=f"Voz neural (default: {DEFAULT_TTS_VOICE}).")
    p_tts.add_argument("--velocidad", default=None, help="Ajuste de velocidad (ej. +0%, -5%).")
    p_tts.set_defaults(func=_cmd_sintetizar_tts)

    p_ren = sub.add_parser("render", help="Renderiza una escena ManimCE si el entorno está listo.")
    p_ren.add_argument("--escena", required=True)
    p_ren.add_argument("--clase", required=True)
    p_ren.add_argument("--calidad", choices=["l", "m", "h"], default="l")
    p_ren.add_argument("--media-dir", type=Path, default=VIDEOS_OUT_DIR)
    p_ren.set_defaults(func=_cmd_render)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
