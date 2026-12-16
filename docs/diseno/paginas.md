# Mapa de páginas (Escena B — web de estudio)

> **Estado:** vigente · Última actualización: 2026-12-16 · Confirmado en entrevista `planear-web`.

Para cada página: ruta, propósito, contenido, acciones y estados (carga, vacío, error).

## Páginas propuestas

| Ruta | Propósito | Contenido | Acciones | Estados |
|---|---|---|---|---|
| `/` | Inicio / catálogo | Unidades I–VI con nº de lecciones y ejercicios; acceso a documentos/libros; buscador | Entrar a un tema, buscar, ir a una lección reciente | Carga (skeleton), vacío (aún sin corpus indexado), error |
| `/buscar?q=` | Resultados globales | Fragmentos resaltados con documento, página y lección | Abrir resultado, filtrar por documento o tipo | Sin resultados, error de búsqueda |
| `/leccion/:id` | Visor de lección | Markdown + KaTeX, figuras laterales/en texto con lightbox, migas de pan, ejercicios asociados | Anterior/Siguiente, marcar como vista, ampliar figura, "Ver solución" en cada ejercicio | Lección vacía, fórmula inválida (aviso), error de carga |
| `/libro/:slug` | Índice de una fuente | Árbol de capítulos/unidades de un libro o material | Navegar a una unidad | Documento sin segmentar |
| `/ejercicios` | Banco de ejercicios | Lista filtrable por tema, documento y estado de solución | Practicar, ver solución paso a paso | Vacío, error |
| `/progreso` | Mi progreso (local) | Lecciones vistas y ejercicios resueltos | Reiniciar progreso local | Sin progreso aún |
| `/admin` | Panel de contenido (protegido) | Listado de lecciones, ejercicios e ingestas recientes | Crear, editar, publicar/ocultar, ir a ingestar | No autorizado, vacío |
| `/admin/editor/:id` | Editor de lección/ejercicio | Campos Markdown/LaTeX con vista previa KaTeX; pasos de solución | Guardar, previsualizar, cancelar | Errores de validación de fórmula |
| `/admin/ingestar` | Ingesta y scraping (protegido) | Formulario para subir PDF/imágenes o pegar URLs; cola y estado de tareas | Subir archivo, lanzar extracción/scraping, ver estado/log | Procesando, error de extracción, éxito |

## Componentes clave
- **Tarjeta de ejercicio:** enunciado + botón "Ver solución"; al abrir, pasos numerados con título, fórmula y explicación, y respuesta final destacada.
- **Panel de figuras:** miniaturas de las figuras de la lección actual; clic → lightbox con pie.
- **Buscador:** caja en la cabecera con resultados desplegables.
- **Navegación de unidad:** anterior / siguiente + progreso de la lección.

## Decisiones cerradas (`planear-web`)
- Navegación doble: por temas (unidades I–VI) y por libro/fuente.
- Uso local / red local, progreso en `localStorage`, solo el dueño añade/edita/ingesta desde `/admin` (contraseña simple).
- Ejercicios sin solución en la fuente se muestran como *"Sin solución en la fuente"* y pueden completarse desde `/admin/editor/:id`.
