#!/usr/bin/env python3
"""Etapa 4 del pipeline: extracción heurística de ejercicios y validación Pydantic.

Lee ``data/units/<slug>/manifest.json`` y los archivos Markdown de sus unidades,
detecta ejercicios/problemas por regex y etiquetas (sin LLM ni red), separa
enunciado y solución cuando existe de forma explícita y valida todo contra
``pipeline/esquemas.py`` antes de escribir ``data/content/<slug>.ejercicios.json``.

Si la fuente no trae solución, el ejercicio queda ``sin_solucion`` con
``pasos: []`` y ``respuesta_final_latex: null`` (nunca se inventan pasos).

Uso:
    python pipeline/30_ejercicios.py --doc discusion-01
    python pipeline/30_ejercicios.py --todos
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import (
    CONTENT_DIR,
    REPO_ROOT,
    UNITS_DIR,
    escribir_json,
    leer_json,
    resolver_ruta,
    sha256_texto,
)
from pipeline.esquemas import (
    ConjuntoEjercicios,
    Ejercicio,
    ManifiestoUnidades,
    PasoSolucion,
    ProcedenciaEjercicio,
    Solucion,
)

SOLUCION_MARCADOR_RE = re.compile(
    r"(?im)^(?:#{1,4}\s*)?(?:\*{1,2})?(soluci[oó]n|desarrollo|resoluci[oó]n)(?:\*{1,2})?\s*[:.\-]?\s*(.*)$"
)
RESPUESTA_MARCADOR_RE = re.compile(
    r"(?im)^(?:#{1,4}\s*)?(?:\*{1,2})?(respuesta(?:\s+final)?|resp\.?|r/)(?:\*{1,2})?\s*[:.\-]?\s*(.+)$"
)
RESPUESTA_INLINE_R_RE = re.compile(
    r"(?im)(?:^|\s|<br\s*/?>)(?:#{1,4}\s*)?(?:\*{1,2})?R\s*/\s*(.+?)(?:\*{1,2})?(?=<br\s*/?>|<!--\s*End of picture text\s*-->|$)"
)
RESPUESTA_FINAL_ITEM_RE = re.compile(
    r"^(?:#{1,4}\s*)?(\d{1,3})\s*[\)\.\-]\s*(.*)$"
)
PASO_ENCABEZADO_RE = re.compile(
    r"(?im)^(?:paso\s+(\d+)|(\d+)\s*[\.\)])\s*[:.\-]?\s*(.+)$"
)
FORMULA_BLOQUE_RE = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)
FORMULA_LINEA_RE = re.compile(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$")
NUM_EN_ID_RE = re.compile(r"(?:problema|pregunta|ejercicio)-(\d+)", re.IGNORECASE)
NUM_EN_TEXTO_RE = re.compile(
    r"^\s*(?:problema|ejercicio|pregunta)?\s*(\d{1,3})\s*[\.\)]\s+", re.IGNORECASE
)
SUBPROBLEMA_LISTA_RE = re.compile(r"(?m)^\s*(\d{1,3})\s*[\.\)]\s+(.+)$")

SECCIONES_EJERCICIOS_KEYWORDS = (
    "tarea previa",
    "ejercicios",
    "problemas",
    "cuestionario",
    "preguntas",
    "autoevaluacion",
    "autoevaluación",
)


def _limpiar_encabezado_unidad(md: str) -> str:
    """Elimina la primera línea ``# Título`` y la sección ``## Figuras`` del Markdown."""
    lineas = md.splitlines()
    if lineas and lineas[0].startswith("# "):
        lineas = lineas[1:]
    cuerpo = "\n".join(lineas).strip()
    cuerpo = re.split(r"(?m)^##\s+Figuras\s*$", cuerpo, maxsplit=1)[0].strip()
    return cuerpo


def _extraer_latex_representativo(texto: str) -> str:
    """Devuelve la primera fórmula LaTeX encontrada en ``texto`` o cadena vacía."""
    m_b = FORMULA_BLOQUE_RE.search(texto)
    if m_b:
        return m_b.group(1).strip()
    m_l = FORMULA_LINEA_RE.search(texto)
    if m_l:
        return m_l.group(1).strip()
    return ""


def _parsear_respuestas_finales(respuestas_md: str) -> dict[str, str]:
    """Extrae un mapa ``{numero_str: texto_respuesta}`` desde la sección final.

    Soporta respuestas en una o dos columnas (p. ej. ``**1)** ... **28)** ...``).
    """
    if not respuestas_md.strip():
        return {}

    # Quitar encabezado RESPUESTAS y marcas de formato simples (** / <u> / lista '- ')
    lineas_sin_header = [
        ln
        for ln in respuestas_md.splitlines()
        if not re.match(r"^(?:#{1,3}\s*)?(?:[*_`]|</?u>|\s)*RESPUESTAS\b", ln.strip(), re.IGNORECASE)
    ]
    texto = "\n".join(lineas_sin_header)
    texto = re.sub(r"<!--.*?-->", " ", texto, flags=re.DOTALL)
    texto = re.sub(r"<br\s*/?>", " ", texto, flags=re.IGNORECASE)
    texto = re.sub(r"</?u>", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"<sup>\s*(?:\*\*)?\s*([^<]+?)\s*(?:\*\*)?\s*</sup>", r"^{\1}", texto, flags=re.IGNORECASE)
    texto = re.sub(r"<sub>\s*(?:\*\*)?\s*([^<]+?)\s*(?:\*\*)?\s*</sub>", r"_{\1}", texto, flags=re.IGNORECASE)
    texto = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", texto)
    texto = texto.replace("**", "")
    texto = re.sub(r"(?m)^\s*-\s+", "", texto)
    texto = re.sub(r"\s+", " ", texto).strip()

    patron = re.compile(r"(?<!\w)(\d{1,3})\)\s+")
    matches = list(patron.finditer(texto))
    if not matches:
        return {}

    mapa: dict[str, str] = {}
    for idx, m in enumerate(matches):
        num = str(int(m.group(1)))
        ini = m.end()
        fin = matches[idx + 1].start() if idx + 1 < len(matches) else len(texto)
        val = texto[ini:fin].strip()
        if val:
            mapa[num] = val
    return mapa


def _normalizar_respuesta_texto(texto: str) -> str:
    """Limpia etiquetas HTML simples y normaliza potencias básicas para mostrar."""
    limpio = re.sub(r"<!--.*?-->", " ", texto, flags=re.DOTALL)
    limpio = re.sub(r"<br\s*/?>", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"<sup>\s*([^<]+?)\s*</sup>", r"^{\1}", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"<sub>\s*([^<]+?)\s*</sub>", r"_{\1}", limpio, flags=re.IGNORECASE)
    limpio = limpio.replace("**", "")
    limpio = re.sub(r"\s+", " ", limpio).strip()
    return limpio


def _extraer_solucion(texto_unidad: str) -> tuple[str, Solucion]:
    """Separa ``texto_unidad`` en ``(enunciado_md, Solucion)`` sin inventar pasos."""
    m_sol = SOLUCION_MARCADOR_RE.search(texto_unidad)
    if m_sol:
        enunciado = texto_unidad[: m_sol.start()].strip()
        bloque_sol = (m_sol.group(2).strip() + "\n" + texto_unidad[m_sol.end() :]).strip()

        respuesta_final: str | None = None
        m_resp = RESPUESTA_MARCADOR_RE.search(bloque_sol)
        if m_resp:
            raw_resp = m_resp.group(2).strip()
            latex_resp = _extraer_latex_representativo(raw_resp)
            respuesta_final = latex_resp or raw_resp
            bloque_sin_resp = (
                bloque_sol[: m_resp.start()].strip()
                + "\n"
                + bloque_sol[m_resp.end() :].strip()
            ).strip()
        else:
            bloque_sin_resp = bloque_sol

        pasos: list[PasoSolucion] = []
        # Intentar dividir por "Paso N" o lista numerada
        matches_pasos = list(PASO_ENCABEZADO_RE.finditer(bloque_sin_resp))
        if matches_pasos:
            for idx, mp in enumerate(matches_pasos, start=1):
                ini = mp.start()
                fin = (
                    matches_pasos[idx].start()
                    if idx < len(matches_pasos)
                    else len(bloque_sin_resp)
                )
                fragmento = bloque_sin_resp[ini:fin].strip()
                titulo_paso = mp.group(3).strip()
                if len(titulo_paso) > 70:
                    titulo_paso = f"Paso {idx}"
                pasos.append(
                    PasoSolucion(
                        n=idx,
                        titulo=titulo_paso or f"Paso {idx}",
                        latex=_extraer_latex_representativo(fragmento),
                        explicacion=fragmento,
                    )
                )
        else:
            # Dividir por párrafos no vacíos
            parrafos = [p.strip() for p in re.split(r"\n\s*\n", bloque_sin_resp) if p.strip()]
            for idx, parrafo in enumerate(parrafos, start=1):
                pasos.append(
                    PasoSolucion(
                        n=idx,
                        titulo=f"Paso {idx}",
                        latex=_extraer_latex_representativo(parrafo),
                        explicacion=parrafo,
                    )
                )

        if not pasos and respuesta_final:
            pasos.append(
                PasoSolucion(
                    n=1,
                    titulo="Respuesta de la fuente",
                    latex=respuesta_final,
                    explicacion=f"Respuesta indicada en la fuente: {respuesta_final}",
                )
            )
            estado = "parcial"
        elif pasos:
            estado = "completa" if (respuesta_final or len(pasos) >= 2) else "parcial"
        else:
            return enunciado or texto_unidad.strip(), Solucion(
                estado="sin_solucion",
                respuesta_final_latex=None,
                pasos=[],
            )

        return enunciado or texto_unidad.strip(), Solucion(
            estado=estado,  # type: ignore[arg-type]
            respuesta_final_latex=respuesta_final,
            pasos=pasos,
        )

    # Caso: no hay bloque "Solución:", pero sí una línea "R/ ..." o "Respuesta:"
    m_resp = RESPUESTA_INLINE_R_RE.search(texto_unidad) or RESPUESTA_MARCADOR_RE.search(texto_unidad)
    if m_resp:
        enunciado = (
            texto_unidad[: m_resp.start()].strip()
            + "\n"
            + texto_unidad[m_resp.end() :].strip()
        ).strip()
        raw_resp = _normalizar_respuesta_texto(
            m_resp.group(1 if m_resp.re is RESPUESTA_INLINE_R_RE else 2).strip()
        )
        latex_resp = _extraer_latex_representativo(raw_resp) or raw_resp
        return enunciado or texto_unidad.strip(), Solucion(
            estado="parcial",
            respuesta_final_latex=latex_resp,
            pasos=[
                PasoSolucion(
                    n=1,
                    titulo="Respuesta de la fuente",
                    latex=latex_resp,
                    explicacion=f"La fuente indica la respuesta: {raw_resp}",
                )
            ],
        )

    return texto_unidad.strip(), Solucion(
        estado="sin_solucion",
        respuesta_final_latex=None,
        pasos=[],
    )


def _numero_de_unidad(unit_id: str, titulo: str, cuerpo: str, orden: int) -> str:
    m_id = NUM_EN_ID_RE.search(unit_id)
    if m_id:
        return str(int(m_id.group(1)))
    m_txt = NUM_EN_TEXTO_RE.match(cuerpo)
    if m_txt:
        return str(int(m_txt.group(1)))
    m_tit = re.search(r"\b(\d{1,3})\b", titulo)
    if m_tit:
        return str(int(m_tit.group(1)))
    return str(orden)


def _titulo_limpio_ejercicio(titulo_unidad: str, numero: str) -> str:
    limpio = re.sub(
        r"^(?:problema|ejercicio|pregunta)\s+\d+\s*[—:\-]\s*",
        "",
        titulo_unidad.strip(),
        flags=re.IGNORECASE,
    ).strip()
    return limpio or f"Ejercicio {numero}"


def extraer_ejercicios_documento(
    slug: str,
    *,
    units_dir: Path = UNITS_DIR,
    content_dir: Path = CONTENT_DIR,
    repo_root: Path = REPO_ROOT,
) -> ConjuntoEjercicios:
    """Extrae y valida ejercicios heurísticamente desde ``data/units/<slug>/``."""
    manifest_path = units_dir / slug / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"No existe {manifest_path}. Ejecuta primero 20_segmentar.py --doc {slug}"
        )

    raw_manifest = leer_json(manifest_path)
    manifiesto = ManifiestoUnidades.model_validate(raw_manifest)
    respuestas_finales = _parsear_respuestas_finales(
        str(raw_manifest.get("respuestas_finales_md") or "")
    )
    ejercicios: list[Ejercicio] = []

    for unidad in manifiesto.units:
        md_path = resolver_ruta(unidad.markdown_file, base=repo_root)
        if not md_path.is_file():
            # Respaldo: buscar por basename dentro de units_dir / slug
            candidato = units_dir / slug / Path(unidad.markdown_file).name
            if not candidato.is_file():
                continue
            md_path = candidato

        cuerpo = _limpiar_encabezado_unidad(md_path.read_text(encoding="utf-8"))
        if not cuerpo:
            continue

        es_doc_problemas = unidad.kind in ("discusion", "repaso", "evaluacion")
        es_seccion_ejercicios = any(
            kw in unidad.title.lower() for kw in SECCIONES_EJERCICIOS_KEYWORDS
        )

        if es_doc_problemas:
            # Ignorar unidad de introducción si no empieza con problema numerado
            if unidad.id.endswith("::introduccion") and not NUM_EN_TEXTO_RE.match(cuerpo):
                continue

            enunciado, solucion = _extraer_solucion(cuerpo)
            numero = _numero_de_unidad(unidad.id, unidad.title, enunciado, unidad.order)
            if solucion.estado == "sin_solucion" and numero in respuestas_finales:
                resp_txt = _normalizar_respuesta_texto(respuestas_finales[numero])
                latex_resp = _extraer_latex_representativo(resp_txt) or resp_txt
                solucion = Solucion(
                    estado="parcial",
                    respuesta_final_latex=latex_resp,
                    pasos=[
                        PasoSolucion(
                            n=1,
                            titulo="Respuesta oficial de la discusión",
                            latex=latex_resp,
                            explicacion=f"Respuesta registrada al final del documento: {resp_txt}",
                        )
                    ],
                )
            titulo_ej = _titulo_limpio_ejercicio(unidad.title, numero)
            ej_id = f"{unidad.id}#ej-01"
            payload_hash = sha256_texto(f"{ej_id}|{enunciado}|{solucion.model_dump_json()}")

            ejercicios.append(
                Ejercicio(
                    id=ej_id,
                    doc=slug,
                    unit_id=unidad.id,
                    numero=numero,
                    titulo=titulo_ej,
                    enunciado_md=enunciado,
                    figuras=list(unidad.figures),
                    temas=list(unidad.temas),
                    dificultad=None,
                    source=ProcedenciaEjercicio(
                        doc=slug,
                        page=unidad.pages[0],
                        bbox=None,
                    ),
                    solucion=solucion,
                    metodo="regex",
                    hash=f"sha256:{payload_hash}",
                )
            )
        elif es_seccion_ejercicios:
            # Extraer ítems numerados dentro de Tarea Previa / Cuestionario / Ejercicios
            matches = list(SUBPROBLEMA_LISTA_RE.finditer(cuerpo))
            for idx, m in enumerate(matches, start=1):
                ini = m.start()
                fin = matches[idx].start() if idx < len(matches) else len(cuerpo)
                bloque = cuerpo[ini:fin].strip()
                enunciado, solucion = _extraer_solucion(bloque)
                numero = m.group(1)
                primera_linea = m.group(2).strip()
                titulo_ej = (
                    primera_linea[:68].rstrip(",;:") + "…"
                    if len(primera_linea) > 70
                    else primera_linea
                )
                ej_id = f"{unidad.id}#ej-{idx:02d}"
                payload_hash = sha256_texto(
                    f"{ej_id}|{enunciado}|{solucion.model_dump_json()}"
                )
                ejercicios.append(
                    Ejercicio(
                        id=ej_id,
                        doc=slug,
                        unit_id=unidad.id,
                        numero=numero,
                        titulo=titulo_ej or f"Ejercicio {numero}",
                        enunciado_md=enunciado,
                        figuras=list(unidad.figures),
                        temas=list(unidad.temas),
                        dificultad=None,
                        source=ProcedenciaEjercicio(
                            doc=slug,
                            page=unidad.pages[0],
                            bbox=None,
                        ),
                        solucion=solucion,
                        metodo="regex",
                        hash=f"sha256:{payload_hash}",
                    )
                )

    conjunto = ConjuntoEjercicios(
        doc=slug,
        ejercicios=ejercicios,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    # Validación estricta antes de escribir
    validado = ConjuntoEjercicios.model_validate(conjunto.model_dump())
    destino = content_dir / f"{slug}.ejercicios.json"
    escribir_json(destino, validado.model_dump())
    return validado


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Etapa 4: extrae ejercicios heurísticamente y valida con Pydantic."
    )
    parser.add_argument(
        "--doc",
        action="append",
        dest="docs",
        help="Slug del documento a procesar (repetible).",
    )
    parser.add_argument(
        "--todos",
        action="store_true",
        help="Procesa todos los documentos segmentados en data/units/.",
    )
    parser.add_argument(
        "--units-dir",
        type=Path,
        default=UNITS_DIR,
        help="Directorio de unidades (por defecto data/units).",
    )
    parser.add_argument(
        "--content-dir",
        type=Path,
        default=CONTENT_DIR,
        help="Directorio de salida para ejercicios JSON (por defecto data/content).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    if args.docs:
        slugs = list(dict.fromkeys(args.docs))
    elif args.todos:
        slugs = (
            sorted(
                p.name
                for p in args.units_dir.iterdir()
                if p.is_dir() and (p / "manifest.json").is_file()
            )
            if args.units_dir.is_dir()
            else []
        )
    else:
        parser.error("Indica al menos un --doc <slug> o usa --todos.")

    if not slugs:
        print("No se encontraron documentos segmentados para extraer ejercicios.")
        return 0

    errores = 0
    for slug in slugs:
        try:
            conjunto = extraer_ejercicios_documento(
                slug,
                units_dir=args.units_dir,
                content_dir=args.content_dir,
            )
            con_sol = sum(
                1 for e in conjunto.ejercicios if e.solucion.estado != "sin_solucion"
            )
            print(
                f"[OK] {slug}: {len(conjunto.ejercicios)} ejercicios "
                f"(con solución: {con_sol}, sin_solucion: {len(conjunto.ejercicios) - con_sol})"
            )
        except Exception as exc:
            errores += 1
            print(f"[ERROR] {slug}: {exc}", file=sys.stderr)

    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
