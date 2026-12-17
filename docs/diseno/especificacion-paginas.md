# Especificación Funcional y Visual por Página (Escena B)

> **Estado:** vigente · Última actualización: 2026-12-16 · Complementa a [ux-arquitectura.md](ux-arquitectura.md) y [paginas.md](paginas.md).
> Guía paso a paso para implementar cada pantalla con estética editorial científica, accesibilidad WCAG AA y cero ambigüedad.

---

## 0. Shell global (presente en todas las páginas)

### Anatomía de la cabecera (`sticky`, altura ~60px)
```text
+-----------------------------------------------------------------------------------+
| EYM SIMULCAST  Biblioteca local   [ Buscar tema, fórmula... ]   Catálogo · ... ◐  |
+-----------------------------------------------------------------------------------+
```
- **Izquierda:** Marca tipográfica (`Newsreader` 700, `1.2rem`) + subtítulo discreto (`Biblioteca y estudio local`). Clic vuelve a `/`.
- **Centro:** Buscador global `<form action="/buscar" method="get">` con `role="search"`, `<label class="sr-only">` y placeholder `"Buscar tema, fórmula, problema…"`. Atajo de teclado: pulsar `/` enfoca el buscador si no se está escribiendo en un input.
- **Derecha (navegación):** `Catálogo` (`/`), `Mis extracciones` (`/extracciones`), `Ejercicios` (`/ejercicios`), `Mi progreso` (`/progreso`), `Nueva lección` (`/nuevo`), `Ingestar` (`/ingestar`), y botón toggle de tema (`Modo oscuro` / `Modo claro`) que persiste en `localStorage["eym_theme"]`.
- **Móvil (`< 768px`):** La barra de búsqueda pasa a una segunda fila de ancho completo; los enlaces de navegación fluyen con `flex-wrap` y espacio táctil mínimo de `40px` de alto.
- **Lightbox global (`#eym-lightbox`):** Modal oscuro (`rgba(11,17,32,0.88)`) centrado con imagen ampliada sobre fondo blanco (`#FFFFFF` para diagramas transparentes/oscuros), pie de figura debajo y botón `Cerrar (Esc)`. Se cierra con clic fuera o tecla `Esc`.

---

## 1. `/` — Biblioteca de Estudio (Catálogo)

- **Sensación visual:** Portada de catálogo académico. Sin tarjetas infladas con sombras; separación limpia mediante reglas finas de `1px` y tipografía con jerarquía clara.
- **Wireframe:**
```text
+-------------------------------------------------------------------------+
| Biblioteca de estudio                          [Ingestar] [Extracciones]|
| 3 carpetas · 24 fuentes · 362 lecciones · 227 ejercicios                |
+-------------------------------------------------------------------------+
| Carpetas / Colecciones definidas                                        |
| [Todas (*)]  [Mock EYM (24)]  [Libros (2)]  [Recursos Web (5)]          |
+-------------------------------------------------------------------------+
| Unidades temáticas (solo si aplica a la colección activa)               |
|  I  | Campo eléctrico y Gauss     |  II  | Potencial eléctrico          |
| III | Capacitancia y dieléctricos |  IV  | Corriente y circuitos CD     |
|  V  | Campo magnético             |  VI  | Inducción y circuitos CA     |
+-------------------------------------------------------------------------+
| Fuentes y materiales                                                    |
| Libros de texto (2)         Discusiones (6)        Guías de lab (9)     |
| [Título · slug · 32 u/18 ej] [Título · slug...]    [Título · slug...]   |
+-------------------------------------------------------------------------+
```
- **Comportamiento funcional:**
  - Al hacer clic en una colección (`/?collection=<slug>`), se marca visualmente la carpeta activa (`border-color: var(--accent)`, fondo `--accent-soft`) y se filtran las fuentes mostradas debajo.
  - La retícula de **Unidades temáticas (I–VI)** usa celdas unidas por bordes `1px` (`topics-grid`), con numeral romano grande en `Newsreader` (`--accent`) a la izquierda y hasta 4 enlaces directos a lecciones reales a la derecha. Solo se renderiza cuando existen unidades etiquetadas con esos temas y no se está filtrando a una colección ajena.
  - Cada fila de fuente muestra: título legible, `collection/slug` en `JetBrains Mono` y conteo `N u / M ej`.
- **Estados:**
  - *Vacío (`units == 0`):* Bloque centrado explicando cómo indexar en CLI (`python pipeline/40_indexar.py`) o subir el primer material en `/ingestar`.
  - *Colección sin documentos:* Mensaje claro con enlace a `/ingestar` preseleccionando esa colección.

---

## 2. `/extracciones` — Centro de Extracciones y Carpetas

- **Sensación visual:** Tablero de control editorial y transparente del pipeline. El usuario ve **en todo momento** la salud exacta de cada carpeta/colección y sus documentos.
- **Wireframe:**
```text
+-------------------------------------------------------------------------+
| Mis extracciones                                   [Ingestar] [Catálogo]|
| 3 carpetas · 24 docs · 142 págs (ok=140, rev=2, err=0) · 362 u · 233 fig|
+-------------------------------------------------------------------------+
| Filtrar carpeta: [Todas] [Mock EYM (24)] [Libros (1)] [Web (3)]         |
+-------------------------------------------------------------------------+
| Mock EYM  `mock-eym`               24 docs · 142 págs · 362 u · 227 ej  |
| Documento          | Tipo      | Págs (ok/rev/err) | Niveles | Estado   |
| Discusión 1        | discusion | 10 (10/0/0)       | N0:10   | indexado |
| Rúbrica Lab 1      | rubrica   | 2 (2/0/0)         | N0:2    | indexado |
+-------------------------------------------------------------------------+
| Cola y actividad reciente (HTMX polling cada 2.5s si hay activos)       |
+-------------------------------------------------------------------------+
```
- **Datos exactos:** Lee `documents` + `state.json` de `data/extracted/<slug>/` para mostrar conteos reales de páginas `ok`, `revisar`, `error` y distribución por nivel (`N0`, `N1`, `N2`, `N3`).
- **Estados:**
  - *Sin extracciones:* Invitación directa a `/ingestar` o correr el pipeline local.
  - *Trabajos activos (`en_cola`, `extrayendo`, `segmentando`, `indexando`):* La tabla de cola se refresca automáticamente cada `2.5s` vía HTMX (`hx-get="/ingestar/jobs"`).

---

## 3. `/libro/:slug` — Índice de Fuente / Libro

- **Sensación visual:** Índice de capítulos de un libro impreso. Lista ordenada limpia, escaneable, con acción rápida de lectura o edición.
- **Contenido y acciones:**
  - Migas de pan (`Catálogo / <Título de fuente>`).
  - Cabecera de fuente con `slug`, `collection`, `kind`, total de páginas, estado y enlace a `source_url` si proviene de scraping web, más botón `"Ver ejercicios de esta fuente"` (`/ejercicios?doc=<slug>`).
  - Lista numerada (`<ol>`) de unidades/capítulos/problemas: orden + título (enlace a `/leccion/:id`), rango de páginas, cantidad de ejercicios y botones compactos `Abrir` y `Editar`.
- **Estados:**
  - *Fuente inexistente (`404`):* Pantalla `error.html` con mensaje claro y botón al catálogo.
  - *Documento sin segmentar:* Aviso explicando que fue registrado pero aún no tiene unidades segmentadas.

---

## 4. `/leccion/:id` — Visor de Lección y Ejercicios

- **Sensación visual:** La pantalla reina de la app. Experiencia de lectura sin fricción, inspirada en un cuaderno científico moderno.
- **Wireframe (Escritorio >= 920px):**
```text
Catálogo / Discusión 1 / Unidad I / Problema 7
+-------------------------------------------------------------------------+
| Problema 7 — Esferas de plata          [Marcar como vista] [Editar]     |
| Fuente: discusion-01 (págs. 2-2) · [ley-de-coulomb]                     |
+-----------------------------------------------+-------------------------+
| (max-width: 72ch, font-size: 1.02rem)         | Figuras (2) [sticky]    |
|                                               | +---------------------+ |
| Dos pequeñas esferas de plata, cada una de    | | [Imagen diagrama]   | |
| $100\,\mathrm{g}$, están separadas...        | | Fig 1. Diagrama...  | |
|                                               | +---------------------+ |
| --- Ejercicios asociados (1) ---------------- | (clic -> Lightbox)      |
| | Ejercicio 7: Esferas de plata  [Respuesta]  |                         |
| | Enunciado con KaTeX...                      |                         |
| | [Ver solución]  [Marcar resuelto]           |                         |
| |   > Paso 1: ...                             |                         |
| |   > Respuesta final destacada               |                         |
| +---------------------------------------------+                         |
| [<- Anterior: Problema 6]                 [Siguiente: Problema 8 ->]    |
+-----------------------------------------------+-------------------------+
```
- **Reglas estrictas:**
  - **Solución oculta por defecto:** el bloque `.solution-box` tiene el atributo `hidden` hasta que el usuario pulsa `"Ver solución"`. Al abrirlo, se ejecuta `window.EYM.renderMath(box)` para renderizar las fórmulas KaTeX de los pasos.
  - **Sin solución inventada:** si `solucion.estado == "sin_solucion"`, se muestra la etiqueta *"Sin solución en la fuente"* y un enlace directo `"Completar solución"` hacia `/editar/:id`.
  - **Figuras:** en escritorio aparecen en panel lateral `sticky` (si la unidad tiene figuras) y en móvil pasan debajo del contenido; cualquier clic en `<img>` abre el lightbox.
  - **Progreso:** el botón `"Marcar como vista"` alterna el estado en `localStorage["eym_progress_v1"]` con feedback visual inmediato (`✓ Lección vista`).

---

## 5. `/ejercicios` — Banco de Práctica

- **Sensación visual:** Lista de estudio enfocada y filtrable, reutilizando exactamente el mismo componente `partials/ejercicio_card.html` que la vista de lección.
- **Filtros superiores:**
  - `Fuente` (selector de documentos), `Tema` (input de slug kebab-case), `Estado de solución` (`Completa`, `Parcial`, `Sin solución en la fuente`) y botón `Limpiar`.
- **Estados:**
  - *Sin coincidencias:* Estado vacío con sugerencia de ampliar filtros y enlace para limpiar.

---

## 6. `/buscar?q=` — Buscador Global FTS5

- **Sensación visual:** Resultados tipo índice analítico, con fragmentos resaltados (`<mark>`) y tolerancia a tildes (`electrico` ≡ `eléctrico`).
- **Contenido:**
  - Formulario con consulta `q`, filtro por `documento` y filtro por `tipo`.
  - Cada resultado muestra: título de la unidad (enlace a `/leccion/:id`), badge de `kind`, nombre de la fuente, páginas y extracto con `<mark>...</mark>`.
- **Estados:**
  - *Consulta vacía:* Instrucción breve de qué se puede buscar.
  - *Sin resultados (`total == 0`):* Mensaje claro indicando la consulta buscada y sugiriendo probar sin filtros o con otro término.

---

## 7. `/progreso` — Mi Progreso Local

- **Sensación visual:** Resumen sereno y honesto de avance personal (sin gamificación invasiva ni rachas falsas), 100 % almacenado en el navegador (`localStorage`).
- **Componentes:**
  - Dos paneles paralelos: **Lecciones vistas** y **Ejercicios resueltos**, cada uno con contador `N / Total (%)`, barra de progreso animada suave y lista clicable de elementos completados.
  - Botón destructivo secundario `"Reiniciar progreso local"` con confirmación explícita.

---

## 8. `/nuevo` y `/editar/:id` — Estudio de Autoría Markdown + KaTeX

- **Sensación visual:** Espacio de escritura en pantalla dividida (editor a la izquierda, vista previa KaTeX en vivo a la derecha).
- **Campos de lección:**
  - `Documento / slug`, `Carpeta / Colección` (con `<datalist>` de carpetas existentes o creación de una nueva), `Título`, `Tipo`, `Temas` (kebab-case separados por coma) y `Markdown + LaTeX`.
  - Validación en servidor (`POST /api/units`, `PUT /api/units/:id`) que rechaza `$` impares o `\left`/`\right` desbalanceados y muestra el error exacto en `.alert-err` sin perder lo escrito.
- **Gestor de ejercicios (en `/editar/:id`):**
  - Lista de ejercicios existentes con botones `Cargar para editar` y `Eliminar`.
  - Formulario de ejercicio con selector de estado (`sin_solucion`, `parcial`, `completa`) que oculta/muestra dinámicamente los campos de `Respuesta final` y `Pasos` (`Título | LaTeX opcional | Explicación`).

---

## 9. `/ingestar` — Ingesta de Archivos y Scraping Web

- **Sensación visual:** Dos flujos paralelos limpios (Subir archivo local vs. Capturar URL web pública) + cola en vivo debajo.
- **Flujo A (Archivo PDF / PNG / JPEG):**
  - Selector de `Archivo`, `Tipo de material`, `Carpeta / Colección` (con autocompletado de carpetas existentes o una nueva), `Título opcional` y `Unidad temática opcional`.
  - Dedupe por SHA-256: si el archivo ya existe, avisa de inmediato sin duplicar ni reprocesar.
  - Libros largos (`> 100` págs.): registra el archivo en `data/raw/libros/` y avisa cómo lanzarlo por capítulos/CLI sin colgar la web.
- **Flujo B (URL web pública):**
  - Campos `URL`, `Tipo`, `Carpeta / Colección` (por defecto `recursos-web`) y `Título opcional`.
  - Aviso claro de límites: solo páginas HTML públicas accesibles directamente (no evade CAPTCHAs ni muros de pago).
- **Cola en vivo:** Actualización automática vía HTMX cada `2.5s` mientras existan trabajos activos, con enlace directo a `/libro/<slug>` al terminar.

---

## 10. Checklist de revisión visual (antes de dar por terminada una pantalla)
- [ ] ¿Se lee cómodo en móvil (`375px`) sin scroll horizontal en la página?
- [ ] ¿Funciona en modo claro y modo oscuro con contraste legible?
- [ ] ¿Todas las fórmulas `$...$` y `$$...$$` renderizan con KaTeX (sin LaTeX crudo ni `$` rotos)?
- [ ] ¿Las soluciones de ejercicios están **ocultas** por defecto tras `"Ver solución"`?
- [ ] ¿Todos los `<input>`, `<select>` y `<textarea>` tienen `<label>` asociado y foco visible?
- [ ] ¿Los estados vacío, carga y error guían al usuario sobre qué hacer?
