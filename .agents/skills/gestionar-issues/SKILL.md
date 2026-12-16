---
name: gestionar-issues
description: "Crea, desglosa y relaciona issues de GitHub para EYM SIMULCAST: tipos nativos (Task/Bug/Feature), etiquetas por área, criterios de aceptación, dependencias bloqueantes (blocked by/blocking) y vínculo con Discussions. Úsala cuando el usuario pida crear, planificar, dividir, bloquear o desbloquear issues, o convertir trabajo en issues para agentes. No usar para commits o Pull Requests (usar flujo-github) ni para coordinar tareas en Discussions (usar tareas-agentes)."
---

# Gestionar issues del proyecto

- **Repositorio:** `ineedoritos/eym-simulcast` (público). CLI: `gh` autenticado como `ineedoritos` (`gh auth status`).
- **Fuente de verdad:** `docs/operacion/issues-y-tareas-agentes.md` (leerla antes de crear o modificar issues). Contiene tipos, etiquetas, plantilla de issue, comandos y protocolo de Discussions.
- **Skills relacionadas:** `tareas-agentes` para publicar/coordinar tareas en Discussions; `flujo-github` para ramas, commits y PRs.

## Reglas

1. **Idioma:** issues y comentarios en español, título accionable, un resultado verificable por issue.
2. **Plan primero, creación después:** nunca crees issues en lote sin presentar antes el plan y recibir confirmación explícita del usuario. Si ya lo pidió de forma concreta y completa, ejecuta.
3. **Sin duplicados:** busca issues existentes antes de crear (`gh issue list --state all --limit 100 --json ...`).
4. **Dependencias con relaciones nativas:** "B está bloqueada por A" se declara una sola vez (`--blocked-by` / `--add-blocked-by`). No uses etiquetas manuales tipo `bloqueada` ni ciclos.
5. **Todo es público:** no escribas secretos, tokens, `data/`, contenido de PDFs del corpus ni material con derechos de autor. Solo referencias a docs, issues, PRs y rutas.
6. **Una cosa a la vez:** las issues no se fusionan ni cierran solas; el cierre lo produce el PR con `Closes #N` cuando corresponda. No cierres una issue bloqueante si sus criterios no se cumplen.

## Flujo

### 1. Contexto y estado actual

1. Sigue `contexto-proyecto` y lee `docs/operacion/issues-y-tareas-agentes.md`.
2. Revisa las issues existentes y las relaciones actuales:

```powershell
gh issue list --state all --limit 100 --json number,title,state,issueType,labels,blockedBy,blocking,url
gh issue list --state open --label agente --json number,title,blockedBy,blocking,url
```

### 2. Diseñar el plan (grafo de dependencias)

Descompón el trabajo en issues y valida que el grafo sea acíclico. Prepara una tabla y muéstrala al usuario:

```markdown
| Clave | Título | Tipo | Etiquetas | Bloqueada por | Desbloquea a | Tareas de agente |
|---|---|---|---|---|---|---|
| A | Inventariar y deduplicar el corpus EYM | Task | agente, area:corpus, prioridad:alta | — | B, C | T1 ... |
| B | Extraer texto digital del corpus | Task | agente, area:corpus | A | — | T1 ... |
```

- Si una issue depende de otra que aún no existe, se crea primero la bloqueante (orden topológico).
- Metas pequeñas y verificables; incluye en cada una los criterios de aceptación y las skills/docs que necesitará el agente.
- Si falta información del alcance, pregunta antes de crear. **Espera el "sí" del usuario.**

### 3. Asegurar etiquetas

Si faltan etiquetas del proyecto, créalas/actualízalas (idempotente):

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

Crea solo las que necesites si quieres ser mínimo, pero no inventes otras fuera de la tabla sin actualizar el doc.

### 4. Crear las issues (orden topológico)

Usa la plantilla de la sección 5 de `docs/operacion/issues-y-tareas-agentes.md`. Escribe el cuerpo en un archivo UTF-8 sin BOM y captura el número de la URL devuelta:

```powershell
$body = @'
## Contexto
...

## Objetivo
...

## Alcance
- **Incluye:** ...
- **No incluye:** ...

## Entregables
- [ ] ...

## Criterios de aceptación
- [ ] ...

## Contexto para el agente
- **Skills:** `contexto-proyecto`, ...
- **Docs:** `docs/...`
- **Reglas aplicables:** ...

## Relaciones
- **Bloqueada por:** #12 (si aplica).
- **Desbloquea a:** #20 (si aplica).

## Coordinación
- **Discusión de tareas:** se añade al crear la Discussion `[Tarea #N] ...`.
'@
$bodyPath = Join-Path $env:TEMP 'issue-clave.md'
[System.IO.File]::WriteAllText($bodyPath, $body, [System.Text.UTF8Encoding]::new($false))

$url = gh issue create --title "Título accionable en español" --body-file $bodyPath `
  --type Task --label agente --label "area:corpus" --label "prioridad:alta" `
  --blocked-by 12,15
$num = ($url -split '/')[-1]
```

- Tipos válidos del repo: `Task`, `Bug`, `Feature`.
- `--blocked-by` solo acepta issues que ya existen; si no, crea la issue y enlaza después con `gh issue edit`.
- Si la issue es un bug, usa `--type Bug`; si es capacidad nueva de producto, `--type Feature`. El trabajo de agente normalmente es `Task` con etiqueta `agente`.

### 5. Enlazar y verificar dependencias

```powershell
# B (20) queda bloqueada por A (12)
gh issue edit 20 --add-blocked-by 12

# Quitar una relación si cambia el plan
gh issue edit 20 --remove-blocked-by 12

# Verificar relaciones y estado
gh issue view 20 --json number,title,state,issueType,labels,blockedBy,blocking,url
```

Una issue está **lista para trabajarse** solo si todas las issues en su `blockedBy` están cerradas. GitHub actualiza el bloqueo automáticamente al cerrar el bloqueante; verifica con `gh issue view` antes de activar tareas.

### 6. Pasar a tareas de agentes (Discussions)

Para cada issue con etiqueta `agente`, lo normal es crear su Discussion `[Tarea #N] <título breve>` en la categoría `General` y enlazarla en la issue. Sigue la skill `tareas-agentes` (incluye el cuerpo, los comandos y el protocolo de reclamo/avance/cierre). Si el usuario solo pidió las issues, deja las Discussions indicadas como pendientes y dilo al cerrar.

### 7. Informe de cierre

Responde en pocas líneas con:

- Issues creadas o actualizadas (número + URL) y su tipo/etiquetas.
- Grafo de dependencias: qué issue bloquea a cuál y cuáles quedan disponibles ya.
- Discussions creadas y enlaces.
- Decisiones pendientes o supuestos.

## Desbloquear trabajo más adelante

Cuando una issue bloqueante se complete y su PR se fusione con `Closes #N`:

1. GitHub cierra la issue automáticamente.
2. Revisa qué issues quedaron desbloqueadas: `gh issue view N --json blocking` y `gh issue view <dependiente> --json blockedBy`.
3. Si la issue desbloqueada tiene Discussion, avisa allí (`tareas-agentes`) y publica/activa sus tareas.
4. No cierres una issue bloqueante a mano solo para desbloquear; debe cumplir sus criterios.

## Errores frecuentes

| Situación | Qué hacer |
|---|---|
| `label not found` al crear | Crea la etiqueta con `gh label create ... --force` (sección 3). |
| `blocked-by` apunta a una issue inexistente | Créala primero y luego enlaza con `gh issue edit ... --add-blocked-by`. |
| El plan tiene un ciclo (A bloquea a B y B a A) | Detente, explica el ciclo y pide corregir el alcance. |
| Ya existe una issue muy parecida | No la dupliques: actualiza/enlaza la existente o pregunta. |
| El usuario pide cambiar el orden o las dependencias | Usa `gh issue edit <bloqueada> --add-blocked-by/--remove-blocked-by`. |
| Falta autenticación de `gh` | `gh auth status`; pide al usuario `gh auth login`. Nunca pidas tokens en el chat. |
