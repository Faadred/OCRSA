"""Shared headless core service and warm model manager for Daemon, MCP, and CLI.

Keeps at most one OCR Reader and one Embedder warm in memory across calls, automatically unloads them
after `idle_seconds` of inactivity so laptop RAM/VRAM is released, and returns plain JSON-serializable dicts.
"""

from __future__ import annotations

import base64
import io
import tempfile
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from . import __version__, data_dir, llama_backend_info, llama_server_exe
from .ask import answer as ask_answer
from .ask import find_passages
from .config import Config
from .document import Document
from .embed import Embedder, Meaning
from .embed import model_path as embed_model_path
from .engines import DEFAULT_ENGINE, ENGINES, commercial_build, get_engine
from .errors import OcrsaError
from .export import FORMATS, is_rtl, save_all, save_tables, table_records, to_json, to_markdown, to_text
from .folders import Folders
from .hardware import HardwareInfo, detect_hardware
from .loader import library_dir, library_documents, open_document
from .pii import redact_document
from .pipeline import Reader
from .search import Index
from .tables import html_to_grids


class InvalidInputError(OcrsaError):
    """Invalid user/agent input, missing file, bad format, or unknown document (CLI exit code 2)."""

    exit_code = 2


class ModelNotInstalledError(OcrsaError):
    """Requested OCR model is not downloaded locally yet (CLI exit code 3)."""

    exit_code = 3


PRESETS = ("fast", "accurate", "ocrsa", "charts")
_PRESET_ALIASES = {"ocrsa": "surya2_ocrsa", "charts": "surya2_ocrsa"}


def _all_engines() -> dict[str, Any]:
    """Return all built-in and custom engine instances (custom:* via ocrsa.engines.all_engines)."""
    from . import engines as _engines

    if hasattr(_engines, "all_engines"):
        return _engines.all_engines()
    return {eid: cls() for eid, cls in ENGINES.items()}


def _engine_display_name(engine_id: str, engine: Any) -> str:
    """Human-readable unique model title (uses i18n.engine_title when available)."""
    try:
        from .ui.i18n import engine_title
    except ImportError:
        return getattr(engine, "name", engine_id)
    title = engine_title(engine_id)
    if title and title != engine_id:
        return title
    return getattr(engine, "name", engine_id)


def _engine_meta(engine_id: str, engine: Any) -> dict[str, Any]:
    """Extra custom/kind metadata without ever exposing raw API keys."""
    is_custom = engine_id.startswith("custom:")
    kind = getattr(engine, "kind", "builtin")
    meta: dict[str, Any] = {
        "custom": is_custom,
        "kind": kind,
        "display_name": _engine_display_name(engine_id, engine),
    }
    if is_custom:
        spec = getattr(engine, "spec", None)
        if spec is not None:
            meta["description"] = getattr(spec, "description", "")
            meta["url"] = getattr(spec, "url", "")
            meta["model"] = getattr(spec, "model", "")
            meta["model_path"] = getattr(spec, "model_path", "")
            meta["mmproj_path"] = getattr(spec, "mmproj_path", "")
            meta["has_api_key"] = bool(getattr(spec, "api_key", ""))
    return meta


def _hardware_fit(engine_id: str, hw: HardwareInfo, engine: Any = None) -> str:
    """Short hardware-fit label ('ideal', 'good', 'heavy', 'cpu-slow', 'remote-api') for an engine on `hw`."""
    if engine_id.startswith("custom:"):
        kind = getattr(engine, "kind", "api") if engine is not None else "api"
        return "remote-api" if kind == "api" else "good"
    prof = hw.profile
    is_q4_small = engine_id in ("athr08b_q4", "nuqta08b_q4")
    is_small = engine_id in ("athr08b", "nuqta08b")
    is_4b_q4 = engine_id == "nuqta4b_q4"
    is_surya = engine_id.startswith("surya")
    if prof == "cpu":
        if is_q4_small:
            return "ideal"
        if is_small:
            return "good"
        if is_4b_q4 or is_surya:
            return "heavy"
        return "cpu-slow"
    if prof == "lite":
        if is_small or is_q4_small:
            return "ideal"
        if is_surya:
            return "good"
        if is_4b_q4:
            return "heavy"
        return "cpu-slow"
    if prof == "medium":
        if is_4b_q4 or is_small or is_surya:
            return "ideal"
        if is_q4_small:
            return "good"
        return "heavy"
    # high
    if engine_id in ("nuqta4b", "nuqta4b_q4", "athr08b", "nuqta08b") or is_surya:
        return "ideal"
    return "good"


def resolve_preset(target: str, hw: HardwareInfo | None = None) -> tuple[str | None, str]:
    """Resolve a preset ('fast'|'accurate'|'ocrsa'|'charts') or engine ID -> (preset_or_None, engine_id)."""
    hw = hw or detect_hardware()
    comm = commercial_build()
    raw = (target or "").strip()
    key = raw.lower()
    if key == "fast":
        if hw.profile == "cpu":
            eid = "nuqta08b_q4" if comm else "athr08b_q4"
        else:
            eid = "nuqta08b" if comm else "athr08b"
        return "fast", eid
    if key == "accurate":
        eid = "nuqta4b" if hw.profile == "high" else "nuqta4b_q4"
        return "accurate", eid
    if key in _PRESET_ALIASES:
        if comm:
            raise InvalidInputError(f"Preset {key!r} is unavailable in commercial mode (OCRSA_COMMERCIAL=1).")
        return key, _PRESET_ALIASES[key]
    all_eng = _all_engines()
    if raw in all_eng:
        return None, raw
    if key in all_eng:
        return None, key
    raise InvalidInputError(
        f"Unknown model or preset {target!r}. Choose from: {', '.join(PRESETS)}, {', '.join(all_eng)}."
    )


def parse_pages(spec: str | list[int] | None, one_based: bool = True) -> list[int] | None:
    """Convert '1-3,7' (or [1,2,3]) -> sorted 0-based page indices."""
    if spec is None or spec == "":
        return None
    if isinstance(spec, list):
        try:
            return sorted(
                {int(p) - (1 if one_based else 0) for p in spec if int(p) >= (1 if one_based else 0)}
            )
        except (TypeError, ValueError) as e:
            raise InvalidInputError(f"Invalid page list {spec!r}.") from e
    pages: set[int] = set()
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            if "-" in part:
                a_str, b_str = part.split("-", 1)
                a, b = int(a_str.strip()), int(b_str.strip())
                if a > b:
                    raise InvalidInputError(f"Invalid page range {part!r}: start must be <= end.")
                if one_based:
                    pages.update(range(a - 1, b))
                else:
                    pages.update(range(a, b + 1))
            else:
                p = int(part)
                pages.add(p - 1 if one_based else p)
        except ValueError as e:
            raise InvalidInputError(f"Invalid page specification {spec!r}. Use e.g. '1-3,7'.") from e
    return sorted(p for p in pages if p >= 0)


def resolve_engine_id(engine: str | None = None) -> str:
    """Resolve None / 'auto' / preset name / built-in or custom:* engine ID for this PC."""
    all_eng = _all_engines()
    if engine and engine != "auto":
        if engine.lower() in PRESETS:
            return resolve_preset(engine)[1]
        if engine not in all_eng:
            raise InvalidInputError(
                f"Unknown engine {engine!r}. Choose from: auto, {', '.join(PRESETS)}, {', '.join(all_eng)}."
            )
        return engine
    hw = detect_hardware()
    rec = hw.recommended_engine
    if rec in all_eng and all_eng[rec].installed:
        return rec
    for eid in (rec, DEFAULT_ENGINE, *ENGINES.keys(), *all_eng.keys()):
        if eid in all_eng and all_eng[eid].installed:
            return eid
    return rec if rec in all_eng else DEFAULT_ENGINE


def _folder_scope(name: str | None) -> set[str] | None:
    if not name:
        return None
    folders = Folders.load()
    if folders.get(name) is None:
        raise InvalidInputError(
            f"No folder {name!r} in the library. Folders: {', '.join(folders.names) or 'none yet'}"
        )
    lib = library_dir()
    if not lib.is_dir():
        return set()
    return {str(d) for d in lib.iterdir() if d.is_dir() and folders.folder_of(d) == name}


def _find_library_doc(doc_id: str) -> Document:
    """Locate a document in the library by folder name or exact/case-insensitive file name."""
    target = Path(doc_id)
    if (target / "document.json").is_file():
        return Document.load(target)
    lib = library_dir()
    direct = lib / doc_id
    if (direct / "document.json").is_file():
        return Document.load(direct)
    low = doc_id.lower()
    docs = library_documents()
    for d in docs:
        if Path(d.folder).name.lower() == low or d.name.lower() == low:
            return d
    matches = [
        d for d in docs if Path(d.folder).name.lower().startswith(low) or d.name.lower().startswith(low)
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        names = ", ".join(Path(d.folder).name for d in matches[:5])
        raise InvalidInputError(f"Ambiguous document id {doc_id!r}. Matches: {names}")
    raise InvalidInputError(f"Document not found in library: {doc_id!r}")


def _extract_doc_tables(doc: Document) -> list[dict[str, Any]]:
    tables: list[dict[str, Any]] = []
    for page in doc.pages:
        t_idx = 0
        for b in page.blocks:
            if not b.is_table:
                continue
            for g in html_to_grids(b.html):
                t_idx += 1
                rec = table_records(g)
                tables.append(
                    {
                        "page": page.index + 1,
                        "table_index": t_idx,
                        "rows_count": g.rows,
                        "cols_count": g.cols,
                        "rtl": is_rtl(b.text),
                        **rec,
                    }
                )
    return tables


def _subset_doc(doc: Document, pages: list[int] | None) -> Document:
    if pages is None:
        return doc
    wanted = set(pages)
    return Document(
        source=doc.source,
        name=doc.name,
        folder=doc.folder,
        pages=[p for p in doc.pages if p.index in wanted],
    )


def _format_doc_content(doc: Document, output_format: str) -> str:
    fmt = output_format.lower()
    if fmt in ("md", "markdown"):
        return to_markdown(doc)
    if fmt in ("txt", "text"):
        return to_text(doc)
    if fmt == "json":
        return to_json(doc)
    return to_markdown(doc)


def _open_temp_document(
    tmp_dir: Path,
    source: Path | None = None,
    image_base64: str | None = None,
    dpi: int = 192,
    pages: list[int] | None = None,
) -> Document:
    """Render a file or base64 image into a temporary folder without touching data/library/."""
    import pypdfium2 as pdfium

    from .loader import IMAGE_TYPES, PDF_TYPES, _save_page

    if image_base64:
        raw = base64.b64decode(image_base64)
        with Image.open(io.BytesIO(raw)) as im:
            img = ImageOps.exif_transpose(im).convert("RGB")
            doc = Document(source="<image>", name="image.png", folder=str(tmp_dir))
            doc.pages.append(_save_page(tmp_dir, 0, img))
            return doc

    if source is None:
        raise InvalidInputError("Provide either a file path or image_base64.")
    if not source.exists():
        raise InvalidInputError(f"File not found: {source}")
    ext = source.suffix.lower()
    doc = Document(source=str(source.resolve()), name=source.name, folder=str(tmp_dir))
    if ext in PDF_TYPES:
        try:
            pdf = pdfium.PdfDocument(str(source))
        except pdfium.PdfiumError as e:
            raise InvalidInputError(f"Can't open PDF ({e}).") from e
        try:
            wanted = [i for i in (pages if pages is not None else range(len(pdf))) if 0 <= i < len(pdf)]
            for i in wanted:
                img = pdf[i].render(scale=dpi / 72).to_pil().convert("RGB")
                doc.pages.append(_save_page(tmp_dir, len(doc.pages), img))
        finally:
            pdf.close()
    elif ext in IMAGE_TYPES:
        with Image.open(source) as im:
            frames = getattr(im, "n_frames", 1)
            for i in range(frames):
                if pages is not None and i not in pages:
                    continue
                im.seek(i)
                img = ImageOps.exif_transpose(im).convert("RGB")
                doc.pages.append(_save_page(tmp_dir, len(doc.pages), img))
    else:
        raise InvalidInputError(f"Unsupported file type: {ext}")
    if not doc.pages:
        raise InvalidInputError("This file has no pages.")
    return doc


class ModelManager:
    """Thread-safe holder for one warm OCR Reader and one warm Embedder, with idle auto-unload."""

    def __init__(self, idle_seconds: float = 300.0):
        self.idle_seconds = max(0.0, float(idle_seconds))
        self._lock = threading.Lock()
        self._reader: Reader | None = None
        self._reader_key: tuple | None = None
        self._embedder: Embedder | None = None
        self._timer: threading.Timer | None = None
        self._last_used = 0.0

    def _touch(self) -> None:
        self._last_used = time.time()
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self.idle_seconds > 0:
            t = threading.Timer(self.idle_seconds, self._on_idle)
            t.daemon = True
            t.start()
            self._timer = t

    def _on_idle(self) -> None:
        with self._lock:
            if time.time() - self._last_used >= self.idle_seconds - 0.1:
                self._unload_locked()

    def _unload_locked(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._reader is not None:
            try:
                self._reader.stop()
            finally:
                self._reader = None
                self._reader_key = None
        if self._embedder is not None:
            try:
                self._embedder.stop()
            finally:
                self._embedder = None

    def get_reader(
        self,
        engine_id: str,
        table_engine_id: str | None = None,
        confidence: bool = True,
        cfg: Config | None = None,
    ) -> Reader:
        cfg = cfg or Config.load()
        key = (
            engine_id,
            table_engine_id or "",
            bool(confidence),
            cfg.hardware_mode,
            cfg.ocr_gpu_layers,
            cfg.ocr_parallel,
        )
        with self._lock:
            # Free embedder on lite/medium profiles so models don't compete for VRAM.
            if self._embedder is not None:
                hw = detect_hardware()
                mode = cfg.hardware_mode if cfg.hardware_mode != "auto" else hw.profile
                if mode in ("lite", "medium"):
                    self._embedder.stop()
                    self._embedder = None
            if self._reader is None or self._reader_key != key:
                if self._reader is not None:
                    self._reader.stop()
                    self._reader = None
                    self._reader_key = None
                self._reader = Reader(engine_id, table_engine_id or None, confidence=confidence, cfg=cfg)
                self._reader_key = key
            self._touch()
            return self._reader

    def get_embedder(self) -> Embedder | None:
        cfg = Config.load()
        if not cfg.meaning_search or embed_model_path() is None:
            return None
        with self._lock:
            if self._embedder is None:
                self._embedder = Embedder()
            self._touch()
            return self._embedder

    def attach_meaning(self, index: Index) -> None:
        emb = self.get_embedder()
        if emb is None or index.meaning is not None or not index.entries:
            return
        index.meaning = Meaning.build(index, emb)

    def unload_all(self) -> dict[str, Any]:
        with self._lock:
            had_ocr = self._reader is not None
            had_emb = self._embedder is not None
            self._unload_locked()
        return {"unloaded_ocr": had_ocr, "unloaded_embedder": had_emb}

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "loaded_ocr_engine": self._reader_key[0] if self._reader_key else None,
                "loaded_embedder": bool(self._embedder and self._embedder.running),
                "idle_seconds": self.idle_seconds,
            }


# ------------------------------------------------------------------ shared service operations


def ocr_source(
    manager: ModelManager,
    path: str | Path | None = None,
    image_base64: str | None = None,
    pages: str | list[int] | None = None,
    engine: str | None = "auto",
    output_format: str = "markdown",
    save_to_library: bool = False,
    redact: bool = False,
    confidence: bool | None = None,
    redo: bool = False,
    tables: str = "auto",
    out_dir: str | Path | None = None,
    export_formats: list[str] | str | None = None,
) -> dict[str, Any]:
    """Read a PDF/image file or base64 image and return extracted text/markdown/tables directly.

    When `redact=True`, sensitive identifiers (IDs, phones, IBANs, cards, emails) are masked in both
    the returned text/tables AND any exported files written via `out_dir`/`export_formats`, while the
    stored library document remains unmodified.
    """
    cfg = Config.load()
    eid = resolve_engine_id(engine)
    conf = cfg.check_marks if confidence is None else bool(confidence)
    table_eng = cfg.table_engine if tables == "auto" else ("" if tables == "none" else tables)
    page_list = parse_pages(pages, one_based=True)
    fmt_list: list[str] = []
    if out_dir is not None and export_formats:
        fmt_list = [
            f.strip().lower()
            for f in (export_formats.split(",") if isinstance(export_formats, str) else export_formats)
            if f.strip()
        ]
        bad = [f for f in fmt_list if f not in FORMATS]
        if bad:
            raise InvalidInputError(
                f"Unknown format(s): {', '.join(bad)}. Choose from: {', '.join(FORMATS)}."
            )
    reader = manager.get_reader(eid, table_eng or None, confidence=conf, cfg=cfg)
    t0 = time.perf_counter()

    def _run(doc: Document) -> dict[str, Any]:
        reader.read(doc, redo=redo)
        target_doc = doc
        masked = 0
        if redact:
            target_doc, masked = redact_document(doc)
        written: list[Path] = []
        if out_dir is not None and fmt_list:
            written = save_all(target_doc, out_dir, fmt_list)
        failed = [p.index + 1 for p in target_doc.pages if p.status != "done"]
        page_rows = [
            {
                "page": p.index + 1,
                "status": p.status,
                "engine": p.engine,
                "seconds": p.seconds,
                "error": p.error,
                "text": p.text,
            }
            for p in target_doc.pages
        ]
        res: dict[str, Any] = {
            "name": target_doc.name,
            "source": target_doc.source,
            "engine": eid,
            "pages": len(target_doc.pages),
            "failed_pages": failed,
            "seconds": round(time.perf_counter() - t0, 2),
            "masked": masked,
            "format": output_format,
            "content": _format_doc_content(target_doc, output_format),
            "tables": _extract_doc_tables(target_doc),
            "page_details": page_rows,
        }
        if written:
            res["outputs"] = [str(p) for p in written]
        if save_to_library:
            res["doc_id"] = Path(doc.folder).name
            res["doc_folder"] = doc.folder
        return res

    if save_to_library and path is not None:
        doc = open_document(path, dpi=reader.engine.render_dpi, pages=page_list)
        return _run(doc)

    with tempfile.TemporaryDirectory(prefix="ocrsa_") as tmp:
        doc = _open_temp_document(
            Path(tmp),
            source=Path(path) if path is not None else None,
            image_base64=image_base64,
            dpi=reader.engine.render_dpi,
            pages=page_list,
        )
        return _run(doc)


def extract_tables_service(
    manager: ModelManager,
    path: str | Path | None = None,
    doc_id: str | None = None,
    pages: str | list[int] | None = None,
    engine: str | None = "auto",
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Extract structured tables from a file (ephemeral OCR) or an already-read library document."""
    page_list = parse_pages(pages, one_based=True)
    if doc_id:
        doc = _subset_doc(_find_library_doc(doc_id), page_list)
        tables = _extract_doc_tables(doc)
        source_name = doc.name
    elif path is not None:
        res = ocr_source(
            manager,
            path=path,
            pages=page_list,
            engine=engine,
            output_format="markdown",
            save_to_library=False,
        )
        tables = res["tables"]
        source_name = res["name"]
    else:
        raise InvalidInputError("Provide either 'path' or 'doc_id'.")

    saved_to = ""
    if out_path:
        dest = Path(out_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        suffix = dest.suffix.lower().lstrip(".")
        if suffix == "json":
            import json

            dest.write_text(json.dumps(tables, ensure_ascii=False, indent=1), encoding="utf-8")
        elif doc_id:
            grids = [g for p in doc.pages for b in p.blocks if b.is_table for g in html_to_grids(b.html)]
            if grids:
                save_tables(grids, dest, rtl=True)
        elif suffix in ("xlsx", "csv"):
            # Reconstruct grids from records for ephemeral file extraction.
            from .tables import Cell, Grid

            grids = []
            for t in tables:
                cols = t.get("columns")
                rows_data = t.get("rows", [])
                if cols:
                    matrix = [cols] + [[str(r.get(c, "")) for c in cols] for r in rows_data]
                else:
                    matrix = [[str(v) for v in r] for r in rows_data]
                if not matrix:
                    continue
                n_cols = max(len(r) for r in matrix)
                cells = [
                    Cell(val, r_i, c_i, header=bool(cols and r_i == 0))
                    for r_i, row in enumerate(matrix)
                    for c_i, val in enumerate(row)
                ]
                grids.append(Grid(len(matrix), n_cols, cells))
            if grids:
                save_tables(grids, dest, rtl=bool(tables[0].get("rtl", True)))
        else:
            raise InvalidInputError("Output file must end in .xlsx, .csv, or .json.")
        saved_to = str(dest)

    return {"source": source_name, "table_count": len(tables), "tables": tables, "saved_to": saved_to}


def list_library_service(folder: str | None = None) -> dict[str, Any]:
    folders = Folders.load()
    docs = library_documents()
    if folder:
        if folders.get(folder) is None:
            raise InvalidInputError(
                f"No folder {folder!r} in the library. Folders: {', '.join(folders.names) or 'none yet'}"
            )
        docs = [d for d in docs if folders.folder_of(d.folder) == folder]
    items = [
        {
            "doc_id": Path(d.folder).name,
            "name": d.name,
            "source": d.source,
            "folder": folders.folder_of(d.folder),
            "pages": len(d.pages),
            "pages_done": sum(1 for p in d.pages if p.status == "done"),
            "done": d.done,
        }
        for d in docs
    ]
    return {"count": len(items), "folders": folders.names, "documents": items}


def get_document_service(
    doc_id: str, pages: str | list[int] | None = None, output_format: str = "markdown"
) -> dict[str, Any]:
    doc = _subset_doc(_find_library_doc(doc_id), parse_pages(pages, one_based=True))
    return {
        "doc_id": Path(doc.folder).name,
        "name": doc.name,
        "source": doc.source,
        "pages": len(doc.pages),
        "done": doc.done,
        "format": output_format,
        "content": _format_doc_content(doc, output_format),
        "tables": _extract_doc_tables(doc),
    }


def export_document_service(
    doc_id: str, formats: list[str] | str, out_dir: str | Path, redact: bool = False
) -> dict[str, Any]:
    fmt_list = [
        f.strip().lower() for f in (formats.split(",") if isinstance(formats, str) else formats) if f.strip()
    ]
    bad = [f for f in fmt_list if f not in FORMATS]
    if bad:
        raise InvalidInputError(f"Unknown format(s): {', '.join(bad)}. Choose from: {', '.join(FORMATS)}.")
    if not fmt_list:
        raise InvalidInputError("No export formats specified.")
    doc = _find_library_doc(doc_id)
    masked = 0
    if redact:
        doc, masked = redact_document(doc)
    written = save_all(doc, out_dir, fmt_list)
    return {
        "doc_id": Path(doc.folder).name,
        "name": doc.name,
        "masked": masked,
        "outputs": [str(p) for p in written],
    }


def search_library_service(
    manager: ModelManager,
    query: str,
    folder: str | None = None,
    limit: int = 10,
    use_meaning: bool = True,
) -> dict[str, Any]:
    index = Index.from_library()
    index.scope = _folder_scope(folder)
    if use_meaning:
        try:
            manager.attach_meaning(index)
        except OcrsaError:
            pass
    hits = index.search(query, limit=limit)
    return {
        "query": query,
        "folder": folder or "",
        "meaning_used": index.meaning is not None,
        "count": len(hits),
        "hits": [
            {
                **asdict(h),
                "doc_id": Path(h.doc_folder).name,
                "page": h.page + 1,
            }
            for h in hits
        ],
    }


def retrieve_passages_service(
    manager: ModelManager,
    query: str,
    folder: str | None = None,
    k: int = 6,
    use_meaning: bool = True,
) -> dict[str, Any]:
    """Return expanded passages with citations so an external AI agent can answer using its own LLM."""
    index = Index.from_library()
    index.scope = _folder_scope(folder)
    if use_meaning:
        try:
            manager.attach_meaning(index)
        except OcrsaError:
            pass
    hits = find_passages(index, query, k)
    return {
        "query": query,
        "folder": folder or "",
        "meaning_used": index.meaning is not None,
        "count": len(hits),
        "passages": [
            {
                "n": n,
                "doc_id": Path(h.doc_folder).name,
                "doc_name": h.doc_name,
                "page": h.page + 1,
                "section": h.section,
                "score": h.score,
                "text": h.snippet,
            }
            for n, h in enumerate(hits, start=1)
        ],
    }


def ask_library_service(
    manager: ModelManager,
    question: str,
    folder: str | None = None,
    k: int | None = None,
    llm_url: str | None = None,
    gguf: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    cfg = Config.load()
    if llm_url:
        cfg.llm_mode, cfg.llm_url = "external", llm_url
    elif gguf:
        cfg.llm_mode, cfg.llm_gguf = "builtin", gguf
    if api_key is not None:
        cfg.llm_api_key = api_key
    if k:
        cfg.llm_passages = k
    index = Index.from_library()
    index.scope = _folder_scope(folder)
    try:
        manager.attach_meaning(index)
    except OcrsaError:
        pass
    a = ask_answer(question, index, cfg)
    return {
        "question": a.question,
        "answer": a.text,
        "sources": [
            {
                "n": n,
                "doc_id": Path(h.doc_folder).name,
                "document": h.doc_name,
                "page": h.page + 1,
                "section": h.section,
                "text": h.snippet,
            }
            for n, h in a.sources
        ],
    }


def engines_service() -> dict[str, Any]:
    hw = detect_hardware()
    rec = resolve_engine_id("auto")
    rows = []
    for eid, e in _all_engines().items():
        rows.append(
            {
                "id": eid,
                "name": e.name,
                **_engine_meta(eid, e),
                "installed": e.installed,
                "default": eid == DEFAULT_ENGINE,
                "recommended": eid == rec,
                "download_mb": e.files.size_mb,
                "downloadable": bool(e.files.repo),
                "hardware_fit": _hardware_fit(eid, hw, e),
                "commercial": e.commercial,
                "license": e.license,
                "accuracy": e.accuracy_note,
            }
        )
    return {"recommended": rec, "hardware_profile": hw.profile, "engines": rows}


def models_list_service() -> dict[str, Any]:
    """Return UI presets ('fast', 'accurate', 'ocrsa'), all built-in + custom engines, and hardware fit."""
    hw = detect_hardware()
    cfg = Config.load()
    active = resolve_engine_id(cfg.engine)
    rec = hw.recommended_engine
    comm = commercial_build()

    preset_defs = [
        ("fast", "Fast everyday Arabic + bilingual OCR (ATHR-OCR-v1 on laptops & CPU)."),
        ("accurate", "Highest accuracy for contracts, complex tables, and financial statements (Nuqta 4B)."),
    ]
    if not comm:
        preset_defs.append(("ocrsa", "OCRSA fine-tuned chart-to-table specialist (alias: charts)."))

    presets: list[dict[str, Any]] = []
    for p_name, desc in preset_defs:
        _, eid = resolve_preset(p_name, hw)
        e = get_engine(eid)
        presets.append(
            {
                "preset": p_name,
                "engine": eid,
                "name": e.name,
                "display_name": _engine_display_name(eid, e),
                "custom": False,
                "installed": e.installed,
                "active": eid == active,
                "recommended": eid == rec,
                "download_mb": e.files.size_mb,
                "downloadable": bool(e.files.repo),
                "hardware_fit": _hardware_fit(eid, hw, e),
                "description": desc,
            }
        )

    models: list[dict[str, Any]] = []
    for eid, e in _all_engines().items():
        models.append(
            {
                "id": eid,
                "name": e.name,
                **_engine_meta(eid, e),
                "installed": e.installed,
                "default": eid == DEFAULT_ENGINE,
                "recommended": eid == rec,
                "active": eid == active,
                "download_mb": e.files.size_mb,
                "downloadable": bool(e.files.repo),
                "hardware_fit": _hardware_fit(eid, hw, e),
                "commercial": e.commercial,
                "license": e.license,
                "accuracy": e.accuracy_note,
            }
        )

    return {
        "hardware_profile": hw.profile,
        "recommended_engine": rec,
        "configured_engine": cfg.engine,
        "active_engine": active,
        "commercial_mode": comm,
        "embed_model_installed": embed_model_path() is not None,
        "presets": presets,
        "models": models,
    }


def add_custom_model_service(
    *,
    name: str,
    kind: str = "api",
    url: str = "",
    model: str = "",
    api_key: str = "",
    model_path: str = "",
    mmproj_path: str = "",
    prompt: str = "",
    description: str = "",
) -> dict[str, Any]:
    """Validate and register a user-supplied custom OCR model (external Vision API or local GGUF)."""
    from .engines.custom import CustomEngineSpec, save_custom_engine

    spec = CustomEngineSpec(
        name=name.strip(),
        kind=(kind or "api").strip().lower(),
        url=url.strip(),
        model=model.strip(),
        api_key=api_key,
        model_path=model_path.strip(),
        mmproj_path=mmproj_path.strip(),
        prompt=prompt,
        description=description.strip(),
    )
    try:
        saved = save_custom_engine(spec)
    except ValueError as err:
        raise InvalidInputError(str(err)) from err
    eng = get_engine(saved.id)
    return {
        "ok": True,
        "id": saved.id,
        "name": saved.name,
        "display_name": _engine_display_name(saved.id, eng),
        "kind": saved.kind,
        "custom": True,
        "installed": eng.installed,
        "url": saved.url,
        "model": saved.model,
        "model_path": saved.model_path,
        "mmproj_path": saved.mmproj_path,
        "description": saved.description,
        "has_api_key": bool(saved.api_key),
    }


def remove_custom_model_service(engine_id: str) -> dict[str, Any]:
    """Delete a registered custom OCR engine (`custom:*`). Raises InvalidInputError if not found."""
    from .engines.custom import delete_custom_engine

    eid = (engine_id or "").strip()
    if not eid:
        raise InvalidInputError("Provide a custom engine id (e.g. custom:my-ollama).")
    if not eid.startswith("custom:"):
        raise InvalidInputError(f"Only custom engines (custom:*) can be removed; got {eid!r}.")
    if not delete_custom_engine(eid):
        raise InvalidInputError(f"Custom engine not found: {eid!r}.")
    return {"ok": True, "removed": True, "id": eid}


def system_info_service(manager: ModelManager | None = None) -> dict[str, Any]:
    hw = detect_hardware()
    exe = llama_server_exe()
    info: dict[str, Any] = {
        "version": __version__,
        "data_dir": str(data_dir()),
        "llama_server": str(exe),
        "llama_server_exists": exe.exists(),
        "llama_backend": llama_backend_info(exe),
        "embed_model_installed": embed_model_path() is not None,
        "hardware": hw.to_dict(),
        "installed_engines": [eid for eid, e in _all_engines().items() if e.installed],
        "recommended_engine": resolve_engine_id("auto"),
    }
    if manager is not None:
        info["runtime"] = manager.status()
    return info
