# Arquitectura Completa: Pipeline de Extracción, Indexación Multi-Libro y Plataforma Web de Lecciones Interactivas

Este documento detalla la ingeniería completa para tomar un conjunto de libros de texto de física (en formato PDF nativo o escaneado), procesarlos de forma local en Python **sin gastar tokens de LLM**, extraer y asociar sus imágenes por secciones, consolidar todo en una base de datos relacional con búsqueda de texto completo (SQLite + FTS5) y servir el contenido en una aplicación web moderna a modo de lecciones interactivas con renderizado matemático en $\LaTeX$.

---

## 1. Visión General de la Arquitectura

El sistema se divide en 4 capas completamente desacopladas para garantizar que puedas añadir 1, 5 o 50 libros de la misma materia sin reescribir código:

```text
[ Carpeta /raw_books (PDFs de la materia) ]
                   │
                   ▼  (Capa 1: Ingesta y Extracción Determinista en Python)
[ /data/processed/{book_slug}/ ]
   ├── content.md          (Texto + Ecuaciones LaTeX + Marcadores de Figuras)
   ├── metadata.json       (Índice, capítulos, secciones, metadatos)
   └── /images/            (Imágenes recortadas y clasificadas por capítulo/sección)
                   │
                   ▼  (Capa 2: Consolidación en Base de Datos)
[ /data/physics_kb.sqlite ]  (SQLite Relacional + Índice Invertido FTS5)
                   │
                   ▼  (Capa 3: API REST / Estática en FastAPI)
[ Endpoints JSON + Servidor de Archivos Estáticos (/images) ]
                   │
                   ▼  (Capa 4: Frontend Web de Lecciones)
[ Interfaz de Estudio: Navegación Multi-Libro + Buscador + KaTeX + Visor de Diagramas ]
```

### Estructura de Directorios del Proyecto

Antes de escribir una sola línea de código, inicializa tu espacio de trabajo con esta estructura:

```text
physics_platform/
├── raw_books/                  # Coloca aquí todos los PDFs de la materia (ej. sears_zemansky.pdf, griffiths_em.pdf)
├── data/
│   ├── processed/              # Salida estructurada por cada libro
│   └── physics_kb.sqlite       # Base de datos unificada de toda la materia
├── pipeline/
│   ├── 01_extract_books.py     # Extracción de texto, LaTeX e imágenes
│   ├── 02_segment_sections.py  # División por capítulos/secciones y vinculación de imágenes
│   └── 03_build_database.py    # Carga en SQLite + Indexación FTS5
├── backend/
│   └── app.py                  # Servidor FastAPI ligero
└── frontend/
    └── index.html              # Plataforma web de lecciones (Single-Page App)
```

---

## 2. Preparación del Entorno (Dependencias)

Instala las herramientas necesarias en un entorno virtual de Python (`python 3.10+`). Usaremos **`pymupdf` (`fitz`)** para manipulación ultrarrápida de PDFs y extracción de imágenes vectoriales/rasterizadas, y **`marker-pdf`** (opcional, basado en modelos locales de visión/OCR) para libros escaneados o con fórmulas complejas.

```bash
python -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate

# Librerías principales de extracción y base de datos
pip install pymupdf pillow pydantic tqdm rich

# Opcional: Para PDFs escaneados o conversión avanzada de fórmulas a LaTeX en GPU/CPU local
pip install marker-pdf

# Backend web
pip install fastapi uvicorn aiofiles
```

---

## 3. Capa 1 (Parte A): Extracción de Texto, Ecuaciones e Imágenes en Python

### Estrategia de Extracción Dual
Los libros de física presentan dos desafíos: **ecuaciones matemáticas** y **diagramas físicos** (diagramas de cuerpo libre, circuitos, líneas de campo, gráficas).

1. **Si el PDF tiene capa de texto digital:** Extraemos bloques de texto con coordenadas $(x_0, y_0, x_1, y_1)$ y extraemos las imágenes incrustadas junto con la página exacta donde aparecen.
2. **Si el PDF es un escaneo (solo imágenes):** Ejecutamos `marker_single` localmente para generar Markdown con $\LaTeX$ y extraer automáticamente los recortes de las figuras.

Crea el archivo `pipeline/01_extract_books.py`:

```python
import os
import re
import json
import hashlib
from pathlib import Path
import fitz  # PyMuPDF
from PIL import Image
import io
from rich.console import Console
from rich.progress import track

console = Console()

RAW_DIR = Path("raw_books")
PROCESSED_DIR = Path("data/processed")


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_-]+", "_", text)


def is_scanned_pdf(doc: fitz.Document, sample_pages: int = 10) -> bool:
    """Detecta si el PDF es escaneado evaluando la densidad de texto en una muestra."""
    total_chars = 0
    pages_to_check = min(len(doc), sample_pages)
    for i in range(pages_to_check):
        total_chars += len(doc[i].get_text("text").strip())
    return (total_chars / max(pages_to_check, 1)) < 50


def extract_images_from_page(
    doc: fitz.Document,
    page: fitz.Page,
    page_num: int,
    images_dir: Path,
    min_width: int = 120,
    min_height: int = 120,
) -> list[dict]:
    """
    Extrae imágenes relevantes de una página filtrando iconos, líneas decorativas
    o logotipos pequeños, y registra su posición vertical (y0) para asociarlas
    al contexto exacto de lectura.
    """
    extracted = []
    image_list = page.get_images(full=True)

    for img_idx, img_info in enumerate(image_list):
        xref = img_info[0]
        base_image = doc.extract_image(xref)
        if not base_image:
            continue

        width = base_image["width"]
        height = base_image["height"]

        # Filtrar ruido visual (viñetas, bordes, encabezados diminutos)
        if width < min_width or height < min_height:
            continue

        image_bytes = base_image["image"]
        ext = base_image["ext"]

        # Deduplicación mediante hash MD5 (evita guardar el logo de la editorial 500 veces)
        img_hash = hashlib.md5(image_bytes).hexdigest()[:10]
        filename = f"p{page_num:04d}_img{img_idx:02d}_{img_hash}.{ext}"
        filepath = images_dir / filename

        # Obtener coordenadas en la página para ordenar flujo de lectura
        rects = page.get_image_rects(xref)
        y_pos = rects[0].y0 if rects else 0.0

        if not filepath.exists():
            # Convertir CMYK a RGB si es necesario para compatibilidad web
            pil_img = Image.open(io.BytesIO(image_bytes))
            if pil_img.mode not in ("RGB", "RGBA"):
                pil_img = pil_img.convert("RGB")
            pil_img.save(filepath)

        extracted.append(
            {
                "filename": filename,
                "page": page_num,
                "y_pos": round(y_pos, 2),
                "width": width,
                "height": height,
                "hash": img_hash,
            }
        )

    # Ordenar imágenes de arriba hacia abajo según su posición en la página
    extracted.sort(key=lambda x: x["y_pos"])
    return extracted


def process_single_book(pdf_path: Path):
    book_slug = slugify(pdf_path.stem)
    book_out_dir = PROCESSED_DIR / book_slug
    images_dir = book_out_dir / "raw_images"

    book_out_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(pdf_path)
    scanned = is_scanned_pdf(doc)

    console.print(f"\n[bold cyan]Procesando libro:[/bold cyan] {pdf_path.name}")
    console.print(
        f"  • Páginas: {len(doc)} | Tipo: {'Escaneado (OCR requerido)' if scanned else 'Digital Nativo'}"
    )

    if scanned:
        console.print(
            "[yellow]Aviso:[/yellow] PDF escaneado detectado. Ejecutando pipeline OCR local con Marker..."
        )
        # Invocación programática o por subproceso a marker_single para convertir a Markdown + LaTeX
        os.system(
            f'marker_single "{pdf_path}" --output_dir "{book_out_dir}" --output_format markdown'
        )
        return

    # Extraer tabla de contenidos (TOC) nativa del PDF si existe
    toc = doc.get_toc()  # Lista de [nivel, titulo, pagina]

    pages_data = []
    all_images = []

    for page_idx in track(
        range(len(doc)), description=f"Extrayendo {book_slug}..."
    ):
        page_num = page_idx + 1
        page = doc[page_idx]

        # Extraer bloques de texto ordenados por lectura natural
        blocks = page.get_text("blocks")
        # Ordenar bloques por coordenada vertical y luego horizontal
        blocks.sort(key=lambda b: (round(b[1] / 10), b[0]))

        page_text_blocks = []
        for b in blocks:
            # b[6] == 0 indica bloque de texto (1 indica imagen)
            if b[6] == 0:
                clean_text = b[4].strip()
                if clean_text:
                    page_text_blocks.append(
                        {"y_pos": round(b[1], 2), "text": clean_text}
                    )

        page_images = extract_images_from_page(
            doc, page, page_num, images_dir
        )
        all_images.extend(page_images)

        pages_data.append(
            {
                "page": page_num,
                "blocks": page_text_blocks,
                "images": page_images,
            }
        )

    # Guardar extracción cruda estructurada en disco
    raw_dump = {
        "book_slug": book_slug,
        "original_filename": pdf_path.name,
        "total_pages": len(doc),
        "toc": toc,
        "pages": pages_data,
    }

    with open(book_out_dir / "extracted_raw.json", "w", encoding="utf-8") as f:
        json.dump(raw_dump, f, ensure_ascii=False, indent=2)

    console.print(
        f"[green]✓ Completado:[/green] {len(all_images)} figuras únicas extraídas en {images_dir}"
    )


def main():
    pdf_files = list(RAW_DIR.glob("*.pdf"))
    if not pdf_files:
        console.print("[red]No se encontraron archivos PDF en /raw_books[/red]")
        return

    for pdf_path in pdf_files:
        process_single_book(pdf_path)


if __name__ == "__main__":
    main()
```

---

## 4. Capa 1 (Parte B): División por Secciones y Organización de Imágenes en Disco

El paso más crítico para ahorrar tokens y construir una plataforma de estudio ordenada es **segmentar el libro en unidades atómicas (Capítulos y Secciones)** y mover cada imagen a su carpeta correspondiente (`images/cap_01/sec_02/`), vinculándola en el texto Markdown mediante rutas relativas y detectando pies de figura (*captions* como `"Figura 3.4:"` o `"Fig. 12-2"`).

### ¿Cómo funciona la segmentación inteligente?
1. **Prioridad 1 (TOC del PDF):** Si el PDF tiene marcadores internos (`toc`), sabemos exactamente en qué página empieza y termina cada capítulo y subsección.
2. **Prioridad 2 (Heurística por Regex):** Si el PDF no tiene marcadores internos, un detector de patrones reconoce encabezados típicos de libros de física:
   * Capítulos: `^CAP[ÍI]TULO\s+\d+`, `^CHAPTER\s+\d+`, `^\d+\.\s+[A-ZÁÉÍÓÚÑ\s]{5,}$`
   * Secciones: `^\d+\.\d+\s+[A-ZÁÉÍÓÚÑ]` (ej. `3.2 Movimiento de proyectiles`)
3. **Inyección de Imágenes y Pies de Figura:** Al recorrer los bloques de una página ordenados por su eje vertical `y_pos`, cada imagen se inserta en el flujo exacto del Markdown justo antes o después del bloque de texto cuya coordenada `y_pos` sea más cercana, y se busca si dicho bloque comienza con `Figura X.Y` o `Fig. X.Y` para asignarlo como título alternativo (`alt text`) y leyenda de la imagen.

Crea el archivo `pipeline/02_segment_sections.py`:

```python
import re
import json
import shutil
from pathlib import Path
from rich.console import Console

console = Console()
PROCESSED_DIR = Path("data/processed")

# Patrones regex para detectar capítulos, secciones y pies de figura
CHAPTER_REGEX = re.compile(
    r"^(?:CAP[ÍI]TULO|CHAPTER|UNIDAD|PART[EI]?)\s+(\d+|[IVXLCDM]+)[\s:\.-]*(.*)$",
    re.IGNORECASE,
)
SECTION_REGEX = re.compile(r"^(\d+\.\d+(?:\.\d+)?)\s+([A-ZÁÉÍÓÚÑ].{3,80})$")
CAPTION_REGEX = re.compile(
    r"^(?:Figura|Fig\.?|Figure|Tabla|Table)\s*(\d+[\.-]\d+|\d+)[\s:\.-]*(.*)$",
    re.IGNORECASE,
)


def sanitize_folder_name(name: str, max_len: int = 45) -> str:
    clean = re.sub(r"[^\w\s-]", "", name.lower()).strip()
    clean = re.sub(r"[\s_-]+", "_", clean)
    return clean[:max_len] or "general"


def build_sections_from_toc(toc: list, total_pages: int) -> list[dict]:
    """Convierte la Tabla de Contenidos del PDF en rangos de páginas por sección."""
    if not toc:
        return []

    sections = []
    current_chapter = "00_introduccion"

    for idx, entry in enumerate(toc):
        level, title, start_page = entry[0], entry[1].strip(), entry[2]
        end_page = (
            toc[idx + 1][2] if idx + 1 < len(toc) else total_pages
        )

        if level == 1:
            current_chapter = sanitize_folder_name(title)
            sections.append(
                {
                    "chapter_slug": current_chapter,
                    "chapter_title": title,
                    "section_slug": "00_resumen_capitulo",
                    "section_title": title,
                    "start_page": start_page,
                    "end_page": end_page,
                }
            )
        elif level == 2:
            sections.append(
                {
                    "chapter_slug": current_chapter,
                    "chapter_title": current_chapter.replace("_", " ").title(),
                    "section_slug": sanitize_folder_name(title),
                    "section_title": title,
                    "start_page": start_page,
                    "end_page": end_page,
                }
            )
    return sections


def segment_book(book_dir: Path):
    raw_json_path = book_dir / "extracted_raw.json"
    if not raw_json_path.exists():
        return

    with open(raw_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    book_slug = data["book_slug"]
    pages = data["pages"]
    toc = data.get("toc", [])

    console.print(f"\n[bold magenta]Segmentando libro:[/bold magenta] {book_slug}")

    # Directorio organizado de imágenes finales por capítulo y sección
    organized_img_root = book_dir / "images"
    sections_md_root = book_dir / "sections"
    organized_img_root.mkdir(exist_ok=True)
    sections_md_root.mkdir(exist_ok=True)

    # Si no hay TOC, detectamos secciones dinámicamente leyendo los bloques de texto
    structured_lessons = []
    current_chapter = {"slug": "cap_00_preliminares", "title": "Preliminares"}
    current_section = {
        "slug": "sec_00_inicio",
        "title": "Introducción y Conceptos Iniciales",
        "start_page": 1,
        "end_page": 1,
        "content_lines": [],
        "images": [],
    }

    # Mapa rápido de página -> sección TOC si existe
    toc_sections = build_sections_from_toc(toc, data["total_pages"])

    for page_obj in pages:
        page_num = page_obj["page"]
        blocks = page_obj["blocks"]
        images = page_obj["images"]

        # Combinar texto e imágenes en un solo flujo vertical ordenado por y_pos
        stream = []
        for b in blocks:
            stream.append({"type": "text", "y_pos": b["y_pos"], "data": b["text"]})
        for img in images:
            stream.append({"type": "image", "y_pos": img["y_pos"], "data": img})

        stream.sort(key=lambda item: item["y_pos"])

        for idx, item in enumerate(stream):
            if item["type"] == "text":
                text = item["data"]
                first_line = text.split("\n")[0].strip()

                # Detectar cambio de Capítulo
                chap_match = CHAPTER_REGEX.match(first_line)
                sec_match = SECTION_REGEX.match(first_line)

                if chap_match and len(first_line) < 90:
                    # Guardar lección anterior
                    if current_section["content_lines"]:
                        structured_lessons.append(current_section)

                    chap_num = chap_match.group(1)
                    chap_name = chap_match.group(2) or f"Capítulo {chap_num}"
                    current_chapter = {
                        "slug": f"cap_{chap_num.zfill(2)}_{sanitize_folder_name(chap_name)}",
                        "title": f"Capítulo {chap_num}: {chap_name}".strip(),
                    }
                    current_section = {
                        "chapter_slug": current_chapter["slug"],
                        "chapter_title": current_chapter["title"],
                        "slug": "sec_00_introduccion",
                        "title": f"Introducción - {current_chapter['title']}",
                        "start_page": page_num,
                        "end_page": page_num,
                        "content_lines": [f"# {current_chapter['title']}\n"],
                        "images": [],
                    }
                    continue

                if sec_match:
                    if current_section["content_lines"]:
                        structured_lessons.append(current_section)

                    sec_num = sec_match.group(1)
                    sec_name = sec_match.group(2)
                    current_section = {
                        "chapter_slug": current_chapter["slug"],
                        "chapter_title": current_chapter["title"],
                        "slug": f"sec_{sec_num.replace('.', '_')}_{sanitize_folder_name(sec_name)}",
                        "title": f"{sec_num} {sec_name}",
                        "start_page": page_num,
                        "end_page": page_num,
                        "content_lines": [f"## {sec_num} {sec_name}\n"],
                        "images": [],
                    }
                    continue

                # Actualizar página final y agregar párrafo
                current_section["end_page"] = page_num
                current_section["content_lines"].append(text + "\n")

            elif item["type"] == "image":
                img_meta = item["data"]
                src_path = book_dir / "raw_images" / img_meta["filename"]
                if not src_path.exists():
                    continue

                # Buscar si el bloque de texto inmediatamente posterior o anterior es un pie de figura
                caption = f"Figura de página {page_num}"
                for offset in [1, -1]:
                    neighbor_idx = idx + offset
                    if 0 <= neighbor_idx < len(stream) and stream[neighbor_idx]["type"] == "text":
                        candidate = stream[neighbor_idx]["data"].replace("\n", " ").strip()
                        if CAPTION_REGEX.match(candidate):
                            caption = candidate
                            break

                # Crear carpeta de destino específica para este capítulo y sección
                target_img_dir = (
                    organized_img_root
                    / current_chapter["slug"]
                    / current_section["slug"]
                )
                target_img_dir.mkdir(parents=True, exist_ok=True)

                dest_img_path = target_img_dir / img_meta["filename"]
                shutil.copy2(src_path, dest_img_path)

                # Ruta relativa que usará la web y el archivo .md
                rel_web_path = f"images/{current_chapter['slug']}/{current_section['slug']}/{img_meta['filename']}"

                img_record = {
                    "path": rel_web_path,
                    "caption": caption,
                    "page": page_num,
                    "width": img_meta["width"],
                    "height": img_meta["height"],
                }
                current_section["images"].append(img_record)

                # Insertar referencia Markdown limpia en el contenido de la lección
                current_section["content_lines"].append(
                    f"\n![{caption}](/{book_slug}/{rel_web_path})\n*{caption}*\n"
                )

    # Añadir la última sección abierta
    if current_section["content_lines"]:
        structured_lessons.append(current_section)

    # Guardar archivos Markdown individuales por sección y un manifiesto maestro
    manifest = {
        "book_slug": book_slug,
        "book_title": data["original_filename"].replace(".pdf", "").replace("_", " ").title(),
        "total_lessons": len(structured_lessons),
        "lessons": [],
    }

    for order_idx, lesson in enumerate(structured_lessons, start=1):
        chap_dir = sections_md_root / lesson.get("chapter_slug", current_chapter["slug"])
        chap_dir.mkdir(parents=True, exist_ok=True)

        md_filename = f"{order_idx:03d}_{lesson['slug']}.md"
        md_filepath = chap_dir / md_filename
        full_markdown = "\n".join(lesson["content_lines"])

        with open(md_filepath, "w", encoding="utf-8") as f:
            f.write(full_markdown)

        manifest["lessons"].append(
            {
                "order_index": order_idx,
                "chapter_slug": lesson.get("chapter_slug", current_chapter["slug"]),
                "chapter_title": lesson.get("chapter_title", current_chapter["title"]),
                "section_slug": lesson["slug"],
                "section_title": lesson["title"],
                "start_page": lesson["start_page"],
                "end_page": lesson["end_page"],
                "markdown_file": str(md_filepath.relative_to(book_dir)),
                "images": lesson["images"],
                "word_count": len(full_markdown.split()),
            }
        )

    with open(book_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # Limpiar carpeta temporal raw_images para no duplicar espacio en disco
    shutil.rmtree(book_dir / "raw_images", ignore_errors=True)
    console.print(
        f"[green]✓ Segmentado en {len(structured_lessons)} lecciones con imágenes clasificadas en disco.[/green]"
    )


def main():
    for book_dir in PROCESSED_DIR.iterdir():
        if book_dir.is_dir():
            segment_book(book_dir)


if __name__ == "__main__":
    main()
```

### Resultado en Disco tras Ejecutar la Capa 1
Tu disco duro queda perfectamente estructurado y listo para escalar a cualquier cantidad de libros:

```text
data/processed/
├── fisica_universitaria_sears/
│   ├── manifest.json
│   ├── sections/
│   │   ├── cap_01_unidades_y_vectores/
│   │   │   ├── 001_sec_1_1_estandares_y_unidades.md
│   │   │   └── 002_sec_1_7_vectores_y_suma_de_vectores.md
│   └── images/
│       └── cap_01_unidades_y_vectores/
│           └── sec_1_7_vectores_y_suma_de_vectores/
│               └── p0014_img01_8a9f2b1c4d.png
└── electromagnetismo_griffiths/
    ├── manifest.json
    ├── sections/ ...
    └── images/ ...
```

---

## 5. Capa 2: Montaje de la Base de Datos Multi-Libro (SQLite + FTS5)

Para que la plataforma web (y cualquier agente de IA como Hydrogen) pueda consultar al instante conceptos cruzados entre **todos los libros de la materia** (por ejemplo, comparar cómo explica el *Sears* vs. el *Serway* vs. el *Tipler* el *"Teorema de Gauss"*), construimos una base de datos **SQLite** con extensión **FTS5 (Full-Text Search)** y soporte para tokenización Unicode con eliminación de acentos (`remove_diacritics 1`).

### Esquema Relacional

* **`books`**: Catálogo de libros de la materia (`id`, `slug`, `title`, `author`, `subject_area`).
* **`lessons`**: Cada sección segmentada (`id`, `book_id`, `chapter_title`, `section_title`, `order_index`, `start_page`, `end_page`, `content_md`, `word_count`).
* **`lesson_images`**: Registro de todas las figuras vinculadas a cada lección (`id`, `lesson_id`, `image_path`, `caption`, `page_number`).
* **`lessons_fts` (Tabla Virtual FTS5)**: Índice invertido sincronizado mediante *triggers* para búsquedas en milisegundos con ranking **BM25** y fragmentos resaltados (`snippet()`).

Crea el archivo `pipeline/03_build_database.py`:

```python
import json
import sqlite3
from pathlib import Path
from rich.console import Console

console = Console()
PROCESSED_DIR = Path("data/processed")
DB_PATH = Path("data/physics_kb.sqlite")


def init_db(conn: sqlite3.Connection):
    cursor = conn.cursor()

    # Activar llaves foráneas y modo WAL para lecturas concurrentes ultrarrápidas
    cursor.execute("PRAGMA foreign_keys = ON;")
    cursor.execute("PRAGMA journal_mode = WAL;")

    cursor.executescript(
        """
        DROP TABLE IF EXISTS lesson_images;
        DROP TABLE IF EXISTS lessons_fts;
        DROP TABLE IF EXISTS lessons;
        DROP TABLE IF EXISTS books;

        CREATE TABLE books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            subject TEXT DEFAULT 'Física General',
            total_lessons INTEGER DEFAULT 0
        );

        CREATE TABLE lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL,
            order_index INTEGER NOT NULL,
            chapter_slug TEXT NOT NULL,
            chapter_title TEXT NOT NULL,
            section_slug TEXT NOT NULL,
            section_title TEXT NOT NULL,
            start_page INTEGER,
            end_page INTEGER,
            content_md TEXT NOT NULL,
            word_count INTEGER DEFAULT 0,
            FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
        );

        CREATE TABLE lesson_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lesson_id INTEGER NOT NULL,
            image_path TEXT NOT NULL,
            caption TEXT,
            page_number INTEGER,
            width INTEGER,
            height INTEGER,
            FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
        );

        -- Índice Full-Text Search (FTS5) con soporte para español (ignora tildes en búsqueda)
        CREATE VIRTUAL TABLE lessons_fts USING fts5(
            book_title,
            chapter_title,
            section_title,
            content_md,
            content='lessons',
            content_rowid='id',
            tokenize='unicode61 remove_diacritics 1'
        );

        CREATE INDEX idx_lessons_book ON lessons(book_id, order_index);
        CREATE INDEX idx_images_lesson ON lesson_images(lesson_id);
        """
    )
    conn.commit()


def ingest_all_books():
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    cursor = conn.cursor()

    book_count = 0
    lesson_count = 0
    image_count = 0

    for book_dir in sorted(PROCESSED_DIR.iterdir()):
        manifest_path = book_dir / "manifest.json"
        if not book_dir.is_dir() or not manifest_path.exists():
            continue

        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        cursor.execute(
            """
            INSERT INTO books (slug, title, total_lessons)
            VALUES (?, ?, ?)
            """,
            (manifest["book_slug"], manifest["book_title"], manifest["total_lessons"]),
        )
        book_id = cursor.lastrowid
        book_count += 1

        for lesson in manifest["lessons"]:
            md_path = book_dir / lesson["markdown_file"]
            content_md = md_path.read_text(encoding="utf-8")

            cursor.execute(
                """
                INSERT INTO lessons (
                    book_id, order_index, chapter_slug, chapter_title,
                    section_slug, section_title, start_page, end_page,
                    content_md, word_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    book_id,
                    lesson["order_index"],
                    lesson["chapter_slug"],
                    lesson["chapter_title"],
                    lesson["section_slug"],
                    lesson["section_title"],
                    lesson["start_page"],
                    lesson["end_page"],
                    content_md,
                    lesson["word_count"],
                ),
            )
            lesson_id = cursor.lastrowid
            lesson_count += 1

            # Poblar índice FTS5 para búsqueda instantánea
            cursor.execute(
                """
                INSERT INTO lessons_fts (rowid, book_title, chapter_title, section_title, content_md)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    lesson_id,
                    manifest["book_title"],
                    lesson["chapter_title"],
                    lesson["section_title"],
                    content_md,
                ),
            )

            # Registrar imágenes asociadas a esta lección
            for img in lesson["images"]:
                # Ruta pública servida por el backend: /media/{book_slug}/images/...
                public_url = f"/media/{manifest['book_slug']}/{img['path']}"
                cursor.execute(
                    """
                    INSERT INTO lesson_images (
                        lesson_id, image_path, caption, page_number, width, height
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lesson_id,
                        public_url,
                        img["caption"],
                        img["page"],
                        img["width"],
                        img["height"],
                    ),
                )
                image_count += 1

    conn.commit()
    conn.close()

    console.print("\n[bold green]✓ Base de datos SQLite construida con éxito[/bold green]")
    console.print(f"  • Archivo: [cyan]{DB_PATH}[/cyan]")
    console.print(f"  • Libros indexados: [bold]{book_count}[/bold]")
    console.print(f"  • Lecciones totales: [bold]{lesson_count}[/bold]")
    console.print(f"  • Diagramas/Figuras vinculadas: [bold]{image_count}[/bold]")


if __name__ == "__main__":
    ingest_all_books()
```

---

## 6. Capa 3: Backend API con FastAPI

Este servidor expone la base de datos SQLite y sirve las imágenes extraídas directamente desde el disco sin sobrecargar la memoria RAM.

Crea el archivo `backend/app.py`:

```python
import sqlite3
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

DB_PATH = Path("data/physics_kb.sqlite")
PROCESSED_DIR = Path("data/processed")
FRONTEND_DIR = Path("frontend")

app = FastAPI(title="Physics Knowledge & Lesson Platform", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montar las carpetas procesadas para servir /media/{book_slug}/images/...
app.mount("/media", StaticFiles(directory=str(PROCESSED_DIR)), name="media")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.get("/")
def serve_frontend():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/books")
def list_books():
    """Devuelve todos los libros disponibles en la materia."""
    conn = get_db()
    books = conn.execute("SELECT * FROM books ORDER BY title ASC").fetchall()
    conn.close()
    return [dict(b) for b in books]


@app.get("/api/books/{book_slug}/curriculum")
def get_book_curriculum(book_slug: str):
    """Devuelve el árbol de capítulos y lecciones de un libro específico."""
    conn = get_db()
    book = conn.execute("SELECT * FROM books WHERE slug = ?", (book_slug,)).fetchone()
    if not book:
        conn.close()
        raise HTTPException(status_code=404, detail="Libro no encontrado")

    rows = conn.execute(
        """
        SELECT id, order_index, chapter_slug, chapter_title, section_slug,
               section_title, start_page, end_page, word_count
        FROM lessons
        WHERE book_id = ?
        ORDER BY order_index ASC
        """,
        (book["id"],),
    ).fetchall()
    conn.close()

    # Agrupar lecciones por capítulo
    chapters = {}
    for r in rows:
        c_slug = r["chapter_slug"]
        if c_slug not in chapters:
            chapters[c_slug] = {
                "chapter_slug": c_slug,
                "chapter_title": r["chapter_title"],
                "lessons": [],
            }
        chapters[c_slug]["lessons"].append(dict(r))

    return {
        "book": dict(book),
        "chapters": list(chapters.values()),
    }


@app.get("/api/lessons/{lesson_id}")
def get_lesson_detail(lesson_id: int):
    """Devuelve el contenido completo en Markdown, imágenes y navegación previa/siguiente."""
    conn = get_db()
    lesson = conn.execute(
        """
        SELECT l.*, b.slug AS book_slug, b.title AS book_title
        FROM lessons l
        JOIN books b ON l.book_id = b.id
        WHERE l.id = ?
        """,
        (lesson_id,),
    ).fetchone()

    if not lesson:
        conn.close()
        raise HTTPException(status_code=404, detail="Lección no encontrada")

    images = conn.execute(
        "SELECT * FROM lesson_images WHERE lesson_id = ? ORDER BY id ASC",
        (lesson_id,),
    ).fetchall()

    # Obtener IDs de lección anterior y siguiente dentro del mismo libro
    prev_lesson = conn.execute(
        "SELECT id, section_title FROM lessons WHERE book_id = ? AND order_index = ?",
        (lesson["book_id"], lesson["order_index"] - 1),
    ).fetchone()

    next_lesson = conn.execute(
        "SELECT id, section_title FROM lessons WHERE book_id = ? AND order_index = ?",
        (lesson["book_id"], lesson["order_index"] + 1),
    ).fetchone()

    conn.close()

    # Corregir rutas de imágenes dentro del Markdown hacia /media/...
    book_slug = lesson["book_slug"]
    content_md = lesson["content_md"].replace(f"](/{book_slug}/images/", f"](/media/{book_slug}/images/")

    return {
        "lesson": {**dict(lesson), "content_md": content_md},
        "images": [dict(img) for img in images],
        "prev_lesson": dict(prev_lesson) if prev_lesson else None,
        "next_lesson": dict(next_lesson) if next_lesson else None,
    }


@app.get("/api/search")
def search_across_books(
    q: str = Query(..., min_length=2),
    book_slug: Optional[str] = None,
    limit: int = 20,
):
    """
    Búsqueda ultrarrápida BM25 en todos los libros de la materia (o filtrada por libro).
    """
    conn = get_db()
    # Escapar comillas para consulta FTS5 segura
    safe_query = '"' + q.replace('"', '""') + '"'

    sql = """
        SELECT
            l.id AS lesson_id,
            b.slug AS book_slug,
            b.title AS book_title,
            l.chapter_title,
            l.section_title,
            l.start_page,
            snippet(lessons_fts, 3, '<mark>', '</mark>', '...', 28) AS excerpt,
            bm25(lessons_fts) AS rank
        FROM lessons_fts
        JOIN lessons l ON lessons_fts.rowid = l.id
        JOIN books b ON l.book_id = b.id
        WHERE lessons_fts MATCH ?
    """
    params = [safe_query]

    if book_slug:
        sql += " AND b.slug = ?"
        params.append(book_slug)

    sql += " ORDER BY rank ASC LIMIT ?"
    params.append(limit)

    try:
        results = conn.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        results = []
    finally:
        conn.close()

    return [dict(r) for r in results]
```

---

## 7. Capa 4: Plataforma Web de Lecciones Interactivas (`frontend/index.html`)

Esta interfaz web convierte tu base de datos de libros en un entorno de estudio completo con:
* **Selector Multi-Libro:** Cambia instantáneamente entre los distintos libros de la bibliografía de la materia.
* **Árbol de Capítulos y Lecciones:** Barra lateral colapsable con progreso de lectura guardado en `localStorage`.
* **Buscador Transversal:** Busca cualquier concepto (ej. *"ley de Faraday"*, *"momento de inercia"*) y compara cómo lo aborda cada libro de la materia.
* **Renderizado Matemático en $\LaTeX$ (`KaTeX`) + Markdown (`Marked.js`):** Muestra ecuaciones en línea y en bloque con nitidez tipográfica.
* **Galería Lateral de Diagramas y Visor Lightbox:** Todas las figuras de la lección actual aparecen en un panel dedicado y dentro del texto para ampliarlas al hacer clic.

Crea el archivo `frontend/index.html`:

```html
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Plataforma de Lecciones de Física — Bibliografía Unificada</title>

  <!-- Tailwind CSS -->
  <script src="https://cdn.tailwindcss.com"></script>

  <!-- Marked.js para renderizado de Markdown -->
  <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>

  <!-- KaTeX para renderizado rápido de ecuaciones LaTeX -->
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>

  <style>
    .lesson-prose h1 { font-size: 1.85rem; font-weight: 800; margin-bottom: 1rem; color: #0f172a; }
    .lesson-prose h2 { font-size: 1.4rem; font-weight: 700; margin-top: 1.75rem; margin-bottom: 0.75rem; color: #1e293b; border-bottom: 1px solid #e2e8f0; padding-bottom: 0.35rem; }
    .lesson-prose p { margin-bottom: 1rem; line-height: 1.75; color: #334155; font-size: 1.03rem; }
    .lesson-prose img { max-width: 100%; border-radius: 0.5rem; border: 1px solid #cbd5e1; margin: 1.25rem auto; display: block; cursor: zoom-in; background: #fff; padding: 0.5rem; }
    .lesson-prose em { display: block; text-align: center; font-size: 0.875rem; color: #64748b; margin-top: -0.75rem; margin-bottom: 1.5rem; }
    mark { background-color: #fef08a; padding: 0.1rem 0.25rem; border-radius: 0.2rem; font-weight: 600; }
  </style>
</head>
<body class="bg-slate-50 text-slate-800 h-screen flex flex-col overflow-hidden">

  <!-- Barra Superior -->
  <header class="bg-slate-900 text-white px-5 py-3 flex items-center justify-between shadow-md z-20">
    <div class="flex items-center gap-4">
      <span class="font-bold text-lg tracking-tight text-sky-400">⚛️ PhysicsKB</span>
      <select id="bookSelector" class="bg-slate-800 text-sm text-white border border-slate-700 rounded-lg px-3 py-1.5 focus:outline-none focus:border-sky-400">
        <option value="">Cargando libros...</option>
      </select>
    </div>

    <!-- Buscador Multi-Libro -->
    <div class="relative w-96">
      <input
        id="searchInput"
        type="text"
        placeholder="Buscar concepto en todos los libros (ej. Gauss, torque)..."
        class="w-full bg-slate-800 text-sm text-white placeholder-slate-400 border border-slate-700 rounded-lg px-3.5 py-1.5 focus:outline-none focus:border-sky-400"
      />
      <div id="searchResults" class="hidden absolute right-0 mt-2 w-[32rem] max-h-96 overflow-y-auto bg-white text-slate-800 rounded-xl shadow-2xl border border-slate-200 z-50 divide-y divide-slate-100"></div>
    </div>
  </header>

  <!-- Contenedor Principal de 3 Columnas -->
  <div class="flex-1 flex overflow-hidden">

    <!-- Columna 1: Índice de Capítulos y Lecciones -->
    <aside class="w-80 bg-white border-r border-slate-200 overflow-y-auto p-4 flex-shrink-0">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-xs font-bold uppercase tracking-wider text-slate-400">Contenido del Libro</h2>
        <span id="progressBadge" class="text-xs bg-sky-100 text-sky-800 font-semibold px-2 py-0.5 rounded-full">0% completado</span>
      </div>
      <div id="curriculumTree" class="space-y-3"></div>
    </aside>

    <!-- Columna 2: Visor de Lección -->
    <main id="lessonContainer" class="flex-1 overflow-y-auto px-8 py-8 bg-slate-50">
      <div class="max-w-3xl mx-auto bg-white rounded-2xl shadow-sm border border-slate-200 p-8">
        <div id="lessonMeta" class="flex items-center justify-between text-xs text-slate-500 mb-4 pb-3 border-b border-slate-100">
          <span id="lessonBreadcrumb">Selecciona una lección para comenzar</span>
          <span id="lessonPageBadge" class="font-mono bg-slate-100 px-2 py-0.5 rounded"></span>
        </div>

        <article id="lessonContent" class="lesson-prose">
          <p class="text-slate-400 text-center py-16">Elige un libro en el menú superior y selecciona una sección en el índice izquierdo.</p>
        </article>

        <!-- Barra de Acción y Navegación Inferior -->
        <div id="lessonFooter" class="hidden mt-10 pt-6 border-t border-slate-200 flex items-center justify-between">
          <button id="prevBtn" class="px-4 py-2 text-sm font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition">
            ← Anterior
          </button>

          <button id="completeBtn" class="px-5 py-2 text-sm font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-sm transition">
            ✓ Marcar lección como completada
          </button>

          <button id="nextBtn" class="px-4 py-2 text-sm font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition">
            Siguiente →
          </button>
        </div>
      </div>
    </main>

    <!-- Columna 3: Panel de Diagramas y Figuras de la Lección -->
    <aside class="w-72 bg-white border-l border-slate-200 overflow-y-auto p-4 flex-shrink-0 hidden xl:block">
      <h2 class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3">Diagramas de la Sección</h2>
      <div id="figuresPanel" class="space-y-4">
        <p class="text-xs text-slate-400">Las figuras asociadas a esta lección aparecerán aquí.</p>
      </div>
    </aside>

  </div>

  <!-- Modal Lightbox para Ampliar Diagramas -->
  <div id="lightboxModal" class="hidden fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-6" onclick="this.classList.add('hidden')">
    <div class="max-w-4xl max-h-full bg-white rounded-xl p-4 overflow-auto" onclick="event.stopPropagation()">
      <img id="lightboxImg" src="" alt="" class="max-h-[75vh] mx-auto" />
      <p id="lightboxCaption" class="text-center text-sm text-slate-700 mt-3 font-medium"></p>
    </div>
  </div>

  <script>
    const API_BASE = "";
    let currentBookSlug = "";
    let currentLessonId = null;
    let totalLessonsInBook = 0;

    const completedSet = new Set(JSON.parse(localStorage.getItem("completed_physics_lessons") || "[]"));

    function saveCompleted() {
      localStorage.setItem("completed_physics_lessons", JSON.stringify([...completedSet]));
      updateProgressBadge();
    }

    function updateProgressBadge() {
      if (!totalLessonsInBook) return;
      const pct = Math.round((completedSet.size / totalLessonsInBook) * 100);
      document.getElementById("progressBadge").textContent = `${completedSet.size} vistas`;
    }

    function openLightbox(src, caption) {
      document.getElementById("lightboxImg").src = src;
      document.getElementById("lightboxCaption").textContent = caption;
      document.getElementById("lightboxModal").classList.remove("hidden");
    }

    async function init() {
      const res = await fetch(`${API_BASE}/api/books`);
      const books = await res.json();
      const selector = document.getElementById("bookSelector");
      selector.innerHTML = books.map(b => `<option value="${b.slug}">${b.title} (${b.total_lessons} lecciones)</option>`).join("");

      if (books.length > 0) {
        loadBookCurriculum(books[0].slug);
      }

      selector.addEventListener("change", (e) => loadBookCurriculum(e.target.value));
    }

    async function loadBookCurriculum(bookSlug) {
      currentBookSlug = bookSlug;
      const res = await fetch(`${API_BASE}/api/books/${bookSlug}/curriculum`);
      const data = await res.json();
      totalLessonsInBook = data.book.total_lessons;
      updateProgressBadge();

      const tree = document.getElementById("curriculumTree");
      tree.innerHTML = data.chapters.map(chap => `
        <details open class="group border border-slate-100 rounded-lg bg-slate-50/60">
          <summary class="cursor-pointer px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-100 rounded-lg">
            ${chap.chapter_title}
          </summary>
          <ul class="px-2 pb-2 pt-1 space-y-1">
            ${chap.lessons.map(l => `
              <li>
                <button
                  onclick="loadLesson(${l.id})"
                  id="nav-lesson-${l.id}"
                  class="w-full text-left px-2.5 py-1.5 rounded-md text-xs flex items-center justify-between hover:bg-sky-50 hover:text-sky-700 transition ${completedSet.has(l.id) ? 'text-emerald-700 font-medium' : 'text-slate-600'}"
                >
                  <span class="truncate pr-2">${l.section_title}</span>
                  <span class="text-[10px] text-slate-400">p.${l.start_page}</span>
                </button>
              </li>
            `).join("")}
          </ul>
        </details>
      `).join("");

      // Cargar primera lección automáticamente
      if (data.chapters.length > 0 && data.chapters[0].lessons.length > 0) {
        loadLesson(data.chapters[0].lessons[0].id);
      }
    }

    async function loadLesson(lessonId) {
      currentLessonId = lessonId;
      const res = await fetch(`${API_BASE}/api/lessons/${lessonId}`);
      const data = await res.json();
      const l = data.lesson;

      // Actualizar migas de pan y páginas
      document.getElementById("lessonBreadcrumb").textContent = `${l.book_title} › ${l.chapter_title}`;
      document.getElementById("lessonPageBadge").textContent = `Págs. ${l.start_page} - ${l.end_page}`;

      // Renderizar Markdown y ecuaciones KaTeX
      const contentEl = document.getElementById("lessonContent");
      contentEl.innerHTML = marked.parse(l.content_md);

      renderMathInElement(contentEl, {
        delimiters: [
          { left: "$$", right: "$$", display: true },
          { left: "$", right: "$", display: false }
        ],
        throwOnError: false
      });

      // Hacer clicables todas las imágenes dentro del texto
      contentEl.querySelectorAll("img").forEach(img => {
        img.addEventListener("click", () => openLightbox(img.src, img.alt));
      });

      // Poblar panel lateral de diagramas
      const figuresPanel = document.getElementById("figuresPanel");
      if (data.images.length === 0) {
        figuresPanel.innerHTML = `<p class="text-xs text-slate-400">Sin diagramas extraídos en esta sección.</p>`;
      } else {
        figuresPanel.innerHTML = data.images.map(img => `
          <div class="border border-slate-200 rounded-lg p-2 bg-slate-50 hover:shadow-md transition cursor-pointer" onclick="openLightbox('${img.image_path}', '${(img.caption || '').replace(/'/g, "\\'")}')">
            <img src="${img.image_path}" alt="${img.caption}" class="w-full h-32 object-contain bg-white rounded mb-2" />
            <p class="text-[11px] text-slate-600 leading-snug">${img.caption}</p>
          </div>
        `).join("");
      }

      // Configurar botones inferiores
      const footer = document.getElementById("lessonFooter");
      footer.classList.remove("hidden");

      const prevBtn = document.getElementById("prevBtn");
      prevBtn.disabled = !data.prev_lesson;
      prevBtn.onclick = () => data.prev_lesson && loadLesson(data.prev_lesson.id);

      const nextBtn = document.getElementById("nextBtn");
      nextBtn.disabled = !data.next_lesson;
      nextBtn.onclick = () => data.next_lesson && loadLesson(data.next_lesson.id);

      const completeBtn = document.getElementById("completeBtn");
      completeBtn.onclick = () => {
        completedSet.add(lessonId);
        saveCompleted();
        const navItem = document.getElementById(`nav-lesson-${lessonId}`);
        if (navItem) navItem.classList.add("text-emerald-700", "font-medium");
        if (data.next_lesson) loadLesson(data.next_lesson.id);
      };

      document.getElementById("lessonContainer").scrollTop = 0;
    }

    // Buscador en vivo sobre SQLite FTS5
    let searchTimeout = null;
    document.getElementById("searchInput").addEventListener("input", (e) => {
      clearTimeout(searchTimeout);
      const q = e.target.value.trim();
      const resultsBox = document.getElementById("searchResults");

      if (q.length < 2) {
        resultsBox.classList.add("hidden");
        return;
      }

      searchTimeout = setTimeout(async () => {
        const res = await fetch(`${API_BASE}/api/search?q=${encodeURIComponent(q)}`);
        const hits = await res.json();

        if (hits.length === 0) {
          resultsBox.innerHTML = `<div class="p-4 text-xs text-slate-500">No se encontraron coincidencias en la bibliografía.</div>`;
        } else {
          resultsBox.innerHTML = hits.map(h => `
            <div class="p-3 hover:bg-sky-50 cursor-pointer transition" onclick="selectSearchResult('${h.book_slug}', ${h.lesson_id})">
              <div class="flex items-center justify-between text-[11px] font-semibold text-sky-700">
                <span>${h.book_title}</span>
                <span class="text-slate-400">Pág. ${h.start_page}</span>
              </div>
              <div class="text-xs font-bold text-slate-800 mt-0.5">${h.section_title}</div>
              <p class="text-xs text-slate-600 mt-1 line-clamp-2">${h.excerpt}</p>
            </div>
          `).join("");
        }
        resultsBox.classList.remove("hidden");
      }, 250);
    });

    async function selectSearchResult(bookSlug, lessonId) {
      document.getElementById("searchResults").classList.add("hidden");
      if (bookSlug !== currentBookSlug) {
        document.getElementById("bookSelector").value = bookSlug;
        await loadBookCurriculum(bookSlug);
      }
      await loadLesson(lessonId);
    }

    init();
  </script>
</body>
</html>
```

---

## 8. Ejecución del Pipeline Completo y Escalado a Múltiples Libros

### Paso 1: Ejecutar la Extracción e Indexación
Coloca todos los PDFs de tu materia dentro de `raw_books/` (por ejemplo: `sears_zemansky_vol1.pdf`, `serway_fisica_moderna.pdf`, `halliday_resnick.pdf`) y corre los tres scripts en secuencia:

```bash
python pipeline/01_extract_books.py
python pipeline/02_segment_sections.py
python pipeline/03_build_database.py
```

### Paso 2: Levantar la Plataforma Web de Lecciones
```bash
uvicorn backend.app:app --reload --port 8000
```
Abre en tu navegador **`http://localhost:8000`** para estudiar las lecciones con ecuaciones renderizadas, figuras organizadas por sección y búsqueda instantánea entre todos los libros.

### Paso 3: Integración con un Agente IA (ej. Hydrogen en Antigravity) con Consumo Mínimo de Tokens
Ahora que `data/physics_kb.sqlite` está construida, puedes pedirle a Hydrogen que genere **cuestionarios, ejercicios resueltos o comparativas teóricas** ejecutando consultas SQLite de 1 línea en lugar de leer PDFs:

```bash
sqlite3 data/physics_kb.sqlite "SELECT b.title, l.section_title, l.content_md FROM lessons_fts f JOIN lessons l ON f.rowid=l.id JOIN books b ON l.book_id=b.id WHERE lessons_fts MATCH 'conservacion energia mecanica' LIMIT 3;"
```
De esta forma, el agente recibe únicamente los 3 fragmentos exactos de los 3 libros (~1,800 tokens en total) y puede generar una lección enriquecida o un examen de práctica al instante.