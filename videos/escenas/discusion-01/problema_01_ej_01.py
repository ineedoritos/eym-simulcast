"""Escena ManimCE piloto: discusion-01::problema-01#ej-01.

Problema: moneda de cobre de 3.11 g con carga neta +1.15e-7 C.
Sigue las 6 etapas pedagógicas definidas en docs/diseno/explicaciones-video.md.
Si existe ``data/videos/_tts/discusion-01/problema_01_ej_01/manifest.json``,
añade y sincroniza automáticamente la narración de voz por etapa.

Render local (requiere .venv-manim + ffmpeg + LaTeX):
    python pipeline/60_videos.py render --escena videos/escenas/discusion-01/problema_01_ej_01.py --clase ClaseCuantizacionCarga --calidad l
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from videos.plantillas.componentes_eym import (
    PALETA_EYM,
    crear_bloque_paso,
    crear_carga_puntual,
    crear_encabezado_etapa,
    crear_flecha_campo,
    crear_tarjeta_verificacion,
)

EJERCICIO_ID = "discusion-01::problema-01#ej-01"
DURACION_OBJETIVO_SEG = 270
TTS_DIR = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "videos"
    / "_tts"
    / "discusion-01"
    / "problema_01_ej_01"
)

try:
    from manim import (
        DOWN,
        LEFT,
        RIGHT,
        UP,
        Circle,
        FadeIn,
        FadeOut,
        MathTex,
        Scene,
        Text,
        VGroup,
        Write,
    )
except ImportError:  # Permite importar y validar sintaxis sin ManimCE instalado
    Scene = object  # type: ignore[misc,assignment]


def _cargar_manifest_tts() -> dict[int, dict[str, Any]]:
    manifest_path = TTS_DIR / "manifest.json"
    if not manifest_path.is_file():
        return {}
    datos = json.loads(manifest_path.read_text(encoding="utf-8"))
    mapa: dict[int, dict[str, Any]] = {}
    for item in datos.get("etapas", []):
        num = int(item["etapa"])
        archivo = TTS_DIR / str(item["archivo"])
        if archivo.is_file():
            mapa[num] = {
                "path": str(archivo),
                "duracion": float(item.get("duracion_seg") or 0.0),
            }
    return mapa


class ClaseCuantizacionCarga(Scene):
    """Clase magistral de 6 etapas sobre cuantización de la carga eléctrica."""

    def _iniciar_audio(
        self, tts_map: dict[int, dict[str, Any]], etapa: int
    ) -> float:
        info = tts_map.get(etapa)
        if not info:
            return 0.0
        self.add_sound(info["path"])
        return float(info["duracion"])

    def _esperar_resto(
        self, duracion_audio: float, tiempo_animado: float, *, minimo: float = 1.5
    ) -> None:
        if duracion_audio > 0:
            restante = max(0.6, duracion_audio - tiempo_animado + 0.5)
            self.wait(restante)
        else:
            self.wait(minimo)

    def construct(self) -> None:
        self.camera.background_color = PALETA_EYM["fondo"]
        tts_map = _cargar_manifest_tts()

        # Etapa 1: Lectura estratégica e intuición física
        dur1 = self._iniciar_audio(tts_map, 1)
        h1 = crear_encabezado_etapa(
            1,
            "Lectura estratégica e intuición física",
            subtitulo="Moneda de cobre neutra a la que se le retiran electrones",
        )
        moneda = Circle(
            radius=1.1,
            fill_color="#B45309",
            fill_opacity=0.85,
            stroke_color=PALETA_EYM["texto"],
            stroke_width=2.5,
        ).shift(LEFT * 2.5)
        etq_moneda = MathTex(
            r"m = 3.11\ \mathrm{g},\quad Z = 29,\quad M = 63.5\ \mathrm{g/mol}",
            font_size=26,
            color=PALETA_EYM["texto"],
        ).next_to(moneda, DOWN, buff=0.35)
        electron = crear_carga_puntual("-", radio=0.22, etiqueta="e^-").move_to(
            moneda.get_right() + RIGHT * 1.4 + UP * 0.5
        )
        flecha = crear_flecha_campo(
            moneda.get_right() + RIGHT * 0.1,
            electron.get_left() + LEFT * 0.1,
            tipo="E",
        )
        carga_final = MathTex(
            r"Q = +1.15 \times 10^{-7}\ \mathrm{C}",
            font_size=34,
            color=PALETA_EYM["carga_pos"],
        ).shift(RIGHT * 2.6 + DOWN * 0.6)

        self.play(FadeIn(h1), FadeIn(moneda), Write(etq_moneda), run_time=2.5)
        self.play(FadeIn(flecha), FadeIn(electron), Write(carga_final), run_time=2.5)
        self._esperar_resto(dur1, 5.0)
        self.play(
            FadeOut(VGroup(h1, moneda, etq_moneda, electron, flecha, carga_final)),
            run_time=0.8,
        )

        # Etapa 2: Modelo físico y leyes aplicables
        dur2 = self._iniciar_audio(tts_map, 2)
        h2 = crear_encabezado_etapa(2, "Modelo físico y leyes aplicables")
        b_cuant = crear_bloque_paso(
            "Cuantización de la carga",
            r"Q = N_{\mathrm{ret}}\,e",
            nota="e = 1.602 × 10⁻¹⁹ C",
        )
        b_esteq = crear_bloque_paso(
            "Estequiometría atómica",
            r"N_{e,\mathrm{total}} = Z \left(\frac{m}{M}\right) N_A",
            nota="Nₐ = 6.022 × 10²³ mol⁻¹",
        )
        leyes = VGroup(b_cuant, b_esteq).arrange(DOWN, buff=0.65).shift(DOWN * 0.3)
        self.play(FadeIn(h2), FadeIn(b_cuant), run_time=2.5)
        self.wait(1.5 if dur2 > 0 else 0.3)
        self.play(FadeIn(b_esteq), run_time=2.5)
        self._esperar_resto(dur2, 6.5 if dur2 > 0 else 5.3)
        self.play(FadeOut(VGroup(h2, leyes)), run_time=0.8)

        # Etapa 3: Derivación simbólica primero
        dur3 = self._iniciar_audio(tts_map, 3)
        h3 = crear_encabezado_etapa(3, "Derivación paso a paso (simbólica)")
        eq_a = MathTex(r"(a)\quad N_{\mathrm{ret}} = \frac{Q}{e}", font_size=40)
        eq_b = MathTex(
            r"(b)\quad f = \frac{N_{\mathrm{ret}}}{N_{e,\mathrm{total}}} = \frac{Q\,M}{e\,Z\,m\,N_A}",
            font_size=40,
        )
        derivacion = VGroup(eq_a, eq_b).arrange(DOWN, buff=0.7).shift(DOWN * 0.25)
        self.play(FadeIn(h3), Write(eq_a), run_time=2.5)
        self.wait(2.0 if dur3 > 0 else 1.0)
        self.play(Write(eq_b), run_time=3.0)
        self._esperar_resto(dur3, 7.5)
        self.play(FadeOut(VGroup(h3, derivacion)), run_time=0.8)

        # Etapa 4: Cálculo numérico y unidades
        dur4 = self._iniciar_audio(tts_map, 4)
        h4 = crear_encabezado_etapa(4, "Cálculo numérico y unidades")
        num_a = MathTex(
            r"N_{\mathrm{ret}} = \frac{1.15\times 10^{-7}\ \mathrm{C}}{1.602\times 10^{-19}\ \mathrm{C}} = 7.18\times 10^{11}",
            font_size=34,
        )
        num_n = MathTex(
            r"N_{e,\mathrm{total}} = 29\left(\frac{3.11\ \mathrm{g}}{63.5\ \mathrm{g/mol}}\right)(6.022\times 10^{23}\ \mathrm{mol^{-1}}) = 8.55\times 10^{23}",
            font_size=30,
        )
        num_f = MathTex(
            r"f = \frac{7.18\times 10^{11}}{8.55\times 10^{23}} = 8.39\times 10^{-13}",
            font_size=36,
            color=PALETA_EYM["verificacion"],
        )
        bloque_num = VGroup(num_a, num_n, num_f).arrange(DOWN, buff=0.5).shift(DOWN * 0.2)
        self.play(FadeIn(h4), Write(num_a), run_time=2.5)
        self.wait(2.5 if dur4 > 0 else 0.5)
        self.play(Write(num_n), run_time=3.0)
        self.wait(2.5 if dur4 > 0 else 0.5)
        self.play(Write(num_f), run_time=2.5)
        self._esperar_resto(dur4, 13.0 if dur4 > 0 else 9.0, minimo=2.0)
        self.play(FadeOut(VGroup(h4, bloque_num)), run_time=0.8)

        # Etapa 5: Verificación (sanity checks)
        dur5 = self._iniciar_audio(tts_map, 5)
        h5 = crear_encabezado_etapa(5, "Verificación de nivel universitario")
        tarjeta = crear_tarjeta_verificacion(
            [
                "Dimensiones: [Q]/[e] = 1 y f es adimensional.",
                "Límite Q → 0: N_ret → 0 y f → 0 (moneda neutra).",
                "Orden de magnitud: 10¹² / 10²⁴ ≈ 10⁻¹² (coincide).",
                "Signo físico: retirar electrones deja carga positiva.",
            ],
            titulo="Sanity checks",
        ).shift(DOWN * 0.25)
        self.play(FadeIn(h5), FadeIn(tarjeta), run_time=2.5)
        self._esperar_resto(dur5, 2.5, minimo=2.0)
        self.play(FadeOut(VGroup(h5, tarjeta)), run_time=0.8)

        # Etapa 6: Errores comunes y extensión
        dur6 = self._iniciar_audio(tts_map, 6)
        h6 = crear_encabezado_etapa(6, "Errores comunes y extensión")
        errores = VGroup(
            Text(
                "1. Olvidar multiplicar por Z = 29 (electrones por átomo).",
                font_size=24,
                color=PALETA_EYM["alerta"],
            ),
            Text(
                "2. Redondear moles antes de tiempo (pierde precisión).",
                font_size=24,
                color=PALETA_EYM["alerta"],
            ),
            Text(
                "Extensión: ¿cómo cambia f para aluminio (Z=13, M=27.0)?",
                font_size=24,
                color=PALETA_EYM["acento"],
            ),
        ).arrange(DOWN, buff=0.45, aligned_edge=LEFT).shift(DOWN * 0.25)
        self.play(FadeIn(h6), FadeIn(errores), run_time=2.5)
        self._esperar_resto(dur6, 2.5, minimo=2.5)
        self.play(FadeOut(VGroup(h6, errores)), run_time=0.8)
