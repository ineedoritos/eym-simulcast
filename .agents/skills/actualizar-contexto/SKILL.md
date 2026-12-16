---
name: actualizar-contexto
description: "Sincroniza docs/ con lo que realmente se decidió o implementó en EYM SIMULCAST. Úsala al terminar una tarea que cambie producto, corpus, arquitectura, datos, UI, comandos o convenciones. No usar para cambios triviales que no alteran ninguna decisión (typos, formato, retoques sin efecto)."
---

# Actualizar contexto

Objetivo: que la siguiente sesión (o el siguiente agente) entienda el proyecto sin preguntar lo que ya se decidió.

## Cuándo actualizar qué

| Cambio producido | Doc a actualizar |
|---|---|
| Idea, público, propuesta de valor o alcance de una escena | `docs/producto/vision.md` y/o `docs/producto/alcance-mvp.md` |
| Decisión de extracción, herramienta, cascada o costo | `docs/corpus/arquitectura-extraccion.md` + ADR en `docs/arquitectura/decisiones.md` |
| Documento procesado, atascado o descartado | `docs/corpus/progreso.md` (y `docs/corpus/inventario.md` si es material nuevo) |
| Cambio en el esquema de lección/ejercicio/solución | `docs/corpus/esquema-contenido.md` + `docs/corpus/arquitectura-extraccion.md` |
| Tecnología, proveedor, integración o estructura | `docs/arquitectura/stack.md` + ADR en `docs/arquitectura/decisiones.md` |
| Pantalla, ruta, acción o estado nuevo | `docs/diseno/paginas.md` y/o `docs/diseno/ui-guidelines.md` |
| Script, comando, entorno o despliegue | `docs/operacion/comandos.md` |
| Flujo Git/GitHub, ramas, PRs o plantillas | `docs/operacion/comandos.md` + ADR en `docs/arquitectura/decisiones.md` |
| Convención de issues, etiquetas, dependencias o tareas de agentes en Discussions | `docs/operacion/issues-y-tareas-agentes.md` + ADR si cambia la decisión |
| Skill, regla o convención de agentes | `docs/gestion-del-contexto.md` (y `AGENTS.md` si cambia el router) |
| Fase, hito o criterio de aceptación | `docs/plan/plan-maestro.md` + línea "Estado actual" de `AGENTS.md` |

## Procedimiento

1. Identifica con la tabla qué docs tocan. Si ninguno cambia, no edites nada y dilo.
2. Edita **solo** lo necesario: actualiza fechas, quita lo obsoleto y no dejes texto duplicado.
3. Si la decisión es importante o difícil de revertir, añade un ADR al final de `docs/arquitectura/decisiones.md` con el formato del archivo.
4. Si el usuario corrigió al agente en algo repetible (convención, comando, trampa), sugiérele guardarlo con `/learn` de Antigravity o añadirlo a la regla/skill correspondiente.
5. Cierra indicando exactamente qué archivos cambiaste y qué quedó pendiente.
