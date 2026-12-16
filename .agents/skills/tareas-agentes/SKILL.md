---
name: tareas-agentes
description: "Coordina tareas de agentes en GitHub Discussions de EYM SIMULCAST: crea una Discussion por issue de agente con título [Tarea #N], publica y reclama tareas, actualiza estado y avisa cuando una issue se desbloquea o se completa. Úsala cuando el usuario pida compartir tareas en Discussions, publicar el plan de una issue, reclamar o actualizar una tarea de agente, o sincronizar issue ↔ Discussion ↔ PR. No usar para crear issues (usar gestionar-issues) ni para commits o PRs (usar flujo-github)."
---

# Tareas de agentes en GitHub Discussions

- **Repositorio:** `ineedoritos/eym-simulcast` (público). CLI: `gh` autenticado (`gh auth status`); comandos `gh discussion` están en vista previa pero disponibles.
- **Categoría actual:** `General` (slug `general`). Si el usuario crea una categoría dedicada (p. ej. «Tareas de agentes»), actualizar `docs/operacion/issues-y-tareas-agentes.md` y esta skill.
- **Fuente de verdad:** `docs/operacion/issues-y-tareas-agentes.md` (secciones 6 y 7). **Skills relacionadas:** `gestionar-issues` (issues y dependencias) y `flujo-github` (ramas, commits, PRs).

## Reglas

1. **Una Discussion por issue `agente`**, con título `[Tarea #N] <título breve>` y etiqueta `agente`. Antes de crearla, busca si ya existe para no duplicar.
2. **Vínculo bidireccional:** el cuerpo de la Discussion referencia `#N`; la issue recibe un comentario con la URL de la Discussion.
3. **Solo se trabaja si no está bloqueada:** si la issue tiene `blockedBy` con alguna issue abierta, la Discussion debe indicar `Bloqueada por #X` y no se reclaman tareas.
4. **Una tarea, un agente:** se reclama comentando `TOMO T1`; no se toman tareas ya reclamadas o completadas. Las tareas son pequeñas y con entregable/criterio claros.
5. **Estado siempre visible:** `Disponible`, `Bloqueada por #X`, `En curso`, `En revisión (PR #M)` o `Completada`, en el cuerpo/estado de la Discussion.
6. **PRs:** los PR parciales usan `Refs #N`; solo el PR que completa los criterios de la issue usa `Closes #N`. Ramas y PRs siguen `flujo-github`.
7. **Contenido público:** nunca pegues secretos, `data/`, PDFs del corpus ni material con derechos de autor en Discussions o issues.
8. **No borres Discussions:** al completar, actualiza estado y deja el histórico (opcionalmente se cierra desde la UI de GitHub).

## Flujo

### 1. Verificar issue y estado

```powershell
gh issue view 12 --json number,title,state,issueType,labels,blockedBy,blocking,url
gh issue list --state open --label agente --json number,title,blockedBy,blocking,url
```

Comprueba que la issue existe, tiene `agente` y revisa si todas sus bloqueantes están cerradas. Si hay bloqueantes abiertas, la Discussion se crea igualmente con estado `Bloqueada por #X` (o se pospone si el usuario lo pide), pero no se activan tareas.

### 2. Buscar una Discussion existente

```powershell
gh discussion list --category "General" --json number,title,url,labels,closed
gh discussion view <n> --comments
```

Si ya existe `[Tarea #12] ...`, actualízala en lugar de crear otra.

### 3. Crear la Discussion y enlazarla

Cuerpo recomendado (ver plantilla completa en `docs/operacion/issues-y-tareas-agentes.md` §7):

```powershell
$body = @'
## Issue
- #12 — <título de la issue>
- **Estado:** Disponible
- **PR:** pendiente

## Objetivo para agentes
...

## Tareas
- [ ] **T1** — <tarea pequeña y verificable>. Entregable: ... Criterio: ...
- [ ] **T2** — ...

## Protocolo
- Reclamar: comentar `TOMO T1` antes de empezar. Una tarea activa por agente.
- Avance: comentar `AVANCE T1: ...` y enlazar commits o PRs.
- Terminar: comentar `LISTO T1 — PR #M`, marcar la casilla y actualizar el estado.
- No empezar tareas si la issue tiene alguna relación `blockedBy` con una issue abierta.
- PR parciales: usar `Refs #12`; solo el PR final usa `Closes #12`.

## Estado
- [ ] Disponible
- [ ] En curso
- [ ] En revisión
- [ ] Completada
'@
$bodyPath = Join-Path $env:TEMP 'discussion-12.md'
[System.IO.File]::WriteAllText($bodyPath, $body, [System.Text.UTF8Encoding]::new($false))

gh discussion create --category "General" --title "[Tarea #12] <título breve>" --body-file $bodyPath --label agente
```

La etiqueta `agente` debe existir (la crea `gestionar-issues`). Después enlaza la Discussion desde la issue:

```powershell
gh issue comment 12 --body "Tareas de agentes en Discussions: <url-de-la-discussion>"
```

### 4. Reclamar, avanzar y actualizar

```powershell
gh discussion comment 12 --body "TOMO T1"
gh discussion comment 12 --body "AVANCE T1: <avance y enlaces a commits/PRs>"
gh discussion comment 12 --body "LISTO T1 — PR #45"

gh discussion view 12 --comments
gh discussion edit 12 --body-file $bodyPath   # actualizar estado y casillas [x]
```

- Antes de empezar una tarea, verifica de nuevo `gh issue view 12 --json blockedBy` y que no tenga bloqueantes abiertas.
- Al abrir un PR, comenta en la Discussion el enlace y actualiza el estado a `En revisión (PR #M)`.
- Al fusionarse el PR, actualiza la tarea a `[x]`, el estado a `Completada` y comenta el PR fusionado.

### 5. Cierre y desbloqueo de dependientes

Cuando el PR con `Closes #12` se fusione:

1. La issue #12 se cierra automáticamente.
2. Actualiza su Discussion: `Completada` + enlace al PR.
3. Consulta qué issues desbloquea: `gh issue view 12 --json blocking`.
4. Para cada dependiente cuyo `blockedBy` ya esté cerrado:
   - Si ya tiene Discussion, comenta: `Desbloqueada por #12. Tareas disponibles.` y actualiza su estado.
   - Si aún no tiene Discussion, créala con la skill `tareas-agentes` una vez que el usuario confirme las tareas.
5. Si la issue no se cerró automáticamente (PR sin `Closes #12`), corrígelo o pídelo al usuario; no cierres la issue a mano si faltan criterios.

## Comandos útiles

```powershell
gh discussion list --category "General" --json number,title,url,labels,closed
gh discussion view 12 --comments
gh discussion comment 12 --body "TOMO T1"
gh discussion edit 12 --body-file $bodyPath
gh issue view 12 --json number,title,state,blockedBy,blocking,url
```

## Errores frecuentes

| Situación | Qué hacer |
|---|---|
| `discussion` no reconoce el comando | Actualiza `gh` (`gh --version`); los comandos de Discussions están en vista previa. Alternativa: crearla/editarla desde la web de GitHub y copiar la URL a la issue. |
| La etiqueta `agente` no existe | Créala con `gh label create agente --description "..." --color "1F883D" --force`. |
| Ya existe una Discussion para la issue | Reutilízala y actualízala; no crees duplicados. |
| La issue está bloqueada | Estado `Bloqueada por #X`; no reclames tareas hasta que el bloqueante se cierre. |
| Un agente ya reclamó la tarea | No empieces otra vez; elige una tarea disponible o pregunta en la Discussion. |
| El PR parcial cerró la issue antes de tiempo | Cambia el PR a `Refs #N` y reabre la issue si hace falta; solo el PR final usa `Closes #N`. |
