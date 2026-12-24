"""Background work for the window: reading pages and downloading models, off the UI thread."""

from __future__ import annotations

import threading
import time

from PySide6.QtCore import QThread, Signal

from ..document import Document
from ..engines import Engine
from ..pipeline import Reader


class ReadWorker(QThread):
    engine_ready = Signal()
    page_done = Signal(int, int, int)  # page index, pages done, pages total
    finished_ok = Signal(float, bool)  # seconds, was stopped
    failed = Signal(str)

    def __init__(self, reader: Reader, doc: Document, redo: bool = False, overwrite_edits: bool = False):
        super().__init__()
        self.reader, self.doc, self.redo, self.overwrite_edits = reader, doc, redo, overwrite_edits
        self.cancel = threading.Event()

    def run(self) -> None:
        t0 = time.perf_counter()
        try:
            self.reader.start()
            self.engine_ready.emit()
            self.reader.read(
                self.doc,
                on_page=lambda d, page, done, total: self.page_done.emit(page.index, done, total),
                cancel=self.cancel,
                redo=self.redo,
                overwrite_edits=self.overwrite_edits,
            )
            self.finished_ok.emit(time.perf_counter() - t0, self.cancel.is_set())
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.failed.emit(str(e))


class OpenWorker(QThread):
    """Draw a PDF's pages to images off the UI thread (a 200-page PDF takes a while)."""

    progress = Signal(int, int)
    opened = Signal(object)  # Document
    failed = Signal(str)

    def __init__(self, path, dpi: int):
        super().__init__()
        self.path, self.dpi = path, dpi

    def run(self) -> None:
        from ..loader import open_document

        try:
            self.opened.emit(
                open_document(self.path, dpi=self.dpi, on_page=lambda d, t: self.progress.emit(d, t))
            )
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class QueueWorker(QThread):
    """Read every unread page of several documents, one document after another."""

    doc_started = Signal(int, int, str)  # doc number (1-based), doc count, name
    page_done = Signal(int, int)  # pages done, pages total (of the current document)
    finished_ok = Signal(int, bool)  # pages read in total, was stopped
    failed = Signal(str)

    def __init__(self, reader: Reader, folders: list[str]):
        super().__init__()
        self.reader, self.folders = reader, folders
        self.cancel = threading.Event()

    def run(self) -> None:
        from pathlib import Path

        read = 0
        try:
            self.reader.start()
            for n, folder in enumerate(self.folders, start=1):
                if self.cancel.is_set():
                    break
                doc = Document.load(Path(folder))
                self.doc_started.emit(n, len(self.folders), doc.name)
                before = sum(1 for p in doc.pages if p.status == "done")
                self.reader.read(doc, on_page=lambda d, p, done, total: self.page_done.emit(done, total),
                                 cancel=self.cancel)  # fmt: skip
                read += sum(1 for p in doc.pages if p.status == "done") - before
            self.finished_ok.emit(read, self.cancel.is_set())
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class AskWorker(QThread):
    """Answer one question from the library with the local language model (built-in or external)."""

    status = Signal(str)  # "searching" | "loading" | "answering"
    partial = Signal(str)  # the answer so far
    finished_ok = Signal(object, float)  # Answer, seconds
    failed = Signal(str)

    def __init__(self, question: str, index, cfg, llm=None, embedder=None, history=None):
        super().__init__()
        self.question, self.index, self.cfg, self.llm, self.embedder = question, index, cfg, llm, embedder
        self.history = list(history) if history else None
        self.cancel = threading.Event()

    def run(self) -> None:
        from ..ask import answer

        t0 = time.perf_counter()
        try:
            if self.index.meaning is None and self.embedder is not None:
                from ..embed import Meaning

                self.status.emit("searching")
                self.index.meaning = Meaning.build(self.index, self.embedder)
            a = answer(self.question, self.index, self.cfg, llm=self.llm, on_status=self.status.emit,
                       on_text=self.partial.emit, cancel=self.cancel, history=self.history)  # fmt: skip
            self.finished_ok.emit(a, time.perf_counter() - t0)
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.failed.emit(str(e))


class MeaningWorker(QThread):
    """Prepare meaning search for an index: embed the passages that have no cached vector yet."""

    progress = Signal(int, int)  # passages done, total to embed
    finished_ok = Signal(object)  # the index, now with .meaning
    failed = Signal(str)

    def __init__(self, index, embedder):
        super().__init__()
        self.index, self.embedder = index, embedder

    def run(self) -> None:
        from ..embed import Meaning

        try:
            self.index.meaning = Meaning.build(
                self.index, self.embedder, lambda d, t: self.progress.emit(d, t)
            )
            self.finished_ok.emit(self.index)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class FileDownloadWorker(QThread):
    """Download with progress, for anything with a download(on_progress, cancel) function."""

    progress = Signal(float, float)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.cancel = threading.Event()

    def run(self) -> None:
        from ..models import Cancelled

        try:
            self.fn(lambda d, t: self.progress.emit(d, t), self.cancel)
            self.finished_ok.emit()
        except Cancelled:
            self.failed.emit("")
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class DownloadWorker(QThread):
    progress = Signal(float, float)  # bytes done, bytes total (float: Qt ints are 32-bit, models are > 2 GB)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, engine: Engine):
        super().__init__()
        self.engine = engine
        self.cancel = threading.Event()

    def run(self) -> None:
        from ..models import Cancelled, download_engine

        try:
            download_engine(self.engine, lambda d, t: self.progress.emit(d, t), self.cancel)
            self.finished_ok.emit()
        except Cancelled:
            self.failed.emit("")
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class ExportWorker(QThread):
    """Export a document (with optional PII redaction) off the UI thread."""

    finished_ok = Signal(list, int)  # written paths (as str), masked count
    failed = Signal(str)

    def __init__(self, doc: Document, folder: str, formats: list[str], redact: bool = False):
        super().__init__()
        self.doc = doc
        self.folder = folder
        self.formats = formats
        self.redact = redact

    def run(self) -> None:
        from ..export import save_all
        from ..pii import redact_document

        try:
            doc = self.doc
            masked = 0
            if self.redact:
                doc, masked = redact_document(self.doc)
            paths = save_all(doc, self.folder, self.formats)
            self.finished_ok.emit([str(p) for p in paths], masked)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class ReadPageWorker(QThread):
    """Re-read a single page of a document (optionally with a chosen engine)."""

    finished_ok = Signal(int, float)  # page index, seconds
    failed = Signal(str)

    def __init__(self, reader: Reader, doc: Document, page_index: int):
        super().__init__()
        self.reader = reader
        self.doc = doc
        self.page_index = page_index

    def run(self) -> None:
        from PIL import Image

        t0 = time.perf_counter()
        try:
            self.reader.start()
            page = self.doc.pages[self.page_index]
            with Image.open(self.doc.page_image(page)) as im:
                image = im.convert("RGB")
            blocks = self.reader.engine.read(self.reader.server, image)
            page.blocks = blocks
            page.status = "done"
            page.error = ""
            page.engine = self.reader.engine.id
            page.seconds = round(time.perf_counter() - t0, 2)
            self.doc.save()
            self.finished_ok.emit(self.page_index, time.perf_counter() - t0)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class RegionWorker(QThread):
    """OCR a cropped rectangle of one page and return blocks with page-relative bboxes."""

    finished_ok = Signal(int, list)  # page index, list[Block]
    failed = Signal(str)

    def __init__(
        self, reader: Reader, doc: Document, page_index: int, box: tuple[float, float, float, float]
    ):
        super().__init__()
        self.reader = reader
        self.doc = doc
        self.page_index = page_index
        self.box = box

    def run(self) -> None:
        from PIL import Image

        try:
            self.reader.start()
            page = self.doc.pages[self.page_index]
            with Image.open(self.doc.page_image(page)) as im:
                rgb = im.convert("RGB")
                x0 = max(0, min(round(self.box[0]), rgb.width - 1))
                y0 = max(0, min(round(self.box[1]), rgb.height - 1))
                x1 = max(x0 + 1, min(round(self.box[2]), rgb.width))
                y1 = max(y0 + 1, min(round(self.box[3]), rgb.height))
                crop = rgb.crop((x0, y0, x1, y1))
            blocks = self.reader.engine.read(self.reader.server, crop)
            for b in blocks:
                bx0, by0, bx1, by1 = b.bbox
                b.bbox = (bx0 + x0, by0 + y0, bx1 + x0, by1 + y0)
                b.edited = True
            self.finished_ok.emit(self.page_index, blocks)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class BatchExportWorker(QThread):
    """Export multiple library documents off the UI thread."""

    progress = Signal(int, int, str)  # done, total, doc name
    finished_ok = Signal(int, int)  # docs exported, files written
    failed = Signal(str)

    def __init__(self, folders: list[str], out_dir: str, formats: list[str], redact: bool = False):
        super().__init__()
        self.folders = folders
        self.out_dir = out_dir
        self.formats = formats
        self.redact = redact
        self.cancel = threading.Event()

    def run(self) -> None:
        from pathlib import Path

        from ..export import save_all
        from ..pii import redact_document

        exported = 0
        total_files = 0
        total = len(self.folders)
        try:
            for i, folder in enumerate(self.folders, start=1):
                if self.cancel.is_set():
                    break
                doc = Document.load(Path(folder))
                self.progress.emit(i - 1, total, doc.name)
                if self.redact:
                    doc, _ = redact_document(doc)
                paths = save_all(doc, self.out_dir, self.formats)
                total_files += len(paths)
                exported += 1
                self.progress.emit(i, total, doc.name)
            self.finished_ok.emit(exported, total_files)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))
