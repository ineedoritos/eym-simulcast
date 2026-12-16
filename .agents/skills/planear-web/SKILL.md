---
name: planear-web
description: "Planea la web de estudio de EYM (Electricidad y Magnetismo): entrevista de descubrimiento, alcance del MVP, elección de stack, mapa de páginas, guías de UI, roadmap y criterios de aceptación, dejando todo escrito en docs/. Úsala cuando el usuario pida planear, definir alcance, priorizar funciones, elegir tecnología o diseñar pantallas de la web. No usar para implementar código ni para procesar documentos del corpus (usar ingerir-corpus)."
---

# Planear la web EYM (Escena B)

Objetivo: convertir ideas sueltas en un plan escrito y aprobado dentro de `docs/`.

## Antes de empezar

Sigue el protocolo de la skill `contexto-proyecto`. Si ya hay respuestas en `docs/`, no las vuelvas a preguntar: continúa desde el primer paso incompleto.

## Fases (en orden)

### 1. Descubrimiento
- Haz las preguntas de `references/preguntas-descubrimiento.md` en rondas de **máximo 5**, con opciones recomendadas cuando aplique.
- Si el usuario ya dio un dato, no lo preguntes.
- Cierra la fase cuando puedas llenar `docs/producto/vision.md` sin hipótesis sin marcar.

### 2. Producto
- Actualiza `docs/producto/vision.md` y `docs/producto/alcance-mvp.md`.
- Todo lo que el usuario no confirmó queda bajo `Supuestos` y se lo mencionas al final.

### 3. Arquitectura
- Propón **2–3 opciones de stack** con ventajas, desventajas y costo (prioriza simplicidad, que una persona lo mantenga y que funcione en el hardware actual sin GPU).
- Espera la elección del usuario. Luego escribe `docs/arquitectura/stack.md` y añade un ADR en `docs/arquitectura/decisiones.md`.
- La web debe consumir la misma base SQLite/FTS5 que produce la Escena A (o su API), no duplicar contenido.

### 4. Experiencia
- Escribe el mapa de páginas en `docs/diseno/paginas.md` (ruta, propósito, contenido, acciones, estados vacío/error/carga).
- Escribe las guías visuales en `docs/diseno/ui-guidelines.md` (tono, color, tipografía, componentes base).

### 5. Plan maestro
- Rellena `docs/plan/plan-maestro.md` con la plantilla de `references/plantilla-plan-maestro.md`: fases, hitos, entregables, criterios de aceptación y riesgos.
- Cada fase debe poder verificarse sin ambigüedad.

### 6. Operación
- Documenta en `docs/operacion/comandos.md` los comandos reales (instalar, desarrollo, pruebas, build, despliegue) cuando existan; si aún no hay código, márcalo como pendiente.

### 7. Cierre
- Resume: decisiones tomadas, supuestos abiertos y siguiente acción concreta.
- Actualiza la línea de "Estado actual" de `AGENTS.md` si cambió la fase del proyecto.

## Límites

- No escribas código de la aplicación en esta skill; solo documentos y, si acaso, ejemplos ilustrativos cortos.
- No inventes requisitos legales ni funcionalidades: si importan, pregunta.
- Mantén cada doc por debajo de ~150 líneas; si crece, divide y enlaza.
