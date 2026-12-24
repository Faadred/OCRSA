"""Warm local HTTP daemon and Web UI server for OCRSA.

Serves the modern browser/LAN Web UI from `ocrsa/web/` alongside the full JSON REST API for agents,
scripts, and small-office servers. Uses Python stdlib only (`ThreadingHTTPServer`).

    ocrsa serve --port 8765 --idle-minutes 5
    ocrsa web --lan --port 8765
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import data_dir, llama_backend_info, llama_server_exe, mcp_command
from .config import Config
from .document import Block, Document
from .engines import get_engine, ui_engines
from .engines.custom import CustomEngineSpec, delete_custom_engine, save_custom_engine
from .errors import OcrsaError
from .export import FORMATS, save
from .folders import Folders
from .hardware import detect_hardware
from .loader import SUPPORTED, library_dir, open_document, thumbnail_path
from .models import download_engine
from .pii import redact_document
from .preprocess import deskew_page, rotate_page
from .service import (
    ModelManager,
    _find_library_doc,
    ask_library_service,
    engines_service,
    export_document_service,
    extract_tables_service,
    get_document_service,
    list_library_service,
    ocr_source,
    resolve_engine_id,
    retrieve_passages_service,
    search_library_service,
    system_info_service,
)
from .ui.i18n import STRINGS

WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".json": "application/json; charset=utf-8",
}
EDITABLE_CONFIG_KEYS = {
    "ui_lang",
    "ui_theme",
    "engine",
    "low_confidence",
    "check_marks",
    "redact",
    "hardware_mode",
    "auto_deskew",
    "meaning_search",
    "llm_mode",
    "llm_models_dir",
    "llm_gguf",
    "llm_url",
    "llm_model",
    "llm_api_key",
    "llm_temperature",
    "llm_max_tokens",
    "llm_passages",
    "llm_think",
}


def daemon_info_path() -> Path:
    return data_dir() / "daemon.json"


def _write_daemon_info(url: str, port: int) -> None:
    p = daemon_info_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"url": url, "port": port, "pid": os.getpid()}, indent=1), encoding="utf-8")
    tmp.replace(p)


def _remove_daemon_info() -> None:
    try:
        daemon_info_path().unlink(missing_ok=True)
    except OSError:
        pass


def _log(message: str) -> None:
    stream = sys.stderr
    if stream is None:
        return
    try:
        stream.write(message)
        stream.flush()
    except (OSError, ValueError):
        pass


def _daemon_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data.get("ok"))
    except (OSError, ValueError):
        return False


def local_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def _i18n_pair(key: str, fallback: str = "") -> dict[str, str]:
    entry = STRINGS.get(key, {})
    return {"ar": entry.get("ar") or entry.get("en") or fallback, "en": entry.get("en") or fallback}


def _config_payload(port: int = 8765, host: str = "127.0.0.1") -> dict[str, Any]:
    cfg = Config.load()
    hw = detect_hardware()
    rec = resolve_engine_id("auto")
    engines = []
    for eid in ui_engines(hw):
        e = get_engine(eid)
        is_custom = eid.startswith("custom:")
        name_pair = {"ar": e.name, "en": e.name} if is_custom else _i18n_pair(f"engine_name_{eid}", e.name)
        desc_pair = (
            {"ar": e.accuracy_note, "en": e.accuracy_note}
            if is_custom
            else _i18n_pair(f"engine_{eid}", e.accuracy_note)
        )
        engines.append(
            {
                "id": eid,
                "name": name_pair,
                "description": desc_pair,
                "installed": e.installed,
                "recommended": eid == rec,
                "size_mb": e.files.size_mb,
                "commercial": e.commercial,
                "downloadable": bool(e.files.repo),
                "custom": is_custom,
                "kind": getattr(e, "kind", "builtin"),
                "url": getattr(e, "url", ""),
                "model": getattr(e, "model", ""),
                "model_path": getattr(e, "model_path", ""),
                "mmproj_path": getattr(e, "mmproj_path", ""),
            }
        )
    cmd, args = mcp_command()
    mcp_config = {
        "mcpServers": {
            "ocrsa": {
                "command": cmd,
                "args": args,
            }
        }
    }
    lan = local_lan_ip()
    urls = [f"http://127.0.0.1:{port}"]
    if host == "0.0.0.0" and lan != "127.0.0.1":
        urls.append(f"http://{lan}:{port}")
    return {
        "config": asdict(cfg),
        "ui_engines": engines,
        "hardware": hw.to_dict(),
        "llama_backend": llama_backend_info(llama_server_exe()),
        "mcp_config": mcp_config,
        "server_urls": urls,
        "lan_hint": f"http://{lan}:{port}",
    }


def _doc_pages_payload(doc: Document) -> dict[str, Any]:
    return {
        "doc_id": Path(doc.folder).name,
        "name": doc.name,
        "source": doc.source,
        "folder": Folders.load().folder_of(doc.folder),
        "done": doc.done,
        "pages": [
            {
                "index": p.index,
                "number": p.index + 1,
                "width": p.width,
                "height": p.height,
                "status": p.status,
                "engine": p.engine,
                "seconds": p.seconds,
                "error": p.error,
                "blocks": [
                    {
                        "label": b.label,
                        "bbox": list(b.bbox),
                        "html": b.html,
                        "text": b.text,
                        "confidence": b.confidence,
                        "edited": b.edited,
                        "is_table": b.is_table,
                    }
                    for b in p.blocks
                ],
            }
            for p in doc.pages
        ],
    }


class JobManager:
    """Lightweight background task registry for async OCR and model downloads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}

    def start(self, kind: str, fn) -> str:
        jid = uuid.uuid4().hex[:12]
        job: dict[str, Any] = {
            "id": jid,
            "kind": kind,
            "status": "running",
            "done": 0,
            "total": 0,
            "message": "",
            "result": None,
            "error": "",
            "created_at": time.time(),
        }
        with self._lock:
            self._jobs[jid] = job
            # Keep memory bounded
            if len(self._jobs) > 100:
                oldest = sorted(self._jobs.items(), key=lambda kv: kv[1]["created_at"])[:-50]
                for k, _ in oldest:
                    self._jobs.pop(k, None)

        def update(done: int = 0, total: int = 0, message: str = "") -> None:
            with self._lock:
                job["done"] = done
                job["total"] = total
                if message:
                    job["message"] = message

        def runner() -> None:
            try:
                res = fn(update)
                with self._lock:
                    job["status"] = "done"
                    job["result"] = res
                    if job["total"] > 0:
                        job["done"] = job["total"]
            except Exception as e:  # noqa: BLE001
                with self._lock:
                    job["status"] = "error"
                    job["error"] = str(e)

        t = threading.Thread(target=runner, daemon=True)
        t.start()
        return jid

    def get(self, jid: str) -> dict[str, Any] | None:
        with self._lock:
            j = self._jobs.get(jid)
            return dict(j) if j is not None else None


def _run_read_job(
    manager: ModelManager,
    doc_id: str,
    engine_id: str | None,
    redo: bool,
    page_num: int | None,
    crop: list[float] | None,
    update,
) -> dict[str, Any]:
    from PIL import Image

    cfg = Config.load()
    eid = resolve_engine_id(engine_id or cfg.engine)
    table_eng = cfg.table_engine if cfg.table_engine != eid else ""
    doc = _find_library_doc(doc_id)
    reader = manager.get_reader(eid, table_eng or None, confidence=cfg.check_marks, cfg=cfg)
    reader.start()

    if page_num is not None:
        idx = int(page_num) - 1
        if not (0 <= idx < len(doc.pages)):
            raise OcrsaError(f"Page {page_num} out of range (1-{len(doc.pages)}).")
        update(0, 1, f"Reading page {page_num}")
        page = doc.pages[idx]
        with Image.open(doc.page_image(page)) as im:
            rgb = im.convert("RGB")
            if crop and len(crop) == 4:
                x0 = max(0, min(round(crop[0]), rgb.width - 1))
                y0 = max(0, min(round(crop[1]), rgb.height - 1))
                x1 = max(x0 + 1, min(round(crop[2]), rgb.width))
                y1 = max(y0 + 1, min(round(crop[3]), rgb.height))
                sub = rgb.crop((x0, y0, x1, y1))
                blocks = reader.engine.read(reader.server, sub)
                for b in blocks:
                    bx0, by0, bx1, by1 = b.bbox
                    b.bbox = (bx0 + x0, by0 + y0, bx1 + x0, by1 + y0)
                    b.edited = True
                page.blocks.extend(blocks)
                page.status = "done"
            else:
                t0 = time.perf_counter()
                page.blocks = reader.engine.read(reader.server, rgb)
                page.status = "done"
                page.error = ""
                page.engine = eid
                page.seconds = round(time.perf_counter() - t0, 2)
        doc.save()
        update(1, 1, "Done")
        return {"doc_id": Path(doc.folder).name, "page": page_num, "engine": eid}

    total = len(doc.pages)
    update(0, total, "Starting engine")

    def on_page(_d, p, done, tot):
        update(done, tot, f"Read page {p.index + 1} of {tot}")

    reader.read(doc, on_page=on_page, redo=redo, overwrite_edits=redo)
    return {"doc_id": Path(doc.folder).name, "pages": total, "engine": eid}


def make_handler(manager: ModelManager, token: str = "", host: str = "127.0.0.1", port: int = 8765):
    jobs = JobManager()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            _log(f"[ocrsa-daemon] {self.address_string()} - {fmt % args}\n")

        def _send_bytes(
            self, code: int, data: bytes, content_type: str, extra_headers: dict[str, str] | None = None
        ) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send_bytes(code, raw, "application/json; charset=utf-8")

        def _check_auth(self) -> bool:
            if not token:
                return True
            auth = self.headers.get("Authorization", "")
            if auth == f"Bearer {token}":
                return True
            self._send_json(401, {"error": "Unauthorized"})
            return False

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def _serve_static(self, rel: str) -> None:
            root = WEB_DIR.resolve()
            target = (root / rel).resolve()
            if root not in target.parents and target != root:
                return self._send_json(403, {"error": "Forbidden"})
            if not target.is_file():
                return self._send_json(404, {"error": "Not found"})
            ctype = STATIC_TYPES.get(target.suffix.lower(), "application/octet-stream")
            return self._send_bytes(200, target.read_bytes(), ctype, {"Cache-Control": "no-cache"})

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers", "Content-Type, Authorization, X-Filename, X-Folder"
            )
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            qs = urllib.parse.parse_qs(parsed.query)

            # Static Web UI assets
            if path in ("/", "/index.html"):
                return self._serve_static("index.html")
            if path.startswith("/static/"):
                return self._serve_static(path[len("/static/") :])

            if path == "/health":
                return self._send_json(200, {"ok": True, **manager.status()})
            if not self._check_auth():
                return
            try:
                if path == "/v1/system":
                    return self._send_json(200, system_info_service(manager))
                if path == "/v1/engines":
                    return self._send_json(200, engines_service())
                if path == "/v1/config":
                    return self._send_json(200, _config_payload(port=port, host=host))
                if path == "/v1/folders":
                    f = Folders.load()
                    return self._send_json(
                        200, {"folders": [{"name": fl.name, "watch": fl.watch} for fl in f.folders]}
                    )
                if path.startswith("/v1/jobs/"):
                    jid = path[len("/v1/jobs/") :]
                    job = jobs.get(jid)
                    if job is None:
                        return self._send_json(404, {"error": f"Unknown job: {jid}"})
                    return self._send_json(200, job)
                if path == "/v1/library":
                    folder = qs.get("folder", [None])[0]
                    return self._send_json(200, list_library_service(folder=folder))

                m_pages = re.fullmatch(r"/v1/library/([^/]+)/pages", path)
                if m_pages:
                    doc_id = urllib.parse.unquote(m_pages.group(1))
                    return self._send_json(200, _doc_pages_payload(_find_library_doc(doc_id)))

                m_img = re.fullmatch(r"/v1/library/([^/]+)/page/(\d+)/(image|thumb)", path)
                if m_img:
                    doc_id = urllib.parse.unquote(m_img.group(1))
                    p_num = int(m_img.group(2))
                    kind = m_img.group(3)
                    doc = _find_library_doc(doc_id)
                    if not (1 <= p_num <= len(doc.pages)):
                        return self._send_json(404, {"error": "Page not found"})
                    page = doc.pages[p_num - 1]
                    if kind == "thumb":
                        tp = thumbnail_path(doc.folder, page)
                        return self._send_bytes(200, tp.read_bytes(), "image/jpeg")
                    return self._send_bytes(200, doc.page_image(page).read_bytes(), "image/png")

                m_dl = re.fullmatch(r"/v1/library/([^/]+)/download/([a-zA-Z0-9]+)", path)
                if m_dl:
                    doc_id = urllib.parse.unquote(m_dl.group(1))
                    fmt = m_dl.group(2).lower()
                    if fmt not in FORMATS:
                        raise OcrsaError(f"Unknown format: {fmt}")
                    doc = _find_library_doc(doc_id)
                    if qs.get("redact", ["0"])[0] in ("1", "true", "yes"):
                        doc, _ = redact_document(doc)
                    stem = Path(doc.name).stem
                    with tempfile.TemporaryDirectory(prefix="ocrsa_dl_") as tmp:
                        out = Path(tmp) / f"{stem}.{fmt}"
                        save(doc, out)
                        data = out.read_bytes()
                    quoted = urllib.parse.quote(f"{stem}.{fmt}")
                    return self._send_bytes(
                        200,
                        data,
                        "application/octet-stream",
                        {"Content-Disposition": f"attachment; filename*=UTF-8''{quoted}"},
                    )

                if path.startswith("/v1/library/"):
                    doc_id = urllib.parse.unquote(path[len("/v1/library/") :])
                    pages = qs.get("pages", [None])[0]
                    fmt = qs.get("format", ["markdown"])[0]
                    return self._send_json(200, get_document_service(doc_id, pages=pages, output_format=fmt))

                return self._send_json(404, {"error": f"Not found: {path}"})
            except OcrsaError as e:
                return self._send_json(400, {"error": str(e)})
            except Exception as e:  # noqa: BLE001
                return self._send_json(500, {"error": str(e)})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            if not self._check_auth():
                return
            try:
                if path == "/v1/upload":
                    raw_name = urllib.parse.unquote(self.headers.get("X-Filename", "upload.pdf"))
                    safe_name = Path(raw_name).name or "upload.pdf"
                    ext = Path(safe_name).suffix.lower()
                    if ext not in SUPPORTED:
                        raise OcrsaError(f"Unsupported file type: {ext}")
                    length = int(self.headers.get("Content-Length", "0") or 0)
                    if length <= 0:
                        raise OcrsaError("Empty upload.")
                    data = self.rfile.read(length)
                    uploads_dir = data_dir() / "uploads"
                    uploads_dir.mkdir(parents=True, exist_ok=True)
                    dest = uploads_dir / safe_name
                    if dest.exists():
                        dest = uploads_dir / f"{Path(safe_name).stem}-{uuid.uuid4().hex[:6]}{ext}"
                    dest.write_bytes(data)
                    cfg = Config.load()
                    dpi = get_engine(resolve_engine_id(cfg.engine)).render_dpi
                    doc = open_document(dest, dpi=dpi)
                    folder_name = urllib.parse.unquote(self.headers.get("X-Folder", "")).strip()
                    if folder_name:
                        fl = Folders.load()
                        if fl.get(folder_name) is not None:
                            fl.move(doc.folder, folder_name)
                            fl.save()
                    return self._send_json(
                        200,
                        {
                            "doc_id": Path(doc.folder).name,
                            "name": doc.name,
                            "pages": len(doc.pages),
                            "folder": folder_name,
                        },
                    )

                body = self._read_json()

                if path == "/v1/config":
                    cfg = Config.load()
                    for k, v in body.items():
                        if k in EDITABLE_CONFIG_KEYS:
                            setattr(cfg, k, v)
                    cfg.save()
                    return self._send_json(200, _config_payload(port=port, host=host))

                if path == "/v1/custom-engines":
                    spec = CustomEngineSpec(
                        id=str(body.get("id", "") or ""),
                        name=str(body.get("name", "") or ""),
                        kind=str(body.get("kind", "api") or "api"),
                        model_path=str(body.get("model_path", "") or ""),
                        mmproj_path=str(body.get("mmproj_path", "") or ""),
                        url=str(body.get("url", "") or ""),
                        model=str(body.get("model", "") or ""),
                        api_key=str(body.get("api_key", "") or ""),
                        prompt=str(body.get("prompt", "") or ""),
                        description=str(body.get("description", "") or ""),
                        parallel=int(body.get("parallel", 2) or 2),
                        ctx_per_slot=int(body.get("ctx_per_slot", 8192) or 8192),
                    )
                    saved = save_custom_engine(spec)
                    cfg_payload = _config_payload(port=port, host=host)
                    return self._send_json(
                        200,
                        {"engine": asdict(saved), "ui_engines": cfg_payload["ui_engines"]},
                    )

                if path == "/v1/folders":
                    fl = Folders.load()
                    action = body.get("action", "")
                    if action == "create":
                        fl.create(str(body.get("name", "")))
                    elif action == "rename":
                        fl.rename(str(body.get("old", "")), str(body.get("new", "")))
                    elif action == "delete":
                        fl.delete(str(body.get("name", "")))
                    elif action == "move":
                        doc = _find_library_doc(str(body.get("doc_id", "")))
                        fl.move(doc.folder, str(body.get("folder", "")))
                    else:
                        raise OcrsaError(f"Unknown folder action: {action!r}")
                    fl.save()
                    return self._send_json(
                        200, {"folders": [{"name": f.name, "watch": f.watch} for f in fl.folders]}
                    )

                m_dl_eng = re.fullmatch(r"/v1/engines/([^/]+)/download", path)
                if m_dl_eng:
                    eid = urllib.parse.unquote(m_dl_eng.group(1))
                    engine = get_engine(eid)

                    def _dl(update):
                        folder = download_engine(
                            engine,
                            on_progress=lambda d, tot: update(d, tot, f"Downloading {engine.name}"),
                        )
                        return {"engine": eid, "folder": str(folder)}

                    jid = jobs.start("download", _dl)
                    return self._send_json(202, {"job_id": jid, "engine": eid})

                m_read = re.fullmatch(r"/v1/library/([^/]+)/read", path)
                if m_read:
                    doc_id = urllib.parse.unquote(m_read.group(1))
                    jid = jobs.start(
                        "read",
                        lambda upd: _run_read_job(
                            manager,
                            doc_id=doc_id,
                            engine_id=body.get("engine"),
                            redo=bool(body.get("redo", False)),
                            page_num=body.get("page"),
                            crop=body.get("crop"),
                            update=upd,
                        ),
                    )
                    return self._send_json(202, {"job_id": jid})

                m_rot = re.fullmatch(r"/v1/library/([^/]+)/page/(\d+)/(rotate|deskew)", path)
                if m_rot:
                    doc_id = urllib.parse.unquote(m_rot.group(1))
                    p_idx = int(m_rot.group(2)) - 1
                    op = m_rot.group(3)
                    doc = _find_library_doc(doc_id)
                    if not (0 <= p_idx < len(doc.pages)):
                        raise OcrsaError("Page out of range.")
                    if op == "rotate":
                        page = rotate_page(doc, p_idx, clockwise=bool(body.get("clockwise", True)))
                        return self._send_json(200, {"width": page.width, "height": page.height})
                    angle = deskew_page(doc, p_idx)
                    p = doc.pages[p_idx]
                    return self._send_json(200, {"angle": angle, "width": p.width, "height": p.height})

                if path == "/v1/ocr":
                    return self._send_json(
                        200,
                        ocr_source(
                            manager,
                            path=body.get("path"),
                            image_base64=body.get("image_base64"),
                            pages=body.get("pages"),
                            engine=body.get("engine", "auto"),
                            output_format=body.get("format", "markdown"),
                            save_to_library=bool(body.get("save_to_library", False)),
                            redact=bool(body.get("redact", False)),
                            confidence=body.get("confidence"),
                            redo=bool(body.get("redo", False)),
                            tables=body.get("tables", "auto"),
                        ),
                    )
                if path == "/v1/tables":
                    return self._send_json(
                        200,
                        extract_tables_service(
                            manager,
                            path=body.get("path"),
                            doc_id=body.get("doc_id"),
                            pages=body.get("pages"),
                            engine=body.get("engine", "auto"),
                            out_path=body.get("out_path"),
                        ),
                    )
                if path == "/v1/search":
                    return self._send_json(
                        200,
                        search_library_service(
                            manager,
                            query=body.get("query", ""),
                            folder=body.get("folder"),
                            limit=int(body.get("limit", 10)),
                            use_meaning=bool(body.get("use_meaning", True)),
                        ),
                    )
                if path == "/v1/retrieve":
                    return self._send_json(
                        200,
                        retrieve_passages_service(
                            manager,
                            query=body.get("query", ""),
                            folder=body.get("folder"),
                            k=int(body.get("k", 6)),
                            use_meaning=bool(body.get("use_meaning", True)),
                        ),
                    )
                if path == "/v1/ask":
                    return self._send_json(
                        200,
                        ask_library_service(
                            manager,
                            question=body.get("question", ""),
                            folder=body.get("folder"),
                            k=body.get("k"),
                            llm_url=body.get("llm_url"),
                            gguf=body.get("gguf"),
                            api_key=body.get("api_key"),
                        ),
                    )
                if path == "/v1/unload":
                    return self._send_json(200, manager.unload_all())
                if path.startswith("/v1/library/") and path.endswith("/export"):
                    raw_id = path[len("/v1/library/") : -len("/export")]
                    doc_id = urllib.parse.unquote(raw_id)
                    return self._send_json(
                        200,
                        export_document_service(
                            doc_id=doc_id,
                            formats=body.get("formats", ["md"]),
                            out_dir=body.get("out_dir", "."),
                            redact=bool(body.get("redact", False)),
                        ),
                    )
                return self._send_json(404, {"error": f"Not found: {path}"})
            except (OcrsaError, ValueError, KeyError) as e:
                return self._send_json(400, {"error": str(e)})
            except Exception as e:  # noqa: BLE001
                return self._send_json(500, {"error": str(e)})

        def do_PUT(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            if not self._check_auth():
                return
            try:
                m_blocks = re.fullmatch(r"/v1/library/([^/]+)/page/(\d+)/blocks", path)
                if m_blocks:
                    doc_id = urllib.parse.unquote(m_blocks.group(1))
                    p_idx = int(m_blocks.group(2)) - 1
                    body = self._read_json()
                    doc = _find_library_doc(doc_id)
                    if not (0 <= p_idx < len(doc.pages)):
                        raise OcrsaError("Page out of range.")
                    new_blocks = []
                    for b in body.get("blocks", []):
                        bbox = tuple(float(v) for v in b.get("bbox", [0, 0, 0, 0])[:4])
                        if len(bbox) != 4:
                            bbox = (0.0, 0.0, 0.0, 0.0)
                        new_blocks.append(
                            Block(
                                label=str(b.get("label", "text")),
                                bbox=bbox,
                                html=str(b.get("html", "")),
                                confidence=b.get("confidence"),
                                edited=bool(b.get("edited", True)),
                            )
                        )
                    page = doc.pages[p_idx]
                    page.blocks = new_blocks
                    if page.status != "done" and new_blocks:
                        page.status = "done"
                    doc.save()
                    return self._send_json(200, _doc_pages_payload(doc)["pages"][p_idx])
                return self._send_json(404, {"error": f"Not found: {path}"})
            except (OcrsaError, ValueError, KeyError) as e:
                return self._send_json(400, {"error": str(e)})
            except Exception as e:  # noqa: BLE001
                return self._send_json(500, {"error": str(e)})

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            if not self._check_auth():
                return
            try:
                m_custom = re.fullmatch(r"/v1/custom-engines/(.+)", path)
                if m_custom:
                    eid = urllib.parse.unquote(m_custom.group(1))
                    if not delete_custom_engine(eid):
                        return self._send_json(404, {"error": f"Unknown custom engine: {eid}"})
                    cfg_payload = _config_payload(port=port, host=host)
                    return self._send_json(
                        200,
                        {"deleted": True, "id": eid, "ui_engines": cfg_payload["ui_engines"]},
                    )
                m_doc = re.fullmatch(r"/v1/library/([^/]+)", path)
                if m_doc:
                    doc_id = urllib.parse.unquote(m_doc.group(1))
                    doc = _find_library_doc(doc_id)
                    target = Path(doc.folder).resolve()
                    if library_dir().resolve() not in target.parents:
                        raise OcrsaError("Refusing to delete outside the library directory.")
                    shutil.rmtree(target, ignore_errors=True)
                    fl = Folders.load()
                    fl.forget(doc.folder)
                    fl.save()
                    return self._send_json(200, {"deleted": doc_id})
                return self._send_json(404, {"error": f"Not found: {path}"})
            except OcrsaError as e:
                return self._send_json(400, {"error": str(e)})
            except Exception as e:  # noqa: BLE001
                return self._send_json(500, {"error": str(e)})

    return Handler


def run_daemon(
    host: str = "127.0.0.1",
    port: int = 8765,
    idle_minutes: float = 5.0,
    token: str = "",
    open_browser: bool = False,
) -> int:
    manager = ModelManager(idle_seconds=idle_minutes * 60.0)
    try:
        server = ThreadingHTTPServer((host, port), make_handler(manager, token=token, host=host, port=port))
    except OSError:
        if open_browser and port != 0 and _daemon_healthy(port):
            url = f"http://127.0.0.1:{port}"
            _log(f"OCRSA Web UI already running on {url}; opening browser.\n")
            webbrowser.open(url)
            return 0
        raise
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    _write_daemon_info(url, actual_port)
    _log(f"OCRSA Web UI & daemon listening on {url} (idle unload: {idle_minutes:g} min)\n")
    if host == "0.0.0.0":
        _log(f"Office LAN URL: http://{local_lan_ip()}:{actual_port}\n")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    def _shutdown(*_args: Any) -> None:
        server.shutdown()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _shutdown)
        except ValueError:
            pass

    try:
        server.serve_forever()
    finally:
        server.server_close()
        manager.unload_all()
        _remove_daemon_info()
    return 0
