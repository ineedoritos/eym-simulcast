# Arquitectura de generación de video con ManimCE

> **Estado:** estructura, plantillas, CLI y escena piloto implementados; instalación de `.venv-manim`/LaTeX/`ffmpeg` pendiente de aprobación y espacio en disco · Última actualización: 2026-12-18 · Complementa [explicaciones-video.md](../diseno/explicaciones-video.md).

## Motor elegido
**ManimCE (Manim Community Edition)** — gratuito y de código abierto.

### Por qué ManimCE
- Programa **gráficas, geometría, vectores, circuitos y transiciones limpias** en Python reproducible en lugar de editar a mano.
- Soporte nativo de **fórmulas en LaTeX** (`MathTex` / `Tex`) ideal para Electricidad y Magnetismo.
- Renderizado **100 % local** sin costos por minuto de video.
- Versionable como código: si se corrige un signo o una fórmula, solo se vuelve a renderizar la escena.

## Flujo de extremo a extremo

```text
ejercicio validado (data/content/<slug>.ejercicios.json)
        │
        ▼
guion_md (6 etapas pedagógicas, revisión humana)
        │
        ▼
escena ManimCE (videos/escenas/<slug>/<id>.py)
        │
        ▼
render local (data/videos/<slug>/<id>.mp4, fuera de Git)
        │
        ▼
vista web (/media/videos/...) + fallback al guion_md
```

## Estructura de directorios implementada
- `videos/guiones/` → guiones pedagógicos en Markdown de 6 etapas (`*.md`) y guiones de narración TTS (`*.narracion.json`, versionables en Git). Piloto: `videos/guiones/discusion-01/problema-01-ej-01.md`.
- `videos/escenas/` → scripts Python de escenas ManimCE (versionables en Git). Piloto: `videos/escenas/discusion-01/problema_01_ej_01.py`.
- `videos/plantillas/componentes_eym.py` → componentes reutilizables de EYM (flechas de campo, cargas, ejes, bloques de pasos, encabezados de etapa y tarjeta de verificación). Importable sin `manim` instalado.
- `pipeline/60_videos.py` → CLI (`estado-entorno`, `verificar`, `sintetizar-tts`, `adjuntar-guion`, `generar-escena`, `render`).
- `pipeline/65_revisar_video_llm.py` → gate de revisión visual por etapa (`extraer` 1 PNG por etapa en `data/videos/_qa/` para subagente revisor o `evaluar` con VLM vía `.env`).
- `data/videos/` → `.mp4` renderizados, audios TTS (`_tts/`) y cachés (**no se suben a Git**; cubierto por `data/` en `.gitignore`). Servidos de forma segura en `/media/videos/{slug}/{archivo}` (también admite `url_video` externo en CDN como Cloudflare R2).

## Entorno y dependencias (pendiente de instalar)
Para no mezclar dependencias pesadas con el entorno base del pipeline/web:
- Entorno virtual separado: `.venv-manim/` (**pendiente**)
- Paquete principal: `manim` (Community Edition, **pendiente**)
- Requisitos del sistema para render completo:
  - `ffmpeg` (ensamblado de video/audio, **pendiente**)
  - Distribución LaTeX liviana (ej. MiKTeX o TeX Live) para `MathTex` — **MiKTeX detectado en el equipo actual** (`python pipeline/60_videos.py estado-entorno`)
- **Resolución recomendada:**
  - Borrador rápido: `-ql` (480p, 15 fps) para revisar sincronía y fórmulas.
  - Entrega final: `-qh` (1080p, 60 fps) o `-qm` (720p, 30 fps) para ahorrar espacio en disco.

## Reglas de calidad y seguridad
1. **Validar fórmulas antes de renderizar:** todo ejercicio debe pasar limpio en `50_calidad.py` y tener sus respuestas en LaTeX sin basura Unicode.
2. **Duración objetivo:** 3–8 minutos por problema, dividido en escenas cortas por etapa pedagógica.
3. **Voz opcional (TTS):** puede añadirse en una etapa posterior; el video debe ser entendible incluso en silencio gracias a títulos, colores consistentes y ecuaciones bien espaciadas.
4. **Control de disco:** vigilar el espacio libre antes de instalar LaTeX/Manim y limpiar cachés parciales de `media/` tras renderizar.
5. **Regla de parada del gate visual (`65_revisar_video_llm.py` / subagente):**
   - **Máximo 2 iteraciones** cuando el promedio sea `>= 8.5` (o todas las etapas `>= 8.5`, sin errores críticos) y el porcentaje aprobado sea `>= 85 %` (en 6 etapas equivale a `6/6`).
   - **Máximo 3 iteraciones en total** si tras la iteración 2 aún queda alguna etapa `< 8.5` o algún bloqueante (glifo roto, error físico/dimensional o recorte).
   - Al llegar a la iteración 3 se detiene siempre para controlar tokens: si persisten observaciones, se marca el video para revisión humana en lugar de seguir iterando.
