# Arquitectura de UX y Diseño Editorial (v2)

> **Estado:** vigente · Última actualización: 2026-12-16 · Basado en `frontend-design` y `web-design-guidelines`.
> Ver especificación funcional y visual detallada página por página en [especificacion-paginas.md](especificacion-paginas.md).

## 1. Propósito y posicionamiento
Una **biblioteca personal de estudio técnico y científico** en local (`localhost`). No es un panel administrativo genérico ni un clon de SaaS: está pensada para **leer, resolver ejercicios con fórmulas y gestionar extracciones** por carpetas/colecciones definidas (`mock-eym`, `libros`, `recursos-web` o cualquier colección propia) con la calma y legibilidad de un libro universitario bien maquetado.

## 2. Principios estéticos y de interacción

1. **Jerarquía por tipografía y reglas finas, no por cajas repetitivas**
   - Evitar el patrón "SaaS-card kit" (rectángulos idénticos con sombras suaves, bordes gruesos o gradientes decorativos).
   - Usar **líneas divisorias de 1 px (`hairline rules`)**, espaciado generoso y contraste tipográfico para separar secciones y datos.
2. **Lectura cómoda ante todo**
   - Ancho máximo de lectura en lecciones: **`68–72 ch`**, interlineado amplio (`1.75`) y fórmulas KaTeX centradas (`$$...$$`) con scroll horizontal discreto si una ecuación es muy larga.
3. **Voz del sistema clara, activa y sin ruido**
   - Textos en español, voz activa (*"Guardar lección"*, *"Ver solución"*, *"Subir y procesar"*).
   - Sin etiquetas `ALL-CAPS` decorativas ni prefijos innecesarios; los indicadores numéricos solo aparecen donde hay una secuencia real (Unidades I–VI, Pasos 1–N).
   - Los estados vacíos y errores explican qué ocurrió y ofrecen el siguiente paso concreto.
4. **Movimiento con propósito**
   - Cero animaciones gratuitas al hacer scroll o hover.
   - Transiciones suaves únicamente en respuesta a una acción del estudiante: revelar una solución paso a paso, abrir una figura en el lightbox o actualizar la cola de extracciones.
5. **Visibilidad permanente del pipeline**
   - El estudiante sabe en todo momento qué carpetas tiene, cuántas páginas están `ok`, `revisar` o `error`, y qué trabajos están corriendo, desde **Mis extracciones** (`/extracciones`).

## 3. Sistema visual (Tokens)

### Paleta ("Papel técnico y tinta")
| Token | Modo claro | Modo oscuro | Uso |
|---|---|---|---|
| `--bg` | `#FAF9F6` | `#0B1120` | Lienzo principal (papel cálido / noche profunda) |
| `--surface` | `#FFFFFF` | `#111827` | Superficies de lectura, formularios y tablas |
| `--surface-subtle` | `#F3F4F6` | `#1E293B` | Pasos de solución, cabeceras de tabla |
| `--ink` | `#111827` | `#F1F5F9` | Texto principal y encabezados |
| `--ink-soft` | `#6B7280` | `#94A3B8` | Metadatos, migas de pan y pies de figura |
| `--rule` | `#E5E7EB` | `#1E293B` | Líneas divisorias finas |
| `--accent` | `#1D4ED8` | `#60A5FA` | Acciones primarias, enlaces activos, numerales |
| `--success` / `--warn` / `--danger` | `#047857` / `#B45309` / `#B91C1C` | `#34D399` / `#FBBF24` / `#F87171` | Estados de extracción (`ok`, `revisar`, `error`) |

### Tipografía
| Rol | Familia | Uso |
|---|---|---|
| Display / Títulos | `Newsreader` (serif académica) | Títulos de página, nombres de lección y numerales I–VI |
| Interfaz y cuerpo | `Plus Jakarta Sans` | Navegación, botones, enunciados y explicaciones |
| Datos técnicos | `JetBrains Mono` | Slugs, rutas de carpeta, conteos de páginas y Markdown |
| Matemática | `KaTeX` | Fórmulas `$...$` en línea y `$$...$$` en bloque |

## 4. Arquitectura de información y flujos clave

```text
[Barra superior fija]
  Marca | Buscador global | Catálogo | Mis extracciones | Ejercicios | Mi progreso | Nueva lección | Ingestar | Tema
```

1. **Descubrir y filtrar (`/`)**
   - **Hero editorial:** resumen vivo del inventario (colecciones, fuentes, lecciones, ejercicios) y accesos rápidos a `/ingestar` y `/extracciones`.
   - **Carpetas / Colecciones definidas:** selector horizontal limpio que separa el mock (`mock-eym`) de tus libros (`libros`), recursos web (`recursos-web`) o carpetas personalizadas.
   - **Fuentes agrupadas:** libros, problemarios/discusiones, guías, rúbricas, presentaciones y recursos web.
2. **Monitorear el corpus (`/extracciones`)**
   - Filtro por carpeta/colección y métricas globales de páginas (`ok` / `revisar` / `error`).
   - Tabla por colección con desglose de niveles (`N0`/`N1`), unidades, figuras y ejercicios.
   - Cola de trabajos recientes (`ingest_runs`) con actualización automática HTMX mientras existan tareas activas.
3. **Estudiar sin distracciones (`/leccion/:id`)**
   - Migas de pan → Título + temas + botón *"Marcar como vista"* / *"Editar"*.
   - **Retícula 2 columnas en escritorio:** contenido Markdown + KaTeX a la izquierda (`72ch`) y panel adhesivo (`sticky`) de figuras a la derecha; clic en cualquier imagen abre el lightbox (`Esc` para cerrar).
   - **Ejercicios asociados:** enunciado siempre visible, badge de estado (*Solución completa* / *Respuesta disponible* / *Sin solución en la fuente*), botón **"Ver solución"** que revela pasos numerados y respuesta final destacada.
   - Navegación `Anterior` / `Siguiente` al pie de la lección.
4. **Practicar y buscar (`/ejercicios`, `/buscar?q=`, `/progreso`)**
   - Filtros por fuente, tema y estado de solución en `/ejercicios`.
   - Búsqueda FTS5 tolerante a tildes con fragmentos resaltados (`<mark>`) en `/buscar`.
   - Progreso 100 % local en `localStorage` con barras y botón de reinicio en `/progreso`.
5. **Crear e incorporar material (`/nuevo`, `/editar/:id`, `/ingestar`)**
   - Editor en dos columnas (Markdown/LaTeX a la izquierda, vista previa KaTeX en vivo a la derecha) + gestor de ejercicios y pasos de solución.
   - Ingesta unificada para subir archivos (PDF/PNG/JPEG con dedupe SHA-256) o scrapear URLs públicas hacia una carpeta/colección definida.

## 5. Piso de calidad (Accesibilidad y Responsive)
- Mobile-first: una columna en pantallas `< 920px`, sin desbordamiento horizontal en tablas o fórmulas.
- HTML semántico (`<header>`, `<nav>`, `<main>`, `<article>`, `<aside>`, `<figure>`), `<label>` explícito en todos los inputs y `alt` descriptivo en imágenes.
- Foco de teclado visible (`2px solid var(--accent)`) en todos los controles interactivos y contraste WCAG AA en ambos temas.
