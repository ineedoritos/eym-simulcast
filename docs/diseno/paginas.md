# Mapa de páginas (Escena B — web de estudio)

> **Estado:** vigente · Última actualización: 2026-12-16 · Confirmado en entrevista `planear-web`.

Para cada página: ruta, propósito, contenido, acciones y estados (carga, vacío, error).

## Páginas propuestas

| Ruta | Propósito | Contenido | Acciones | Estados |
|---|---|---|---|---|
| `/` | Inicio / catálogo | Carpetas/colecciones definidas (`mock-eym`, `libros`, etc.), unidades temáticas si aplican, fuentes y buscador | Filtrar por colección, entrar a una fuente o lección | Carga, vacío (sin corpus indexado), error |
| `/extracciones` | Mis extracciones | Estado por colección/carpeta (páginas ok/revisar/error, niveles, unidades, figuras, ejercicios) y cola en vivo | Filtrar por carpeta, revisar estado, abrir fuente o lanzar nueva ingesta | Sin extracciones aún, trabajos activos |
| `/buscar?q=` | Resultados globales | Fragmentos resaltados con documento, página y lección | Abrir resultado, filtrar por documento o tipo | Sin resultados, error de búsqueda |
| `/leccion/:id` | Visor de lección | Markdown + KaTeX, figuras laterales/en texto con lightbox, migas de pan, ejercicios asociados | Anterior/Siguiente, marcar como vista, ampliar figura, "Ver solución" en cada ejercicio | Lección vacía, fórmula inválida (aviso), error de carga |
| `/libro/:slug` | Índice de una fuente | Árbol de capítulos/unidades de un libro o material | Navegar a una unidad | Documento sin segmentar |
| `/ejercicios` | Banco de ejercicios | Lista filtrable por tema, documento y estado de solución | Practicar, ver solución paso a paso | Vacío, error |
| `/progreso` | Mi progreso (local) | Lecciones vistas y ejercicios resueltos | Reiniciar progreso local | Sin progreso aún |
| `/editar/:id` | Editor de lección/ejercicio | Campos Markdown/LaTeX con vista previa KaTeX; pasos de solución (también `/nuevo`) | Guardar, previsualizar, cancelar | Errores de validación de fórmula |
| `/ingestar` | Añadir material (PDF, imágenes o URLs) | Formulario para subir PDF/imágenes o pegar URLs; cola y estado de tareas | Subir archivo, lanzar extracción/scraping, ver estado/log | Procesando, error de extracción, éxito |

Detallado de flujos, endpoints y límites de `/ingestar`: [ingesta-web.md](ingesta-web.md).
Arquitectura UX y diseño visual detallado página por página: [ux-arquitectura.md](ux-arquitectura.md) y [especificacion-paginas.md](especificacion-paginas.md).

## Componentes clave
- **Tarjeta de ejercicio:** enunciado + botón "Ver solución"; al abrir, pasos numerados con título, fórmula y explicación, y respuesta final destacada.
- **Panel de figuras:** miniaturas de las figuras de la lección actual; clic → lightbox con pie.
- **Buscador:** caja en la cabecera con resultados desplegables.
- **Navegación de unidad:** anterior / siguiente + progreso de la lección.

## Decisiones cerradas (`planear-web`)
- Navegación doble: por temas (unidades I–VI) y por libro/fuente.
- Uso personal nativo en local (`localhost`), sin cuentas, sin login ni panel admin; progreso en `localStorage`.
- Ejercicios sin solución en la fuente se muestran como *"Sin solución en la fuente"* y pueden completarse desde `/editar/:id`.
