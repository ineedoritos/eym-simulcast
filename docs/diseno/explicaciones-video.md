# Funcionalidad: Clases en video de solución por problema

> **Estado:** MVP implementado (esquema, BD, API, UI web con fallback a guion, piloto ManimCE); render local `.mp4` pendiente de instalar `.venv-manim`/LaTeX/`ffmpeg` · Última actualización: 2026-12-18

## Objetivo
Incorporar **explicaciones en video** asociadas a cada ejercicio del corpus, concebidas como **clases magistrales de solución** con el estándar pedagógico de las mejores universidades del mundo (MIT, Stanford, ETH, Caltech): no solo mostrar el resultado ni sustituir valores, sino construir **intuición física, rigor matemático y criterio de verificación**.

## Principios pedagógicos de la "clase de solución"
Cada video-lección debe seguir esta estructura:

1. **Lectura estratégica e intuición física (0:00–1:00)**
   - Qué fenómeno está ocurriendo realmente antes de escribir ecuaciones.
   - Esquema / diagrama de cuerpo libre, geometría o circuito dibujado con claridad.
   - Qué se pregunta y qué datos son relevantes (o qué suposiciones se hacen).
2. **Modelo físico y leyes aplicables**
   - Selección justificada de la ley o principio (Coulomb, Gauss, Kirchhoff, Biot-Savart, Faraday-Lenz, etc.).
   - Por qué aplica ese principio y por qué otros serían menos eficientes o inválidos aquí.
3. **Derivación paso a paso (simbólica primero)**
   - Resolver algebraicamente en símbolos antes de sustituir números.
   - Explicar cada paso clave, signo, sistema de coordenadas y convención vectorial.
   - Conectar cada ecuación con su significado físico.
4. **Cálculo numérico y unidades**
   - Sustitución limpia con prefijos y cifras significativas.
   - Consistencia de unidades en el Sistema Internacional (SI).
5. **Verificación de nivel universitario (sanity checks)**
   - Análisis dimensional.
   - Casos límite ($r \to \infty$, $t \to 0$, $q \to 0$, simetría).
   - Revisión de orden de magnitud y signo/dirección física.
6. **Errores comunes y extensión**
   - Las 1–2 trampas típicas de examen en ese problema.
   - Una pregunta rápida o variación para consolidar el concepto.

## Alcance funcional (MVP de esta funcionalidad)
- **Vínculo con ejercicios:** cada ejercicio (`<slug>::<unidad>#ej-NN`) puede tener opcionalmente un bloque `video_explicacion` con:
  - `estado`: `pendiente | guion | generado | revisado`
  - `titulo`: título breve de la clase
  - `duracion_seg`: duración estimada o real
  - `guion_md`: guion estructurado con las 6 secciones pedagógicas
  - `url_video` o `ruta_local`: enlace/archivo del video (opcional hasta que se genere)
  - `origen`: `docente | ia_asistida | curado`
- **Visualización en la web:**
  - Botón/pestaña *"Ver clase de solución"* dentro de la tarjeta del ejercicio, separado de la respuesta corta oficial.
  - Si aún no hay video renderizado, mostrar el **guion de clase estructurado** listo para grabar o convertir a video.
- **Trazabilidad:** nunca presentar una clase generada como material oficial de la cátedra si no proviene de la fuente original.

## Pipeline sugerido (ManimCE — Manim Community Edition)
Ver el detalle técnico en [pipeline-video-manim.md](../arquitectura/pipeline-video-manim.md). En resumen:
1. Tomar el ejercicio limpio y validado (`data/content/<slug>.ejercicios.json`, con fórmulas KaTeX/LaTeX correctas).
2. Generar el `guion_md` con estructura de 6 etapas (apoyado por IA y revisión humana).
3. Generar una escena Python de **ManimCE** (`Scene`) con gráficas, geometría, fórmulas LaTeX y transiciones limpias.
4. Renderizar el video en local (con TTS opcional sincronizado por escena) hacia `data/videos/` (fuera de Git).
5. Enlazar el video/guion al ejercicio y exponerlo en `backend/`.

## Criterios de aceptación
- [x] El esquema de ejercicio acepta `video_explicacion` de forma opcional sin romper los ejercicios existentes (`pipeline/esquemas.py`, tabla `video_explanations` en `pipeline/40_indexar.py`).
- [x] Un ejercicio piloto (`discusion-01::problema-01#ej-01`) cuenta con un `guion_md` completo siguiendo las 6 etapas pedagógicas (`videos/guiones/discusion-01/problema-01-ej-01.md`) y escena ManimCE (`videos/escenas/discusion-01/problema_01_ej_01.py`).
- [x] La vista web muestra el botón *"Ver clase de solución"*, el estado del video/guion, distingue su origen (`docente` / `ia_asistida` / `curado`) y hace fallback al guion estructurado si no hay `.mp4`.
- [x] No se versionan videos pesados ni secretos dentro de Git (`data/videos/` ignorado vía `data/`).

## No objetivos
- Generar videos largos de 40–60 minutos por un solo problema.
- Sustituir la verificación humana de rigor físico y signos antes de marcar una clase como `revisado`.
