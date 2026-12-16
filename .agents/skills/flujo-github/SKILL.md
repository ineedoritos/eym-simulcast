---
name: flujo-github
description: "Ejecuta el flujo Git y GitHub de EYM SIMULCAST: ramas, commits con Conventional Commits, Pull Requests, revisión, fusión, issues y sincronización con el repositorio ineedoritos/eym-simulcast. Úsala siempre que vayas a crear o editar archivos versionados, hacer commit, push, abrir o fusionar un PR, crear issues o resolver conflictos. No usar para ingerir corpus (usar ingerir-corpus) ni para planear la web (usar planear-web)."
---

# Flujo Git y GitHub

- **Repositorio:** <https://github.com/ineedoritos/eym-simulcast> (`origin`, HTTPS).
- **Rama base:** `main` (protegida por convención: no se empuja directo).
- **Cuenta autenticada:** `ineedoritos` vía `gh` (keyring). Verifica con `gh auth status`; si falla, pide al usuario que ejecute `gh auth login` y **nunca** le pidas ni pegues tokens en el chat.
- **Fuente de comandos:** `docs/operacion/comandos.md` (sección GitHub). Decisiones de flujo: ADR-005 en `docs/arquitectura/decisiones.md`.

## Reglas no negociables

1. **Nada directo a `main`.** Todo cambio normal va en una rama corta + Pull Request. Única excepción: el commit inicial de un repositorio vacío.
2. **Nunca versionar material sensible:** secretos, `.env`, tokens, `data/`, `*.sqlite`, `.venv/`, ni el corpus original `EYM-20261216T210421Z-1-001/` (PDFs y fotos con derechos de autor). Ya están en `.gitignore`; verifica igualmente antes de cada commit.
3. **Si un secreto o archivo prohibido se cuela en un commit:** no lo "arregles" con otro commit. Detente, avisa al usuario y retíralo del historial; si ya se empujó, rota la credencial.
4. **Una rama = un cambio lógico.** No mezcles refactor o feature con documentación no relacionada.
5. **No reescribas historia publicada.** Prohibido `git push --force` en `main` y en ramas compartidas. En tu propia rama de PR puedes usar `--force-with-lease` solo si nadie más la usa.
6. **Antes de abrir el PR:** actualiza `docs/` según la skill `actualizar-contexto` y ejecuta pruebas si hay código (ver `docs/operacion/comandos.md`).
7. **Fusión:** un PR se fusiona con **squash** cuando las comprobaciones pasan y el usuario lo aprobó o lo pidió como parte de la tarea. Si no lo pidió, o si dijo que él revisará/aceptará el PR, **no lo fusiones**: déjalo abierto y entrega el enlace.

## Ramas

Crea siempre desde `main` actualizado. Nombres en `kebab-case` ASCII y cortos:

| Prefijo | Cuándo | Ejemplo |
|---|---|---|
| `docs/` | Documentación, contexto, skills, reglas | `docs/flujo-github` |
| `feat/` | Funcionalidad nueva | `feat/pipeline-nivel-0` |
| `fix/` | Corrección de bug | `fix/busqueda-tildes` |
| `refactor/` | Reestructurar sin cambiar comportamiento | `refactor/extraer-io` |
| `test/` | Pruebas | `test/inventario-dedupe` |
| `chore/` | Mantenimiento, dependencias, configuración | `chore/actualizar-pyproject` |

## Commits (Conventional Commits)

Formato: `<tipo>(<alcance>): <resumen>` en imperativo, minúscula, sin punto final, ≤ 72 caracteres en la primera línea.

- **Tipos:** `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `build`, `ci`.
- **Alcances frecuentes:** `corpus`, `pipeline`, `web`, `agentes`, `docs`, `repo`.
- **Cuerpo** (si hace falta): explica el *por qué*, líneas ≤ 72 caracteres.
- **Pie:** `Closes #12` para cerrar el issue al fusionar.

Ejemplos:
```text
docs(corpus): detalla la cascada de extracción por niveles
feat(pipeline): añade inventario con dedupe por hash y texto
fix(web): mantiene oculta la solución hasta pulsar el botón
docs(agentes): añade skill de flujo Git y GitHub
```

## Flujo completo de un PR (PowerShell)

```powershell
# 0) Autenticación y estado limpio
gh auth status
git status --short

# 1) Partir de main actualizado
git switch main
git pull --ff-only origin main

# 2) Crear rama
git switch -c docs/flujo-github

# 3) Trabajar y revisar (los docs se actualizan con actualizar-contexto)
git status --short
git diff

# 4) Preparar solo lo necesario y revisar lo que se confirma
git add .agents/skills/flujo-github/SKILL.md docs/operacion/comandos.md .github/pull_request_template.md
git diff --staged --stat
git diff --staged

# 5) Confirmar
git commit -m "docs(agentes): añade skill de flujo Git y GitHub"

# 6) Empujar la rama
git push -u origin docs/flujo-github

# 7) Abrir el PR (título en Conventional Commits)
$body = @'
## Qué cambia
...
## Por qué
...
## Cómo se probó
...
## Checklist
- [ ] `docs/` actualizado según `actualizar-contexto` (o no aplica)
- [ ] Sin secretos, `data/`, corpus original ni binarios pesados
'@
gh pr create --base main --head docs/flujo-github `
  --title "docs(agentes): añade skill de flujo Git y GitHub" --body $body

# 8) Revisar estado / checks / diff
gh pr checks --watch
gh pr view --web

# 9) Fusionar cuando corresponda (squash + borrar rama remota)
gh pr merge --squash --delete-branch

# 10) Sincronizar y limpiar
git switch main
git pull --ff-only origin main
git branch -d docs/flujo-github
```

## Buen PR

- **Tamaño:** pequeño y revisable; un solo tema. Si supera ~400 líneas de lógica, divide.
- **Título:** Conventional Commits (será el mensaje del squash).
- **Plantilla:** `.github/pull_request_template.md` (Qué cambia / Por qué / Cómo se probó / Checklist).
- **Evidencia:** comandos o pruebas ejecutadas; si solo es documentación, indícalo.
- **Contexto:** enlaza issue con `Closes #N` si existe; enlaza docs afectados.
- **Sin ruido:** no reformatees archivos ajenos al cambio.

## Revisión y comentarios

```powershell
gh pr view 12                 # detalle, estado y checks
gh pr diff 12                 # diff del PR
gh pr checks 12               # estado de CI
gh pr comment 12 --body "sugerencia: ..."
```

- Etiqueta mentalmente los comentarios: `bloqueante:`, `sugerencia:` o `pregunta:`.
- Resuelve cada comentario con un commit nuevo en la misma rama y `git push` normal (sin force).
- Si no hay CI configurado, verifica a mano y dilo en el PR.
- Para PRs de otro autor: no fusiones hasta que el autor responda y el usuario lo indique.

## Conflictos con `main`

```powershell
git fetch origin
git switch docs/flujo-github
git rebase origin/main
# resolver archivos en conflicto, luego:
git add <archivos-resueltos>
git rebase --continue
git push --force-with-lease origin docs/flujo-github
```

Alternativa sin reescribir la rama: `git merge origin/main` y resolver el merge. Si el conflicto es complejo, detente y explica al usuario las opciones.

## Issues

Para crear, desglosar o relacionar issues según el proyecto (tipos, etiquetas, criterios de aceptación, dependencias bloqueantes y vínculo con Discussions), usa las skills **`gestionar-issues`** y **`tareas-agentes`** y sigue `docs/operacion/issues-y-tareas-agentes.md`. Comandos básicos:

```powershell
gh issue list --state open --json number,title,state,blockedBy,blocking,url
gh issue view 12 --json number,title,state,blockedBy,blocking,url
gh issue edit 20 --add-blocked-by 12
gh issue close 12 --comment "Resuelto en #13"
```

En el cuerpo del PR escribe `Closes #12` solo en el PR que completa los criterios de la issue; para PRs parciales usa `Refs #12`.

## Casos de error frecuentes

| Situación | Qué hacer |
|---|---|
| Archivo sensible en el área de staging | `git restore --staged <archivo>` y añadirlo a `.gitignore`. Si ya se commiteó, avisar y limpiar historial. |
| Commit hecho en `main` por error, aún sin push | Crear rama: `git switch -c docs/tema`, luego `git switch main` y `git reset --hard origin/main`. |
| Commit directo en `main` ya empujado | No hacer force-push. Revertir en una rama: `git revert <sha>` y abrir PR. |
| `push` rechazado por autenticación | `gh auth status`; pedir al usuario `gh auth login`. Nunca manejar tokens a mano. |
| `push` rechazado por rama desactualizada | `git pull --rebase origin main` (o `origin <rama>`) y volver a empujar. |
| PR obsoleto o duplicado | `gh pr close <n> --comment "Motivo"` y borrar la rama si ya no sirve (`git push origin --delete <rama>`). |
| Cambio urgente pedido en `main` | Preguntar antes de excepcionar; aun así, preferir rama `fix/` + PR rápido. |

## Releases (cuando exista un MVP versionado)

1. Etiqueta desde `main` actualizado: `git tag -a v0.1.0 -m "MVP corpus"` y `git push origin v0.1.0`.
2. Crea el release con notas generadas: `gh release create v0.1.0 --generate-notes`.
3. No etiquetes commits que no estén en `main` ni publiques material del corpus en releases.

## Cierre

Al terminar, informa al usuario:

- Rama y PR (URL) o commit si es un caso excepcional.
- Qué se probó y qué quedó pendiente.
- Si el PR quedó abierto o fusionado (y en qué commit).
