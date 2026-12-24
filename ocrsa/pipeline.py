"""Read a document's pages with an OCR engine: several pages at once, each saved as soon as it's done.

    reader = Reader("surya2")
    with reader:                        # starts the engine (llama-server) once
        reader.read(doc, on_page=print)  # pages already read are skipped; edits are never overwritten

Stopping (cancel event, closing the app) loses at most the pages in flight; reading again resumes.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Self

from PIL import Image

from . import data_dir
from .document import Document, Page
from .engines import DEFAULT_ENGINE, get_engine
from .errors import OcrsaError

OnPage = Callable[[Document, Page, int, int], None]  # (doc, page, pages_done, pages_total)


class Reader:
    """Reads pages with one engine; optionally re-reads pages that have a table with a second engine.

    Table routing (`table_engine_id`): Surya 2 reads every page; when its reading contains a table, the whole page
    is read again by dots.mocr and that reading is kept. On the 83 public pages with tables dots.mocr was 4.7
    points more accurate and found 5.7 % more numbers (Surya drops cells and columns there); re-reading only the
    table crops made both models worse (they lose the page's context). The second engine starts on the first
    table page, so documents without tables cost nothing extra.
    """

    def __init__(
        self,
        engine_id: str = DEFAULT_ENGINE,
        table_engine_id: str | None = None,
        confidence: bool = True,
        cfg=None,
    ):
        self.engine = get_engine(engine_id)
        self.engine.confidence = confidence  # off: no per-block confidence, faster (Settings > Checking)
        self.engine.auto_deskew = bool(cfg.auto_deskew) if cfg is not None else False
        if not self.engine.installed:
            raise OcrsaError(
                "This reading engine isn't downloaded yet: choose it in Settings and press Read."
            )
        logs = data_dir() / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        self.server = self.engine.make_server(log=logs / f"llama-{self.engine.id}.log", cfg=cfg)
        self.table_engine = None
        self.table_server = None
        if table_engine_id and table_engine_id != engine_id and self.engine.route_tables:
            te = get_engine(table_engine_id)
            if te.installed:
                self.table_engine = te
                te.confidence = confidence
                self.table_server = te.make_server(log=logs / f"llama-{te.id}.log", cfg=cfg)
        self._lock = threading.Lock()
        self._table_lock = threading.Lock()

    def start(self) -> None:
        self.server.start()  # the table engine starts when the first table page needs it

    def stop(self) -> None:
        self.server.stop()
        if self.table_server:
            self.table_server.stop()

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    def _reread_tables(self, image: Image.Image, blocks: list) -> tuple[list, bool]:
        """The table engine's reading of a page whose first reading has a table (or the first reading if that
        fails or comes back empty)."""
        if self.table_engine is None or not any(b.is_table for b in blocks):
            return blocks, False
        try:
            with self._table_lock:  # one thread starts it; the others wait for it
                self.table_server.start()
            second = self.table_engine.read(self.table_server, image)
        except Exception:  # noqa: BLE001 - keep the first reading rather than lose the page
            return blocks, False
        if not any(b.text.strip() for b in second):
            return blocks, False
        return second, True

    def read(
        self,
        doc: Document,
        on_page: OnPage | None = None,
        cancel: threading.Event | None = None,
        redo: bool = False,
        overwrite_edits: bool = False,
    ) -> Document:
        cancel = cancel or threading.Event()
        todo = [p for p in doc.pages if redo or p.status != "done"]
        if not overwrite_edits:  # the user's edits are kept unless they asked to read those pages again
            todo = [p for p in todo if not any(b.edited for b in p.blocks)]
        total, done = len(doc.pages), sum(1 for p in doc.pages if p.status == "done" and p not in todo)
        if not todo:
            return doc
        self.server.start()
        max_workers = max(1, int(getattr(self.server, "parallel", self.engine.parallel)))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            pending = {}
            queue = list(todo)
            while queue or pending:
                while queue and len(pending) < max_workers and not cancel.is_set():
                    page = queue.pop(0)
                    pending[pool.submit(self._read_one, doc, page)] = page
                if not pending:
                    break
                finished, _ = wait(pending, timeout=0.5, return_when=FIRST_COMPLETED)
                for fut in finished:
                    page = pending.pop(fut)
                    fut.result()  # _read_one records its own errors on the page
                    done += 1
                    with self._lock:
                        doc.save()
                    if on_page:
                        on_page(doc, page, done, total)
                if cancel.is_set():
                    queue.clear()
        return doc

    def _read_one(self, doc: Document, page: Page) -> None:
        t0 = time.perf_counter()
        try:
            with Image.open(Path(doc.folder) / page.image) as im:
                image = im.convert("RGB")
            blocks = self.engine.read(self.server, image)
            blocks, rerouted = self._reread_tables(image, blocks)
            page.blocks, page.status, page.error = blocks, "done", ""
            page.engine = f"{self.engine.id}+{self.table_engine.id}" if rerouted else self.engine.id
        except Exception as e:  # noqa: BLE001 - one bad page must not stop the document
            page.status, page.error = "error", str(e)[:500]
            page.engine = self.engine.id
        page.seconds = round(time.perf_counter() - t0, 2)
