# Issues, dependencias y tareas de agentes

> **Estado:** vigente · Última actualización: 2026-12-16
> **Skills:** `gestionar-issues` (crear y relacionar issues) y `tareas-agentes` (coordinar tareas en Discussions).
> **Decisión:** ADR-006 · **Repositorio público:** `ineedoritos/eym-simulcast` (Issues y Discussions activos; categoría de Discussions disponible: `General`).

## 1. Idea central

- Una **issue** es una unidad de trabajo verificable (típicamente asignada a un agente) con objetivo, alcance, entregables y criterios de aceptación.
- Las issues se encadenan con las **relaciones nativas de GitHub**: una issue puede estar **bloqueada por** (`blocked by`) otra. Si un prerrequisito sigue abierto, la issue dependiente está bloqueada y no debe iniciarse.
- Al cerrar la issue bloqueante (idealmente cuando se fusiona un PR con `Closes #N`), GitHub deja de bloquear a las dependientes y éstas quedan listas para ejecutarse.
- Las **tareas concretas para agentes** de cada issue se publican, reclaman y actualizan en una **GitHub Discussion** vinculada (una Discussion por issue marcada con `agente`). Ahí se comparten los avances sin llenar la issue de ruido.

## 2. Reglas del proyecto

1. **Idioma:** issues, Discussions y comentarios en español; títulos accionables (verbo + objeto), sin emojis.
2. **Una issue = un resultado verificable.** Si algo necesita varios entregables dependientes, se divide en issues enlazadas.
3. **Confirmación antes de crear:** primero se presenta el plan (títulos, tipos, etiquetas, dependencias y tareas). Solo se crean cuando el usuario lo confirma, salvo que ya lo haya pedido explícitamente.
4. **Sin duplicados:** antes de crear, buscar issues existentes (`gh issue list --state all --search "..."`).
5. **Dependencias = relaciones nativas** (`blockedBy`/`blocking`). No usar etiquetas manuales como `bloqueada` ni confiar solo en menciones `#N` dentro del texto: se desactualizan.
6. **Un solo sentido al declarar:** "B está bloqueada por A" se crea con `gh issue edit B --add-blocked-by A` (o `gh issue create ... --blocked-by A`). GitHub muestra automáticamente que A bloquea a B; no hace falta añadir también `--add-blocking`.
7. **Sin ciclos:** validar el grafo de dependencias antes de crear (A → B → A está prohibido). Si hay un ciclo, detenerse y corregir el plan.
8. **Cierre:** una issue bloqueante solo se cierra cuando se cumplen sus criterios (normalmente al fusionar su PR con `Closes #N`). Cerrar una issue desbloquea automáticamente a sus dependientes.
9. **Contenido público:** el repositorio y las Discussions son públicos. Nunca pegar tokens, secretos, `data/`, PDFs del corpus ni material con derechos de autor. Solo referencias a rutas, issues, PRs y documentación.
10. **Discusión por issue de agente:** cada issue con etiqueta `agente` tiene una Discussion en la categoría `General` con título `[Tarea #N] <título breve>`. Si el usuario crea una categoría dedicada (p. ej. «Tareas de agentes»), actualizar este doc y la skill `tareas-agentes`.

## 3. Tipos de issue

Se usan los tipos nativos de GitHub del repositorio:

| Tipo | Cuándo usarlo |
|---|---|
| `Task` | Trabajo concreto y verificable; por defecto para issues de agentes. |
| `Bug` | Error reproducible en documentación, pipeline o web. |
| `Feature` | Nueva capacidad de producto o del corpus. |

## 4. Etiquetas del proyecto

| Etiqueta | Color | Descripción |
|---|---|---|
| `agente` | `1F883D` | Issue con tareas coordinadas por agentes en Discussions |
| `area:corpus` | `1D76DB` | Escena A: inventario, extracción, segmentación, ejercicios e indexación |
| `area:web` | `5319E7` | Escena B: API, frontend, lecciones y ejercicios |
| `area:agentes` | `008672` | Contexto, skills, reglas y flujo de trabajo |
| `area:infra` | `6E7781` | Repositorio, entorno, CI y operación |
| `prioridad:alta` | `D93F0B` | Hacer antes que el resto |
| `prioridad:media` | `FBCA04` | Orden normal |
| `prioridad:baja` | `C2E0C6` | Se puede posponer |

Preparación idempotente (la hace la skill `gestionar-issues` si faltan):

```powershell
gh label create agente --description "Issue con tareas coordinadas por agentes en Discussions" --color "1F883D" --force
gh label create "area:corpus" --description "Escena A: inventario, extraccion, segmentacion, ejercicios e indexacion" --color "1D76DB" --force
gh label create "area:web" --description "Escena B: API, frontend, lecciones y ejercicios" --color "5319E7" --force
gh label create "area:agentes" --description "Contexto, skills, reglas y flujo de trabajo" --color "008672" --force
gh label create "area:infra" --description "Repositorio, entorno, CI y operacion" --color "6E7781" --force
gh label create "prioridad:alta" --description "Hacer antes que el resto" --color "D93F0B" --force
gh label create "prioridad:media" --description "Orden normal" --color "FBCA04" --force
gh label create "prioridad:baja" --description "Se puede posponer" --color "C2E0C6" --force
```

## 5. Plantilla de issue

Usar exactamente estas secciones (adaptar extensión, no inventar datos):

```markdown
## Contexto
<!-- Situación actual y por qué existe esta issue. Enlaces a docs/issues. -->

## Objetivo
<!-- Resultado verificable en 1–3 frases. -->

## Alcance
- **Incluye:** ...
- **No incluye:** ...

## Entregables
- [ ] ...

## Criterios de aceptación
- [ ] ...
- [ ] Documentación actualizada según `actualizar-contexto` (o "No aplica").

## Contexto para el agente
- **Skills:** `contexto-proyecto`, ...
- **Docs:** `docs/...`
- **Reglas aplicables:** `optimizacion-tokens`, `seguridad`, ...

## Relaciones
- **Bloqueada por:** #N (si aplica; la relación nativa es la fuente de verdad).
- **Desbloquea a:** #M (si aplica).

## Coordinación
- **Discusión de tareas:** se añade al crear la Discussion `[Tarea #N] ...`.
```

## 6. Crear issues y enlazar dependencias

Orden recomendado: crear primero los bloqueantes (orden topológico). Si no se conoce aún el número, crear la issue y enlazar después.

```powershell
# 1) Buscar duplicados y ver el estado actual
gh issue list --state all --limit 100 --json number,title,state,issueType,labels,blockedBy,blocking,url
gh issue list --state open --label agente --json number,title,blockedBy,blocking,url

# 2) Crear issue (el cuerpo va en un archivo UTF-8 sin BOM)
$body = @'
## Contexto
...
'@
$bodyPath = Join-Path $env:TEMP 'issue-corpus-inventario.md'
[System.IO.File]::WriteAllText($bodyPath, $body, [System.Text.UTF8Encoding]::new($false))
$url = gh issue create --title "Inventariar y deduplicar el corpus EYM" `
  --body-file $bodyPath --type Task --label agente --label "area:corpus" --label "prioridad:alta"
$issue = ($url -split '/')[-1]   # número de la issue recién creada

# 3) Issue dependiente bloqueada por una o varias issues existentes
gh issue create --title "Extraer texto digital del corpus" --body-file $bodyDependiente `
  --type Task --label agente --label "area:corpus" --blocked-by $issue

# 4) Enlazar dos issues ya existentes: la 20 queda bloqueada por la 12
gh issue edit 20 --add-blocked-by 12
gh issue edit 20 --remove-blocked-by 12   # quitar relación si cambia el plan

# 5) Verificar relaciones y estado
gh issue view 20 --json number,title,state,issueType,labels,blockedBy,blocking,url
```

Notas:

- `--blocked-by` / `--add-blocked-by` aceptan números o URLs; varios valores separados por coma (`--blocked-by 12,15`).
- Para crear una Discussion de tareas de una issue con `agente`, continuar con la skill `tareas-agentes`.
- Tras fusionar el PR que cierra un bloqueante, verificar las issues desbloqueadas y avisar en sus Discussions.

## 7. Discussion de tareas de agentes

Una Discussion por issue `agente`, en la categoría `General`, con etiqueta `agente` y título `[Tarea #N] <título breve>`.

Cuerpo recomendado:

```markdown
## Issue
- #N — <título de la issue>
- **Estado:** Disponible | Bloqueada por #X | En curso | En revisión (PR #M) | Completada
- **PR:** pendiente

## Objetivo para agentes
<!-- Qué debe lograrse al resolver la issue. -->

## Tareas
- [ ] **T1** — <tarea pequeña y verificable>. Entregable: ... Criterio: ...
- [ ] **T2** — ...

## Protocolo
- Reclamar: comentar `TOMO T1` antes de empezar. Una tarea activa por agente.
- Avance: comentar `AVANCE T1: ...` y enlazar commits o PRs.
- Terminar: comentar `LISTO T1 — PR #M`, marcar la casilla y actualizar el estado.
- No empezar tareas si la issue tiene alguna relación `blockedBy` con una issue abierta.
- PR parciales: usar `Refs #N`; solo el PR que completa los criterios usa `Closes #N`.

## Estado
- [ ] Disponible
- [ ] En curso
- [ ] En revisión
- [ ] Completada
```

Comandos:

```powershell
# Listar Discussions de tareas existentes
gh discussion list --category "General" --json number,title,url,labels,closed

# Crear la Discussion de una issue (cuerpo en archivo UTF-8 sin BOM)
gh discussion create --category "General" --title "[Tarea #12] Inventariar y deduplicar el corpus" `
  --body-file $discussionPath --label agente

# Enlazar la issue con su Discussion
gh issue comment 12 --body "Tareas de agentes en Discussions: <url-de-la-discussion>"

# Reclamar / actualizar / revisar
gh discussion comment 12 --body "TOMO T1"
gh discussion view 12 --comments
gh discussion edit 12 --body-file $discussionPath
```

Al fusionar el PR que cierra la issue:

1. La issue se cierra con `Closes #N` (no cerrarla antes si faltan criterios).
2. Actualizar la Discussion: estado `Completada` y comentario con el PR fusionado. No borrar la Discussion (sirve de histórico); se puede cerrar desde la UI de GitHub cuando ya no aporte.
3. Consultar `gh issue view N --json blocking` y avisar en las Discussions de las issues bloqueadas que ahora quedan desbloqueadas.
4. Si la issue era el prerrequisito de otras, éstas ya aparecen sin bloqueo abierto: publicar sus tareas o activarlas según corresponda.
