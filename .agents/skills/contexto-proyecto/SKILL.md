---
name: contexto-proyecto
description: "Carga el contexto de EYM SIMULCAST (Electricidad y Magnetismo) antes de planear, diseñar, implementar o revisar cualquier cambio. Úsala siempre que la tarea afecte el corpus de libros/presentaciones, la extracción, la base de conocimiento o la web de estudio. No usar para preguntas generales de programación ni tareas ajenas al proyecto."
---

# Contexto del proyecto

Objetivo: tener el contexto mínimo y actualizado, sin leer todo `docs/` de golpe.

## Protocolo

1. **Núcleo (léelo siempre, son cortos):**
   - `docs/producto/vision.md`
   - `docs/producto/alcance-mvp.md`
   - `docs/plan/plan-maestro.md`

2. **Según la tarea**, lee además:

   | Tarea | Docs adicionales |
   |---|---|
   | Ingerir/extraer material (libros, presentaciones, guías, escaneos) | `docs/corpus/arquitectura-extraccion.md`, `docs/corpus/progreso.md` (fila del documento), `docs/corpus/esquema-contenido.md` |
   | Consultar contenido del corpus sin abrir PDFs (modo provisional) | `docs/corpus/texto/README.md` y solo el `.md` del slug necesario |
   | Dudas sobre herramientas de extracción, costos o inventario | `docs/corpus/inventario.md`, `docs/corpus/arquitectura-extraccion.md` (secciones 2–3) |
   | Producto, alcance, prioridades | `docs/arquitectura/decisiones.md` |
   | Arquitectura, stack, datos, API | `docs/arquitectura/stack.md`, `docs/arquitectura/decisiones.md` |
   | Pantallas, UX, estilos | `docs/diseno/paginas.md`, `docs/diseno/ui-guidelines.md` |
   | Ejecutar, probar, desplegar | `docs/operacion/comandos.md` |
   | Trabajar con Git/GitHub (ramas, commits, PRs, releases) | Carga la skill `flujo-github` y lee `docs/operacion/comandos.md` (sección GitHub) |
   | Crear/planificar issues y tareas de agentes en Discussions | `docs/operacion/issues-y-tareas-agentes.md` + skills `gestionar-issues` y `tareas-agentes` |
   | Dudas sobre este sistema de contexto | `docs/gestion-del-contexto.md` |

3. **Detecta huecos:** si un doc está marcado `PENDIENTE` o `BORRADOR`, no asumas su contenido: pregunta o propón y déjalo escrito como supuesto.
4. **Detecta contradicciones:** si un doc y el código no coinciden, para saber *cómo es* gana el código, pero avisa y corrige el doc.
5. **No leas** otros docs ni archivos de `data/` salvo que la tarea lo exija; recuerda la regla `optimizacion-tokens`.

## Al terminar de leer

Resume en 2–4 líneas el contexto relevante (escena, estado, restricción y decisión pendiente más importante) y continúa con la tarea. No pidas al usuario que repita lo que ya está en `docs/`.
