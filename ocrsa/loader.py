"""Open a PDF or image as a Document: every page becomes a PNG in the document's own folder.

PDF pages are drawn with pypdfium2 (Apache/BSD). We never trust a PDF's hidden text layer for Arabic: in our
tests every sample PDF had a broken one (reversed lines, swapped ligatures, wrong letters), so every page is
read from its image.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps

from . import data_dir
from .document import Document, Page
from .errors import OcrsaError

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
PDF_TYPES = {".pdf"}
SUPPORTED = IMAGE_TYPES | PDF_TYPES


def library_dir() -> Path:
    return data_dir() / "library"


def document_folder(source: Path, pages: list[int] | None = None) -> Path:
    """One folder per source file (and page selection), named after it plus a short hash of its path, size,
    date and the selected pages."""
    st = source.stat()
    key = f"{source.resolve()}|{st.st_size}|{int(st.st_mtime)}" + (f"|{pages}" if pages is not None else "")
    slug = re.sub(r"[^\w\-]+", "_", source.stem, flags=re.UNICODE)[:40].strip("_") or "document"
    return library_dir() / f"{slug}-{hashlib.sha1(key.encode()).hexdigest()[:8]}"


def open_document(
    source: Path | str,
    dpi: int = 192,
    pages: list[int] | None = None,
    on_page: Callable[[int, int], None] | None = None,
) -> Document:
    """Load `source` (PDF or image). Re-opening the same unchanged file returns the saved document,
    with its OCR results and edits. `pages`: 0-based page numbers to keep (default: all).
    `on_page(done, total)` is called after each page is drawn (big PDFs take a while)."""
    source = Path(source)
    if not source.exists():
        raise OcrsaError(f"File not found: {source}")
    ext = source.suffix.lower()
    if ext not in SUPPORTED:
        raise OcrsaError(
            f"Unsupported file type {ext}. Supported: PDF and images ({', '.join(sorted(IMAGE_TYPES))})."
        )
    folder = document_folder(source, pages)
    if (folder / "document.json").exists():
        return Document.load(folder)

    folder.mkdir(parents=True, exist_ok=True)
    doc = Document(source=str(source.resolve()), name=source.name, folder=str(folder))
    if ext in PDF_TYPES:
        try:
            pdf = pdfium.PdfDocument(str(source))
        except pdfium.PdfiumError as e:
            raise OcrsaError(f"Can't open this PDF ({e}). It may be damaged or password-protected.") from e
        try:
            wanted = [i for i in (pages if pages is not None else range(len(pdf))) if 0 <= i < len(pdf)]
            for i in wanted:
                img = pdf[i].render(scale=dpi / 72).to_pil().convert("RGB")
                doc.pages.append(_save_page(folder, len(doc.pages), img))
                if on_page:
                    on_page(len(doc.pages), len(wanted))
        finally:
            pdf.close()
    else:
        with Image.open(source) as im:
            frames = getattr(im, "n_frames", 1)
            for i in range(frames):  # multi-page TIFF
                if pages is not None and i not in pages:
                    continue
                im.seek(i)
                img = ImageOps.exif_transpose(im).convert("RGB")  # phone photos: respect EXIF rotation
                doc.pages.append(_save_page(folder, len(doc.pages), img))
    if not doc.pages:
        raise OcrsaError("This file has no pages.")
    doc.save()
    return doc


THUMB_SIZE = (220, 300)


def thumbnail_path(folder: Path | str, page: Page) -> Path:
    """Small JPEG of the page, made on first use (library cards and the page strip)."""
    thumb = Path(folder) / page.image.replace("page-", "thumb-").replace(".png", ".jpg")
    if not thumb.exists():
        with Image.open(Path(folder) / page.image) as im:
            im = im.convert("RGB")
            im.thumbnail(THUMB_SIZE)
            im.save(thumb, quality=80)
    return thumb


def _save_page(folder: Path, index: int, img: Image.Image) -> Page:
    name = f"page-{index + 1:04d}.png"
    img.save(folder / name)
    page = Page(index=index, width=img.width, height=img.height, image=name)
    thumbnail_path(folder, page)
    return page


def library_documents() -> list[Document]:
    """Every document in the library, most recently changed first."""
    docs = []
    for f in sorted(library_dir().glob("*/document.json"), key=lambda p: -p.stat().st_mtime):
        try:
            docs.append(Document.load(f.parent))
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return docs
