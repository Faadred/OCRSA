"""OCRSA — Local Arabic, bilingual & multilingual document OCR for humans and AI agents.

Runs 100% locally (CUDA / Vulkan / CPU, zero cloud uploads, GNU AGPL-3.0-or-later).
Tiny install: `ocrsa setup` auto-fetches `llama-server` (~30 MB) and a starter model on demand.

Decision tree (quick examples):
  Bootstrap a fresh PC (runtime + starter model)
    ocrsa setup --preset fast --dry-run --json      # preview
    ocrsa setup --preset fast --json                # install

  Quick answer / summary in chat (no files cluttering library)
    ocrsa read scan.pdf --pages 1-3 --fast --no-library --no-save --inline --json

  Extract structured tables (JSON columns/rows, optional Excel/CSV)
    ocrsa tables statement.pdf --json
    ocrsa tables statement.pdf -o tables.xlsx --json

  Deliver editable files back to the user (7 export formats)
    ocrsa read scan.pdf -f docx,xlsx,pdf -o out --json
    ocrsa export memo.pdf -f docx,pdf --redact -o out --json

  Folder of many PDFs + cited search (agent answers directly, no chat LLM needed)
    ocrsa batch scans\\ --glob "*.pdf" --fast -f md,json -o out --json
    ocrsa retrieve "ما مدة العقد؟" -k 6 --json

  Bring your own OCR model (Ollama, LM Studio, OpenAI-compatible API, or local GGUF)
    ocrsa models list --json
    ocrsa models add --name "Ollama Qwen2.5-VL" --kind api \\
        --url http://localhost:11434/v1 --model qwen2.5vl:7b --json
    ocrsa models remove custom:ollama-qwen2-5-vl --json

  Complete agent cheatsheet & MCP setup
    ocrsa guide                                     # full workflow cheatsheet
    ocrsa agent-setup --target mcp                  # ready-to-paste MCP JSON

Supported input types:
  .pdf, .png, .jpg, .jpeg, .tif, .tiff, .bmp, .webp

Supported export formats (-f / --formats, comma-separated):
  md    Markdown (headings, RTL/LTR text, tables)
  txt   Plain text
  json  Structured blocks, bounding boxes & confidence scores
  docx  Editable Word document (RTL Arabic paragraphs & tables)
  xlsx  Excel workbook (real numbers, RTL sheets, accounting parentheses)
  html  Standalone HTML document (dir="rtl")
  pdf   Searchable PDF (original page images + shaped Arabic text layer)

Privacy / PII redaction (--redact):
  Available on `read`, `batch`, and `export`. Masks Saudi national IDs, phone numbers,
  IBANs, credit card numbers, and email addresses as [ID], [PHONE], [IBAN], etc.
  in outputs only — the stored library document is never altered.

JSON contract (--json):
  Every command guarantees STRICT UTF-8 JSON on stdout; progress, logs, and warnings
  go strictly to stderr. Optional BYO chat LLM: `ask` is only for users who configured
  their own LLM — AI agents should extract via `read`/`tables` or cite via `retrieve`.

Exit codes:
  0  success
  1  runtime error
  2  invalid input / missing file / bad arguments
  3  required model not installed
"""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import json
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, TextIO

from . import PROJECT_DIR, data_dir, mcp_command
from .engines import get_engine
from .errors import OcrsaError
from .export import FORMATS, save_all, to_json, to_markdown, to_text
from .loader import SUPPORTED, open_document
from .service import (
    InvalidInputError,
    ModelManager,
    ModelNotInstalledError,
    _extract_doc_tables,
    _open_temp_document,
    add_custom_model_service,
    engines_service,
    export_document_service,
    extract_tables_service,
    get_document_service,
    list_library_service,
    models_list_service,
    parse_pages,
    remove_custom_model_service,
    resolve_engine_id,
    resolve_preset,
    retrieve_passages_service,
    system_info_service,
)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_INVALID_INPUT = 2
EXIT_MODEL_MISSING = 3

# Set by main() before redirecting stdout -> stderr during --json execution.
_JSON_STREAM: TextIO | None = None


def _reconfigure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError, AttributeError):
                pass


def _emit_json(payload: Any) -> None:
    stream = _JSON_STREAM if _JSON_STREAM is not None else sys.stdout
    if stream is None:
        return
    stream.write(json.dumps(payload, ensure_ascii=False, indent=1) + "\n")
    stream.flush()


def _err_code_label(exit_code: int) -> str:
    if exit_code == EXIT_INVALID_INPUT:
        return "invalid_input"
    if exit_code == EXIT_MODEL_MISSING:
        return "model_not_installed"
    return "runtime_error"


def _classify_ocrsa_error(err: OcrsaError, engine_hint: str = "") -> tuple[int, str]:
    explicit = getattr(err, "exit_code", None)
    if isinstance(explicit, int) and explicit in (EXIT_ERROR, EXIT_INVALID_INPUT, EXIT_MODEL_MISSING):
        hint = f"ocrsa models install {engine_hint or 'fast'}" if explicit == EXIT_MODEL_MISSING else ""
        return explicit, hint
    msg = str(err).lower()
    if "isn't downloaded yet" in msg or "not downloaded" in msg or "model not installed" in msg:
        return EXIT_MODEL_MISSING, f"ocrsa models install {engine_hint or 'fast'}"
    if any(
        k in msg
        for k in (
            "file not found",
            "no pdf or image",
            "unsupported file type",
            "document not found",
            "unknown format",
            "unknown engine",
            "unknown model",
            "no folder ",
            "ambiguous document",
            "invalid page",
        )
    ):
        return EXIT_INVALID_INPUT, ""
    return EXIT_ERROR, ""


def _make_reader(engine_id: str, table_engine: str | None, confidence: bool, cfg: Any):
    from .pipeline import Reader

    try:
        return Reader(engine_id, table_engine or None, confidence=confidence, cfg=cfg)
    except OcrsaError as err:
        code, _ = _classify_ocrsa_error(err, engine_hint=engine_id)
        if code == EXIT_MODEL_MISSING:
            raise ModelNotInstalledError(
                f"Engine '{engine_id}' is not installed. Run: ocrsa models install {engine_id}"
            ) from err
        raise


def _inputs(paths: list[str], glob_pattern: str | None = None, recursive: bool = False) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            raise InvalidInputError(f"File or directory not found: {raw}")
        if p.is_dir():
            iterator = p.rglob("*") if recursive else p.iterdir()
            matched = []
            for f in sorted(iterator):
                if not f.is_file() or f.suffix.lower() not in SUPPORTED:
                    continue
                if glob_pattern and not fnmatch.fnmatch(f.name, glob_pattern):
                    continue
                matched.append(f)
            files.extend(matched)
        else:
            if p.suffix.lower() not in SUPPORTED:
                raise InvalidInputError(
                    f"Unsupported file type: {p.suffix or '(none)'} ({p}). "
                    f"Supported: {', '.join(sorted(SUPPORTED))}."
                )
            if glob_pattern and not fnmatch.fnmatch(p.name, glob_pattern):
                continue
            files.append(p)
    return files


def _validate_formats(raw: str) -> list[str]:
    formats = [f.strip().lower() for f in raw.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad:
        raise InvalidInputError(f"Unknown format(s): {', '.join(bad)}. Choose from: {', '.join(FORMATS)}.")
    return formats


def _log_progress(msg: str, as_json: bool = False) -> None:
    print(msg, file=sys.stderr if as_json else sys.stdout, flush=True)


def cmd_read(args) -> int:
    from .config import Config

    formats = _validate_formats(args.formats) if not args.no_save else _validate_formats(args.formats or "md")
    files = _inputs(args.inputs)
    if not files:
        raise InvalidInputError("No PDF or image files found.")
    page_list = parse_pages(args.pages)

    cfg = Config.load()
    engine_id = resolve_engine_id(args.engine)
    confidence = False if args.fast else cfg.check_marks
    tables = cfg.table_engine if args.tables == "auto" else ("" if args.tables == "none" else args.tables)
    include_inline = bool(args.inline or args.no_save or args.stdout)
    results = []
    cancel = threading.Event()

    with _make_reader(engine_id, tables or None, confidence=confidence, cfg=cfg) as reader:
        for f in files:
            t0 = time.perf_counter()

            def progress(d, page, done, total, name=f.name):
                if not args.stdout:
                    state = "ok" if page.status == "done" else f"error: {page.error[:80]}"
                    _log_progress(
                        f"  {name}: page {page.index + 1} ({done}/{total}) {state} {page.seconds}s",
                        as_json=args.json,
                    )

            def _process(doc, _f=f, _t0=t0):
                try:
                    reader.read(doc, on_page=progress, cancel=cancel, redo=args.redo)
                except KeyboardInterrupt:
                    cancel.set()
                    raise
                masked = 0
                if args.redact:
                    from .pii import redact_document

                    doc, masked = redact_document(doc)
                written: list[Path] = []
                if not args.no_save:
                    out_dir = Path(args.out) if args.out else _f.parent
                    written = save_all(doc, out_dir, formats)
                failed = [p.index + 1 for p in doc.pages if p.status != "done"]
                row = {
                    "file": str(_f),
                    "engine": engine_id,
                    "pages": len(doc.pages),
                    "failed_pages": failed,
                    "seconds": round(time.perf_counter() - _t0, 1),
                    "outputs": [str(p) for p in written],
                    "masked": masked,
                }
                if include_inline and args.json:
                    fmt = formats[0] if formats else "md"
                    row["markdown"] = to_markdown(doc)
                    row["text"] = to_text(doc)
                    row["tables"] = _extract_doc_tables(doc)
                    if fmt == "json":
                        row["document"] = json.loads(to_json(doc))
                if args.stdout and not args.json:
                    fmt = formats[0] if formats else "md"
                    out_text = (
                        to_text(doc) if fmt == "txt" else to_json(doc) if fmt == "json" else to_markdown(doc)
                    )
                    print(out_text, end="")
                return row

            if args.no_library:
                with tempfile.TemporaryDirectory(prefix="ocrsa_") as tmp:
                    doc = _open_temp_document(
                        Path(tmp), source=f, dpi=reader.engine.render_dpi, pages=page_list
                    )
                    row = _process(doc)
            else:
                doc = open_document(f, dpi=reader.engine.render_dpi, pages=page_list)
                row = _process(doc)

            results.append(row)
            if not args.json and not args.stdout:
                out_note = " -> " + ", ".join(Path(p).name for p in row["outputs"]) if row["outputs"] else ""
                mask_note = f" (masked {row['masked']} items)" if row["masked"] else ""
                fail_note = f" (failed pages: {row['failed_pages']})" if row["failed_pages"] else ""
                print(f"{f.name}: {row['pages']} pages in {row['seconds']}s{out_note}{mask_note}{fail_note}")
    if args.json:
        _emit_json(results)
    return EXIT_OK if all(not r["failed_pages"] for r in results) else EXIT_INVALID_INPUT


def cmd_batch(args) -> int:
    from .config import Config

    formats = _validate_formats(args.formats) if not args.no_save else []
    files = _inputs(args.inputs, glob_pattern=args.glob, recursive=args.recursive)
    if not files:
        raise InvalidInputError("No matching PDF or image files found.")
    page_list = parse_pages(args.pages)

    cfg = Config.load()
    engine_id = resolve_engine_id(args.engine)
    confidence = False if args.fast else cfg.check_marks
    tables = cfg.table_engine if args.tables == "auto" else ("" if args.tables == "none" else args.tables)
    cancel = threading.Event()
    t_batch = time.perf_counter()
    results: list[dict[str, Any]] = []
    all_outputs: list[str] = []

    with _make_reader(engine_id, tables or None, confidence=confidence, cfg=cfg) as reader:
        for idx, f in enumerate(files, start=1):
            t0 = time.perf_counter()
            _log_progress(f"[{idx}/{len(files)}] {f.name}", as_json=args.json)

            try:

                def _run_one(doc, _f=f, _t0=t0):
                    reader.read(doc, cancel=cancel, redo=args.redo)
                    masked = 0
                    if args.redact:
                        from .pii import redact_document

                        doc, masked = redact_document(doc)
                    written: list[Path] = []
                    if not args.no_save:
                        out_dir = Path(args.out) if args.out else _f.parent
                        written = save_all(doc, out_dir, formats)
                    failed = [p.index + 1 for p in doc.pages if p.status != "done"]
                    status = "ok" if not failed else "partial"
                    return {
                        "file": str(_f),
                        "status": status,
                        "engine": engine_id,
                        "pages": len(doc.pages),
                        "failed_pages": failed,
                        "seconds": round(time.perf_counter() - _t0, 2),
                        "outputs": [str(p) for p in written],
                        "masked": masked,
                        "error": "",
                    }

                if args.no_library:
                    with tempfile.TemporaryDirectory(prefix="ocrsa_") as tmp:
                        doc = _open_temp_document(
                            Path(tmp), source=f, dpi=reader.engine.render_dpi, pages=page_list
                        )
                        row = _run_one(doc)
                else:
                    doc = open_document(f, dpi=reader.engine.render_dpi, pages=page_list)
                    row = _run_one(doc)
            except KeyboardInterrupt:
                cancel.set()
                raise
            except Exception as exc:  # noqa: BLE001 - continue remaining files in batch
                row = {
                    "file": str(f),
                    "status": "error",
                    "engine": engine_id,
                    "pages": 0,
                    "failed_pages": [],
                    "seconds": round(time.perf_counter() - t0, 2),
                    "outputs": [],
                    "masked": 0,
                    "error": str(exc),
                }

            all_outputs.extend(row["outputs"])
            results.append(row)
            if not args.json:
                if row["status"] == "ok":
                    out_note = (
                        " -> " + ", ".join(Path(p).name for p in row["outputs"]) if row["outputs"] else ""
                    )
                    mask_note = f" (masked {row['masked']} items)" if row["masked"] else ""
                    print(f"  done ({row['pages']}p, {row['seconds']}s){out_note}{mask_note}")
                else:
                    detail = row["error"] or f"failed pages: {row['failed_pages']}"
                    print(f"  {row['status']}: {detail}")

    succeeded = sum(1 for r in results if r["status"] == "ok")
    failed_count = len(results) - succeeded
    summary = {
        "ok": failed_count == 0,
        "total": len(results),
        "succeeded": succeeded,
        "failed": failed_count,
        "engine": engine_id,
        "seconds": round(time.perf_counter() - t_batch, 2),
        "outputs": all_outputs,
        "results": results,
    }
    if args.json:
        _emit_json(summary)
    else:
        print(
            f"Batch complete: {succeeded}/{len(results)} succeeded in {summary['seconds']}s "
            f"(engine: {engine_id})."
        )
    return EXIT_OK if failed_count == 0 else EXIT_ERROR


def folder_scope(name: str | None) -> set[str] | None:
    """The document folders of a library folder (for --folder), or None for the whole library."""
    if not name:
        return None
    from .folders import Folders
    from .loader import library_dir

    folders = Folders.load()
    if folders.get(name) is None:
        raise InvalidInputError(
            f"No folder {name!r} in the library. Folders: {', '.join(folders.names) or 'none yet'}"
        )
    return {str(d) for d in library_dir().iterdir() if folders.folder_of(d) == name}


def cmd_search(args) -> int:
    from dataclasses import asdict

    from .embed import attach
    from .search import Index

    index = Index.from_library()
    index.scope = folder_scope(args.folder)
    emb = attach(index)  # meaning search too, when its model is downloaded
    try:
        hits = index.search(" ".join(args.query), limit=args.limit)
    finally:
        if emb:
            emb.stop()
    if args.json:
        _emit_json([asdict(h) for h in hits])
    else:
        for h in hits:
            where = f"page {h.page + 1}" + (f" · {h.section}" if h.section else "")
            print(f"{h.score:5.1f}  {h.doc_name} · {where}\n       {h.snippet}")
        if not hits:
            print("Nothing found.")
    return EXIT_OK


def cmd_retrieve(args) -> int:
    manager = ModelManager(idle_seconds=0)
    try:
        data = retrieve_passages_service(
            manager,
            query=" ".join(args.query),
            folder=args.folder,
            k=args.k,
            use_meaning=not args.words_only,
        )
    finally:
        manager.unload_all()
    if args.json:
        _emit_json(data)
    else:
        for p in data["passages"]:
            where = f"{p['doc_name']} · page {p['page']}" + (f" · {p['section']}" if p["section"] else "")
            print(f"[{p['n']}] {where}\n{p['text']}\n")
        if not data["passages"]:
            print("Nothing found.")
    return EXIT_OK


def cmd_ask(args) -> int:
    from .ask import ask, find_models

    if args.models:
        found = [
            {"path": str(p), "size_gb": round(p.stat().st_size / 1e9, 2)} for p in find_models(args.models)
        ]
        if args.json:
            _emit_json({"folder": args.models, "models": found})
        else:
            for item in found:
                print(f"{item['size_gb']:6.1f} GB  {item['path']}")
        return EXIT_OK

    from .search import Index

    index = Index.from_library()
    index.scope = folder_scope(args.folder)
    a = ask(" ".join(args.question), index=index, url=args.llm_url, gguf=args.gguf, k=args.k)
    if args.json:
        _emit_json(
            {
                "question": a.question,
                "answer": a.text,
                "sources": [
                    {
                        "n": n,
                        "document": h.doc_name,
                        "page": h.page + 1,
                        "section": h.section,
                        "text": h.snippet,
                    }
                    for n, h in a.sources
                ],
            }
        )
    else:
        print(a.text + ("\n" if a.sources else ""))
        for n, h in a.sources:
            print(f"[{n}] {h.doc_name}, page {h.page + 1}" + (f", {h.section}" if h.section else ""))
    return EXIT_OK


def cmd_engines(args) -> int:
    data = engines_service()
    if args.json:
        _emit_json(data["engines"])
    else:
        for r in data["engines"]:
            if r.get("custom"):
                mark = f"custom · {r.get('kind', 'api')}" + ("" if r["installed"] else " (missing path/url)")
            else:
                mark = "installed" if r["installed"] else f"not downloaded ({r['download_mb']} MB)"
            tags = ("  [default]" if r["default"] else "") + ("  [recommended]" if r["recommended"] else "")
            label = r.get("display_name") or r["name"]
            print(
                f"{r['id']:22} {label:32} {mark}{tags}  [fit: {r['hardware_fit']}]\n"
                f"{'':22} {r['accuracy']}\n{'':22} {r['license']}"
            )
    return EXIT_OK


def cmd_models_list(args) -> int:
    data = models_list_service()
    if args.json:
        _emit_json(data)
    else:
        print(
            f"Hardware profile: {data['hardware_profile']} | "
            f"active: {data['active_engine']} | recommended: {data['recommended_engine']}"
        )
        print("\nPresets:")
        for p in data["presets"]:
            state = (
                "installed"
                if p["installed"]
                else (f"{p['download_mb']} MB" if p["downloadable"] else "local / OCRSA_MODEL_REPO")
            )
            tags = (" [active]" if p["active"] else "") + (" [recommended]" if p["recommended"] else "")
            label = p.get("display_name") or p["name"]
            print(
                f"  {p['preset']:10} -> {p['engine']:14} {label:30} {state:14} fit={p['hardware_fit']}{tags}\n"
                f"             {p['description']}"
            )
        builtins = [m for m in data["models"] if not m.get("custom")]
        customs = [m for m in data["models"] if m.get("custom")]
        print("\nBuilt-in Engines:")
        for m in builtins:
            state = (
                "installed"
                if m["installed"]
                else (f"{m['download_mb']} MB" if m["downloadable"] else "local / OCRSA_MODEL_REPO")
            )
            tags = (" [active]" if m["active"] else "") + (" [recommended]" if m["recommended"] else "")
            label = m.get("display_name") or m["name"]
            print(f"  {m['id']:22} {label:32} {state:14} fit={m['hardware_fit']}{tags}")
        if customs:
            print("\nCustom Engines (BYO-OCR):")
            for m in customs:
                state = f"custom · {m.get('kind', 'api')}" + ("" if m["installed"] else " (incomplete)")
                tags = " [active]" if m["active"] else ""
                print(f"  {m['id']:22} {m['name']:32} {state:14} fit={m['hardware_fit']}{tags}")
        emb = "installed" if data["embed_model_installed"] else "not downloaded"
        print(f"\nSemantic embeddings: {emb}")
    return EXIT_OK


def cmd_models_install(args) -> int:
    from .models import download_engine

    preset, engine_id = resolve_preset(args.target)
    engine = get_engine(engine_id)
    is_custom = engine_id.startswith("custom:")
    dest = data_dir() / "models" / engine.id
    downloadable = bool(engine.files.repo)

    if args.dry_run:
        payload = {
            "ok": True,
            "dry_run": True,
            "preset": preset,
            "engine": engine.id,
            "name": engine.name,
            "custom": is_custom,
            "installed": engine.installed,
            "already_installed": engine.installed,
            "downloadable": downloadable,
            "download_mb": engine.files.size_mb,
            "dest": str(dest) if not is_custom else "",
            "commercial": engine.commercial,
            "license": engine.license,
        }
        if args.json:
            _emit_json(payload)
        else:
            label = f"{preset} -> {engine.id}" if preset else engine.id
            status = (
                "already installed"
                if engine.installed
                else (
                    f"would download ~{engine.files.size_mb} MB"
                    if downloadable
                    else "not downloadable (local only)"
                )
            )
            print(f"[dry-run] {label} ({engine.name}): {status}" + (f" -> {dest}" if not is_custom else ""))
        return EXIT_OK

    if engine.installed:
        payload = {
            "ok": True,
            "dry_run": False,
            "preset": preset,
            "engine": engine.id,
            "name": engine.name,
            "custom": is_custom,
            "installed": True,
            "already_installed": True,
            "downloadable": downloadable,
            "download_mb": engine.files.size_mb,
            "folder": str(dest) if not is_custom else "",
        }
        if args.json:
            _emit_json(payload)
        else:
            print(f"Already installed: {engine.id}" + (f" ({dest})" if not is_custom else " (custom)"))
        return EXIT_OK

    if is_custom:
        raise InvalidInputError(
            f"Custom engine '{engine.id}' is not downloadable. Update its URL or local GGUF paths."
        )

    if not downloadable:
        extra = (
            " Set OCRSA_MODEL_REPO to the Hugging Face repo ID to enable downloading."
            if engine.id == "surya2_ocrsa"
            else ""
        )
        raise ModelNotInstalledError(
            f"Engine '{engine.id}' ({engine.name}) ships locally and cannot be downloaded yet.{extra}"
        )

    last = [0.0]

    def progress(done: int, total: int) -> None:
        if time.time() - last[0] > 1 or done == total:
            last[0] = time.time()
            msg = f"  {engine.name}: {done / 1e6:,.0f} / {total / 1e6:,.0f} MB"
            if args.json:
                print(msg, file=sys.stderr, flush=True)
            else:
                print(f"\r{msg}", end="", flush=True)

    folder = download_engine(engine, progress)
    payload = {
        "ok": True,
        "dry_run": False,
        "preset": preset,
        "engine": engine.id,
        "name": engine.name,
        "custom": False,
        "installed": True,
        "already_installed": False,
        "downloadable": True,
        "download_mb": engine.files.size_mb,
        "folder": str(folder),
    }
    if args.json:
        _emit_json(payload)
    else:
        print(f"\nInstalled {engine.id}: {folder}")
    return EXIT_OK


def cmd_models_add(args) -> int:
    data = add_custom_model_service(
        name=args.name,
        kind=args.kind,
        url=args.url or "",
        model=args.model or "",
        api_key=args.api_key or "",
        model_path=args.model_path or "",
        mmproj_path=args.mmproj or "",
        prompt=args.prompt or "",
        description=args.description or "",
    )
    if args.json:
        _emit_json(data)
    else:
        state = "ready" if data["installed"] else "registered (check URL or file paths)"
        print(f"Added custom model {data['id']} ({data['name']}, kind={data['kind']}): {state}")
        print(f"Use it with: ocrsa read scan.pdf --engine {data['id']} --json")
    return EXIT_OK


def cmd_models_remove(args) -> int:
    data = remove_custom_model_service(args.engine_id)
    if args.json:
        _emit_json(data)
    else:
        print(f"Removed custom model: {data['id']}")
    return EXIT_OK


def cmd_setup(args) -> int:
    """Ensure llama-server runtime + optional starter model preset in one command."""
    from .models import download_engine
    from .runtime_fetch import ensure_llama_server

    if not args.json:
        print(f"Checking llama-server runtime (backend={args.backend})...")
    runtime = ensure_llama_server(backend=args.backend, dry_run=args.dry_run)

    model_info: dict[str, Any] | None = None
    if args.preset != "none":
        preset, engine_id = resolve_preset(args.preset)
        engine = get_engine(engine_id)
        dest = data_dir() / "models" / engine.id
        downloadable = bool(engine.files.repo)

        if args.dry_run:
            note = ""
            if not engine.installed and not downloadable and engine.id == "surya2_ocrsa":
                note = "Set OCRSA_MODEL_REPO to download the fine-tuned OCRSA weights."
            model_info = {
                "preset": preset,
                "engine": engine.id,
                "name": engine.name,
                "installed": engine.installed,
                "already_installed": engine.installed,
                "downloadable": downloadable,
                "download_mb": engine.files.size_mb,
                "dest": str(dest),
                "downloaded": False,
                "note": note,
            }
        elif engine.installed:
            model_info = {
                "preset": preset,
                "engine": engine.id,
                "name": engine.name,
                "installed": True,
                "already_installed": True,
                "downloadable": downloadable,
                "download_mb": engine.files.size_mb,
                "folder": str(dest),
                "downloaded": False,
            }
        elif not downloadable:
            extra = (
                " Set OCRSA_MODEL_REPO to the Hugging Face repo ID to enable downloading."
                if engine.id == "surya2_ocrsa"
                else ""
            )
            raise ModelNotInstalledError(
                f"Preset '{args.preset}' ({engine.name}) is not downloadable yet.{extra}"
            )
        else:
            last = [0.0]

            def progress(done: int, total: int) -> None:
                if time.time() - last[0] > 1 or done == total:
                    last[0] = time.time()
                    msg = f"  {engine.name}: {done / 1e6:,.0f} / {total / 1e6:,.0f} MB"
                    if args.json:
                        print(msg, file=sys.stderr, flush=True)
                    else:
                        print(f"\r{msg}", end="", flush=True)

            folder = download_engine(engine, progress)
            if not args.json:
                print()
            model_info = {
                "preset": preset,
                "engine": engine.id,
                "name": engine.name,
                "installed": True,
                "already_installed": False,
                "downloadable": True,
                "download_mb": engine.files.size_mb,
                "folder": str(folder),
                "downloaded": True,
            }

    payload: dict[str, Any] = {
        "ok": True,
        "dry_run": bool(args.dry_run),
        "runtime": runtime,
        "preset": args.preset,
        "model": model_info,
    }
    if args.json:
        _emit_json(payload)
    else:
        prefix = "[dry-run] " if args.dry_run else ""
        rt_state = (
            "already installed"
            if runtime.get("installed") and not runtime.get("downloaded")
            else ("would download" if args.dry_run else "downloaded")
        )
        print(f"{prefix}Runtime ({runtime.get('backend')}): {rt_state} -> {runtime.get('path')}")
        if model_info is None:
            print(f"{prefix}Model: skipped (--preset none)")
        else:
            if model_info.get("already_installed"):
                m_state = "already installed"
            elif args.dry_run:
                m_state = (
                    f"would download ~{model_info['download_mb']} MB"
                    if model_info["downloadable"]
                    else f"not downloadable ({model_info.get('note') or 'local only'})"
                )
            else:
                m_state = f"downloaded (~{model_info['download_mb']} MB)"
            print(f"{prefix}Model ({model_info['preset']} -> {model_info['engine']}): {m_state}")
    return EXIT_OK


def cmd_guide(args) -> int:
    """Print the compact, self-contained AI agent workflow cheatsheet."""
    workflows = [
        {
            "intent": "Bootstrap OCRSA on a fresh PC",
            "command": "ocrsa setup --preset fast --json",
            "return_to_user": "Confirm runtime & model installed (use --dry-run to preview).",
        },
        {
            "intent": "Quick answer or summary in chat",
            "command": "ocrsa read scan.pdf --pages 1-3 --fast --no-library --no-save --inline --json",
            "return_to_user": "Answer directly from JSON `markdown`/`text` (no files saved).",
        },
        {
            "intent": "Extract tables / financial report",
            "command": "ocrsa tables statement.pdf -o tables.xlsx --json",
            "return_to_user": "Summarize JSON `tables` and share the generated `.xlsx` file path.",
        },
        {
            "intent": "Editable Arabic Word doc or Searchable PDF",
            "command": "ocrsa export contract.pdf -f docx,pdf -o out --json",
            "return_to_user": "Share the generated `.docx` / `.pdf` file path(s) from `outputs`.",
        },
        {
            "intent": "Sensitive doc with personal data (PII)",
            "command": "ocrsa read id_scan.pdf -f docx,pdf --redact -o out --json",
            "return_to_user": "Share redacted file path(s); report `masked` count. Library copy stays intact.",
        },
        {
            "intent": "Folder of many PDFs + cited Q&A (no chat LLM needed)",
            "command": 'ocrsa batch scans\\ --glob "*.pdf" --fast -f md,json -o out --json  &&  ocrsa retrieve "السؤال" -k 6 --json',
            "return_to_user": "Synthesize your answer from `passages` citing [1], [2] with page numbers.",
        },
        {
            "intent": "Register user's own OCR model (Ollama/LM Studio/GGUF)",
            "command": 'ocrsa models add --name "My VL" --kind api --url http://localhost:11434/v1 --model qwen2.5vl:7b --json',
            "return_to_user": "Run OCR with `--engine custom:my-vl` (remove via `ocrsa models remove custom:my-vl`).",
        },
    ]
    exit_codes = {
        "0": "success",
        "1": "runtime error",
        "2": "invalid input / missing file / bad arguments",
        "3": "required model not installed (run `ocrsa models install fast --json` or `ocrsa setup`)",
    }
    markdown = (
        "# OCRSA Agent Workflow Cheatsheet\n\n"
        "You are already the LLM — never ask the user to install a separate chat model.\n"
        "Always pass `--json` for strict UTF-8 JSON on stdout (progress goes strictly to stderr).\n\n"
        "## Decision Tree\n\n"
        "| What does the user want? | Exact command | What to send back |\n"
        "| --- | --- | --- |\n"
        + "\n".join(
            f"| {w['intent']} | `{w['command'].replace('&&', ';')}` | {w['return_to_user']} |"
            for w in workflows
        )
        + "\n\n## Export Formats (`-f`, comma-separated)\n"
        "`md` (Markdown), `txt` (Plain text), `json` (Blocks/boxes/confidence), "
        "`docx` (Editable RTL Word), `xlsx` (Excel tables w/ real numbers), "
        "`html` (RTL HTML), `pdf` (Searchable PDF w/ shaped Arabic text layer).\n\n"
        "## Privacy Redaction (`--redact`)\n"
        "Works on `read`, `batch`, and `export`. Masks Saudi IDs, phone numbers, IBANs, "
        "credit cards, and emails in outputs only.\n\n"
        "## Models & BYO-OCR\n"
        "- `fast` -> `ATHR-OCR-v1` (Q4/Q8, laptops & CPU)\n"
        "- `accurate` -> `Nuqta 4B` (Q4/Q8, contracts & complex tables)\n"
        "- `ocrsa` (alias `charts`) -> `OCRSA` chart-to-table specialist\n"
        "- Custom API/GGUF -> `ocrsa models add ...` / `ocrsa models remove <id>`\n\n"
        "## Exit Codes\n"
        "`0` ok | `1` runtime error | `2` invalid input / missing file | `3` model not installed\n\n"
        "Note: `ocrsa ask` is strictly optional (only if the user configured their own chat LLM).\n"
    )
    if args.json:
        _emit_json(
            {
                "ok": True,
                "workflows": workflows,
                "export_formats": FORMATS,
                "redact_commands": ["read", "batch", "export"],
                "presets": {"fast": "ATHR-OCR-v1", "accurate": "Nuqta 4B", "ocrsa": "surya2_ocrsa"},
                "exit_codes": exit_codes,
                "markdown": markdown,
            }
        )
    else:
        print(markdown, end="")
    return EXIT_OK


def cmd_doctor(args) -> int:
    data = system_info_service()
    if args.json:
        _emit_json(data)
    else:
        hw = data["hardware"]
        gpu = f"{hw['gpu_name']} ({hw['vram_gb']:.1f} GB)" if hw["gpu_name"] else "none"
        print(f"OCRSA {data['version']}")
        print(f"Hardware:    {hw['profile']} | {hw['ram_gb']} GB RAM | {hw['cpu_cores']} cores | GPU: {gpu}")
        print(f"Runtime:     {data['llama_backend']} ({data['llama_server']})")
        print(f"Installed:   {', '.join(data['installed_engines']) or 'none'}")
        print(f"Recommended: {data['recommended_engine']}")
        print(f"Embeddings:  {'installed' if data['embed_model_installed'] else 'not downloaded'}")
        print(f"Data dir:    {data['data_dir']}")
    return EXIT_OK


def cmd_status(args) -> int:
    from .client import DaemonClient, discover_daemon

    url = discover_daemon(timeout=0.5)
    sys_info = system_info_service()
    daemon_health: dict[str, Any] | None = None
    if url:
        try:
            client = DaemonClient(url, timeout=2.0)
            daemon_health = client.get("/health")
        except OcrsaError:
            url = None
    payload: dict[str, Any] = {
        "ok": True,
        "daemon_running": bool(url and daemon_health),
        "daemon_url": url or "",
        "loaded_ocr_engine": daemon_health.get("loaded_ocr_engine") if daemon_health else None,
        "loaded_embedder": bool(daemon_health.get("loaded_embedder")) if daemon_health else False,
        "idle_seconds": daemon_health.get("idle_seconds") if daemon_health else None,
        "hardware_profile": sys_info["hardware"]["profile"],
        "llama_backend": sys_info["llama_backend"],
        "installed_engines": sys_info["installed_engines"],
        "recommended_engine": sys_info["recommended_engine"],
    }
    if args.json:
        _emit_json(payload)
    else:
        if payload["daemon_running"]:
            print(f"Daemon:      running at {payload['daemon_url']}")
            print(f"Loaded OCR:  {payload['loaded_ocr_engine'] or 'none (idle)'}")
            print(f"Embedder:    {'loaded' if payload['loaded_embedder'] else 'not loaded'}")
        else:
            print("Daemon:      not running")
        print(f"Hardware:    {payload['hardware_profile']} ({payload['llama_backend']})")
        print(f"Installed:   {', '.join(payload['installed_engines']) or 'none'}")
        print(f"Recommended: {payload['recommended_engine']}")
    return EXIT_OK


def cmd_unload(args) -> int:
    from .client import DaemonClient, discover_daemon

    url = discover_daemon(timeout=0.5)
    if not url:
        payload = {
            "ok": True,
            "daemon_running": False,
            "daemon_url": "",
            "unloaded_ocr": False,
            "unloaded_embedder": False,
            "message": "No running OCRSA daemon found; nothing to unload.",
        }
    else:
        res = DaemonClient(url, timeout=10.0).post("/v1/unload", {})
        payload = {
            "ok": True,
            "daemon_running": True,
            "daemon_url": url,
            "unloaded_ocr": bool(res.get("unloaded_ocr")),
            "unloaded_embedder": bool(res.get("unloaded_embedder")),
            "message": "Unloaded warm models from daemon."
            if (res.get("unloaded_ocr") or res.get("unloaded_embedder"))
            else "Daemon was already idle (no models loaded).",
        }
    if args.json:
        _emit_json(payload)
    else:
        print(payload["message"])
    return EXIT_OK


def cmd_agent_setup(args) -> int:
    cmd, mcp_args = mcp_command()
    mcp_config = {"mcpServers": {"ocrsa": {"command": cmd, "args": mcp_args}}}
    skill_path = PROJECT_DIR / "agent" / "SKILL.md"
    target = args.target

    hints = {
        "mcp": "Paste into any stdio MCP client configuration.",
        "claude": "Add to %APPDATA%\\Claude\\claude_desktop_config.json (or ~/.claude.json for Claude Code).",
        "cursor": "Add to .cursor/mcp.json in your workspace or ~/.cursor/mcp.json globally.",
        "hermes": "Add under mcpServers in your Hermes config (or point Hermes at agent/SKILL.md).",
        "antigravity": "Add under mcpServers in your Antigravity MCP config.",
        "skill": "Point your shell-capable AI agent at this SKILL.md playbook.",
        "cli": "Use the OCRSA CLI directly with --json; no MCP setup or separate chat LLM required.",
    }
    cli_commands = [
        {
            "command": "ocrsa setup --preset fast --json",
            "purpose": "Bootstrap llama-server runtime + starter model in one command.",
        },
        {"command": "ocrsa guide", "purpose": "Print the compact agent workflow decision tree."},
        {"command": "ocrsa doctor --json", "purpose": "Detect hardware, backend, and installed models."},
        {
            "command": "ocrsa models list --json",
            "purpose": "List presets (fast/accurate/ocrsa), built-in & custom engines.",
        },
        {
            "command": "ocrsa models install fast --json",
            "purpose": "Install the best fast model for this PC.",
        },
        {
            "command": 'ocrsa models add --name "My VL" --kind api --url http://localhost:11434/v1 --model qwen2.5vl:7b --json',
            "purpose": "Register a user's own Vision API or local GGUF OCR model.",
        },
        {
            "command": "ocrsa read scan.pdf --no-library --no-save --fast --inline --json",
            "purpose": "Ephemeral single-file OCR returning Markdown, text, and tables JSON.",
        },
        {
            "command": 'ocrsa batch scans\\ --glob "*.pdf" --fast -f md,json -o out --json',
            "purpose": "Batch-OCR a folder or list of files using one warm model.",
        },
        {
            "command": "ocrsa tables scan.pdf -o tables.xlsx --json",
            "purpose": "Extract structured tables JSON (and optional Excel/CSV).",
        },
        {
            "command": "ocrsa export scan.pdf -f docx,pdf --redact -o out --json",
            "purpose": "Export editable Word / searchable PDF (optional PII masking).",
        },
        {
            "command": 'ocrsa retrieve "ما مدة العقد؟" --json',
            "purpose": "Retrieve cited passages so the agent answers directly.",
        },
        {"command": "ocrsa status --json", "purpose": "Check daemon state and loaded models."},
        {"command": "ocrsa unload --json", "purpose": "Unload warm daemon models to free RAM/VRAM."},
    ]
    exit_codes = {
        "0": "success",
        "1": "runtime error",
        "2": "invalid input / missing file / bad arguments",
        "3": "required model not installed",
    }

    payload: dict[str, Any] = {
        "ok": True,
        "target": target,
        "python": cmd,
        "command": cmd,
        "args": mcp_args,
        "skill_path": str(skill_path),
        "skill_exists": skill_path.is_file(),
        "config_hint": hints[target],
        "mcp_config": mcp_config,
        "cli_commands": cli_commands,
        "exit_codes": exit_codes,
    }
    if args.json:
        _emit_json(payload)
    elif target == "skill":
        print(f"Skill playbook: {skill_path} ({'found' if skill_path.is_file() else 'missing'})")
        print(hints[target])
    elif target == "cli":
        print(f"OCRSA Agent CLI ({hints[target]})\n")
        for item in cli_commands:
            print(f"  {item['command']}\n    {item['purpose']}")
        print("\nExit codes: " + ", ".join(f"{k}={v}" for k, v in exit_codes.items()))
    else:
        print(json.dumps(mcp_config, ensure_ascii=False, indent=2))
        print(f"\n# {hints[target]}", file=sys.stderr)
    return EXIT_OK


def cmd_list(args) -> int:
    data = list_library_service(folder=args.folder)
    if args.json:
        _emit_json(data)
    else:
        for d in data["documents"]:
            fld = f"[{d['folder']}] " if d["folder"] else ""
            print(f"{d['doc_id']:36} {fld}{d['name']} ({d['pages_done']}/{d['pages']} pages)")
        if not data["documents"]:
            print("Library is empty.")
    return EXIT_OK


def cmd_show(args) -> int:
    data = get_document_service(args.doc, pages=args.pages, output_format=args.format)
    if args.json:
        _emit_json(data)
    else:
        print(data["content"], end="" if data["content"].endswith("\n") else "\n")
    return EXIT_OK


def cmd_tables(args) -> int:
    manager = ModelManager(idle_seconds=0)
    try:
        p = Path(args.target)
        if p.is_file():
            data = extract_tables_service(
                manager, path=p, pages=args.pages, engine=args.engine, out_path=args.out
            )
        else:
            if p.suffix.lower() in SUPPORTED or any(sep in args.target for sep in ("/", "\\")):
                raise InvalidInputError(f"File not found: {args.target}")
            try:
                data = extract_tables_service(
                    manager, doc_id=args.target, pages=args.pages, out_path=args.out
                )
            except OcrsaError as err:
                code, _ = _classify_ocrsa_error(err, engine_hint=args.engine)
                if code == EXIT_MODEL_MISSING:
                    raise ModelNotInstalledError(str(err)) from err
                raise
    finally:
        manager.unload_all()
    if args.json:
        _emit_json(data)
    else:
        print(f"{data['source']}: {data['table_count']} table(s)")
        for t in data["tables"]:
            print(f"  page {t['page']} table {t['table_index']}: {t['rows_count']}x{t['cols_count']}")
        if data["saved_to"]:
            print(f"Saved: {data['saved_to']}")
    return EXIT_OK


def cmd_export(args) -> int:
    data = export_document_service(args.doc, args.formats, args.out, redact=args.redact)
    if args.json:
        _emit_json(data)
    else:
        print(f"Exported {data['name']}: " + ", ".join(Path(p).name for p in data["outputs"]))
    return EXIT_OK


def cmd_serve(args) -> int:
    from .daemon import run_daemon

    host = "0.0.0.0" if getattr(args, "lan", False) else args.host
    return run_daemon(
        host=host,
        port=args.port,
        idle_minutes=args.idle_minutes,
        token=args.token,
        open_browser=False,
    )


def cmd_web(args) -> int:
    from .daemon import run_daemon

    host = "0.0.0.0" if args.lan else args.host
    return run_daemon(
        host=host,
        port=args.port,
        idle_minutes=args.idle_minutes,
        token=args.token,
        open_browser=not args.no_browser,
    )


def cmd_mcp(args) -> int:
    from .mcp_server import run_mcp

    return run_mcp(idle_minutes=args.idle_minutes)


def cmd_download(args) -> int:
    from .models import download_engine

    _, engine_id = resolve_preset(args.engine)
    engine = get_engine(engine_id)
    last = [0.0]

    def progress(done: int, total: int) -> None:
        if time.time() - last[0] > 1 or done == total:
            last[0] = time.time()
            msg = f"  {engine.name}: {done / 1e6:,.0f} / {total / 1e6:,.0f} MB"
            if args.json:
                print(msg, file=sys.stderr, flush=True)
            else:
                print(f"\r{msg}", end="", flush=True)

    folder = download_engine(engine, progress)
    if args.json:
        _emit_json({"ok": True, "engine": engine.id, "folder": str(folder)})
    else:
        print(f"\nDone: {folder}")
    return EXIT_OK


class _JsonArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that emits clean JSON error output (exit 2) when --json is passed."""

    def __init__(self, *args, json_mode: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self._json_mode = json_mode

    def error(self, message: str):
        if self._json_mode:
            _emit_json(
                {
                    "ok": False,
                    "error": message,
                    "code": "invalid_input",
                    "exit_code": EXIT_INVALID_INPUT,
                }
            )
            print(f"Error: {message}", file=sys.stderr)
            raise SystemExit(EXIT_INVALID_INPUT)
        super().error(message)


def _build_parser(json_mode: bool = False) -> _JsonArgumentParser:
    fmt = argparse.RawDescriptionHelpFormatter
    fmt_list = ", ".join(FORMATS)
    exit_footer = (
        "JSON contract: --json guarantees strict UTF-8 JSON on stdout (progress/warnings go to stderr).\n"
        "Exit codes: 0 ok | 1 runtime error | 2 invalid input / missing file | 3 model not installed."
    )
    ap = _JsonArgumentParser(
        prog="ocrsa",
        description=__doc__,
        formatter_class=fmt,
        json_mode=json_mode,
    )
    sub = ap.add_subparsers(dest="command", required=True)

    r = sub.add_parser(
        "read",
        help="OCR PDFs/images -> Markdown, Word, Excel, searchable PDF, JSON, HTML, or TXT",
        formatter_class=fmt,
        description=(
            "Read one or more PDF/image files (or directories) with a local or custom OCR engine.\n"
            f"Export formats (-f): {fmt_list}.\n"
            "Use --redact to mask IDs, phones, IBANs, cards, and emails in outputs only."
        ),
        epilog=(
            "Examples:\n"
            "  ocrsa read scan.pdf --pages 1-3 --fast --no-library --no-save --inline --json\n"
            "  ocrsa read contract.pdf -f docx,xlsx,pdf -o out --json\n"
            "  ocrsa read id_scan.pdf -f md,pdf --redact -o out --json\n"
            "  ocrsa read scan.pdf --engine custom:my-ollama --json\n\n"
            f"{exit_footer}"
        ),
    )
    r.add_argument("inputs", nargs="+", help="PDF/image files or folders")
    r.add_argument("-f", "--formats", default="md", help=f"comma-separated: {fmt_list} (default: md)")
    r.add_argument("-o", "--out", help="output folder (default: next to each input)")
    r.add_argument(
        "--engine",
        default="auto",
        help="auto, preset (fast|accurate|ocrsa|charts), built-in id, or custom:<id>",
    )
    r.add_argument("--pages", help="1-based pages to read, e.g. 1-3,7 (default: all)")
    r.add_argument(
        "--tables",
        default="auto",
        help="re-read pages with a table using this engine (auto = Settings, none = disable)",
    )
    r.add_argument("--redo", action="store_true", help="read pages again even if already read")
    r.add_argument(
        "--redact",
        action="store_true",
        help="mask personal data (IDs, phones, IBANs, cards, e-mails) in outputs only",
    )
    r.add_argument("--fast", action="store_true", help="skip per-token confidence scores (25-45%% faster)")
    r.add_argument("--no-save", action="store_true", help="do not write output files to disk")
    r.add_argument("--no-library", action="store_true", help="read ephemerally without adding to library")
    r.add_argument("--stdout", action="store_true", help="print extracted text/markdown to stdout")
    r.add_argument("--inline", action="store_true", help="include extracted text/tables inside --json output")
    r.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    r.set_defaults(func=cmd_read)

    bt = sub.add_parser(
        "batch",
        help="batch-OCR multiple PDFs/images or folders using one warm model",
        formatter_class=fmt,
        description=(
            "Process many PDFs/images or whole directories efficiently with a single warm OCR engine.\n"
            f"Export formats (-f): {fmt_list}.\n"
            "Per-file failures do not abort the batch; check `results` in JSON output."
        ),
        epilog=(
            "Examples:\n"
            '  ocrsa batch scans\\ --glob "*.pdf" --fast -f md,json -o out --json\n'
            "  ocrsa batch archive\\ --recursive --redact -f docx,xlsx -o out --json\n\n"
            f"{exit_footer}"
        ),
    )
    bt.add_argument("inputs", nargs="+", help="files or folders")
    bt.add_argument("--glob", default=None, help="optional filename glob filter, e.g. '*.pdf'")
    bt.add_argument("--recursive", action="store_true", help="recurse into subdirectories")
    bt.add_argument("-f", "--formats", default="md", help=f"comma-separated: {fmt_list} (default: md)")
    bt.add_argument("-o", "--out", help="output folder (default: next to each input)")
    bt.add_argument(
        "--engine",
        default="auto",
        help="auto, preset (fast|accurate|ocrsa|charts), built-in id, or custom:<id>",
    )
    bt.add_argument("--pages", help="1-based pages to read per file, e.g. 1-3,7 (default: all)")
    bt.add_argument(
        "--tables",
        default="auto",
        help="re-read pages with a table using this engine (auto = Settings, none = disable)",
    )
    bt.add_argument("--redo", action="store_true", help="read pages again even if already read")
    bt.add_argument(
        "--redact",
        action="store_true",
        help="mask personal data (IDs, phones, IBANs, cards, e-mails) in outputs only",
    )
    bt.add_argument("--fast", action="store_true", help="skip per-token confidence scores (25-45%% faster)")
    bt.add_argument("--no-save", action="store_true", help="do not write output files to disk")
    bt.add_argument("--no-library", action="store_true", help="read ephemerally without adding to library")
    bt.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON summary on stdout")
    bt.set_defaults(func=cmd_batch)

    s = sub.add_parser(
        "search",
        help="search every read document in the local library (Arabic-aware hybrid)",
        formatter_class=fmt,
        description=(
            "Hybrid BM25 + semantic search across all OCR'd documents in the local library.\n"
            "Ignores Arabic diacritics, hamza variants, ta-marbuta, and `ال`."
        ),
        epilog=(
            "Examples:\n"
            '  ocrsa search "غرامة التأخير" --json\n'
            '  ocrsa search "invoice total" --folder Finance --limit 5 --json\n\n'
            f"{exit_footer}"
        ),
    )
    s.add_argument("query", nargs="+", help="Arabic or English search query")
    s.add_argument("--limit", type=int, default=10, help="max results (default: 10)")
    s.add_argument("--folder", help="scope to a library folder (e.g. HR)")
    s.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    s.set_defaults(func=cmd_search)

    rt = sub.add_parser(
        "retrieve",
        help="retrieve expanded cited passages [1], [2]... for AI agents (no chat LLM needed)",
        formatter_class=fmt,
        description=(
            "Pull expanded, citation-numbered passages from the local library so an AI agent\n"
            "can answer questions directly using its own LLM without configuring a separate chat model."
        ),
        epilog=(
            "Examples:\n"
            '  ocrsa retrieve "ما مدة العقد؟" -k 6 --json\n'
            '  ocrsa retrieve "payment terms" --words-only --folder Legal --json\n\n'
            f"{exit_footer}"
        ),
    )
    rt.add_argument("query", nargs="+", help="question or topic")
    rt.add_argument("-k", type=int, default=6, help="number of passages to return (default: 6)")
    rt.add_argument("--folder", help="scope to a library folder")
    rt.add_argument("--words-only", action="store_true", help="skip semantic embedding search")
    rt.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    rt.set_defaults(func=cmd_retrieve)

    q = sub.add_parser(
        "ask",
        help="optional Q&A using a user-configured local/external chat LLM",
        formatter_class=fmt,
        description=(
            "Strictly optional: answers a question using YOUR own OpenAI-compatible server\n"
            "(Ollama, LM Studio, API) or a local chat .gguf file. AI agents should prefer `retrieve`."
        ),
        epilog=(
            "Examples:\n"
            '  ocrsa ask "ما مدة العقد؟" --llm-url http://localhost:1234/v1 --json\n'
            "  ocrsa ask --models C:\\models --json\n\n"
            f"{exit_footer}"
        ),
    )
    q.add_argument("question", nargs="*")
    q.add_argument("--llm-url", help="OpenAI-compatible server, e.g. http://localhost:1234/v1 (LM Studio)")
    q.add_argument("--gguf", help="or a chat .gguf file to run with llama-server")
    q.add_argument("-k", type=int, help="passages given to the model (default: Settings, 6)")
    q.add_argument("--folder", help="only the documents in this library folder (e.g. HR)")
    q.add_argument("--models", metavar="FOLDER", help="just list the chat .gguf files found in FOLDER")
    q.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    q.set_defaults(func=cmd_ask)

    md = sub.add_parser(
        "models",
        help="list, install, add, or remove OCR models (built-in + custom BYO-OCR)",
        formatter_class=fmt,
        description=(
            "Manage OCR presets (`fast`, `accurate`, `ocrsa`/`charts`), built-in models\n"
            "(Nuqta 4B, ATHR-OCR-v1, OCRSA, Surya 2, dots.mocr), and custom BYO-OCR models."
        ),
        epilog=(
            "Examples:\n"
            "  ocrsa models list --json\n"
            "  ocrsa models install fast --dry-run --json\n"
            '  ocrsa models add --name "Ollama Qwen2.5-VL" --kind api --url http://localhost:11434/v1 --model qwen2.5vl:7b --json\n'
            "  ocrsa models remove custom:ollama-qwen2-5-vl --json\n\n"
            f"{exit_footer}"
        ),
    )
    md_sub = md.add_subparsers(dest="models_command", required=True)
    md_ls = md_sub.add_parser(
        "list",
        help="list presets, built-in & custom engines, install status, and hardware fit",
        formatter_class=fmt,
        epilog=f"Example: ocrsa models list --json\n\n{exit_footer}",
    )
    md_ls.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    md_ls.set_defaults(func=cmd_models_list)

    md_in = md_sub.add_parser(
        "install",
        help="download a preset (fast|accurate|ocrsa|charts) or built-in engine id",
        formatter_class=fmt,
        description=(
            "Resolve a preset for this PC's hardware (or use an explicit engine id) and download\n"
            "its weights from Hugging Face on demand."
        ),
        epilog=(
            "Examples:\n"
            "  ocrsa models install fast --dry-run --json\n"
            "  ocrsa models install accurate --json\n\n"
            f"{exit_footer}"
        ),
    )
    md_in.add_argument("target", help="fast, accurate, ocrsa, charts, or an engine id (e.g. athr08b_q4)")
    md_in.add_argument("--dry-run", action="store_true", help="resolve target without downloading")
    md_in.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    md_in.set_defaults(func=cmd_models_install)

    md_add = md_sub.add_parser(
        "add",
        help="register a custom BYO-OCR model (Ollama / LM Studio / API or local GGUF)",
        formatter_class=fmt,
        description=(
            "Add your own vision OCR model so it appears in Settings and works with `--engine custom:<slug>`.\n"
            "Supports OpenAI-compatible multimodal APIs (`--kind api`) or local GGUF + mmproj (`--kind gguf`)."
        ),
        epilog=(
            "Examples:\n"
            '  ocrsa models add --name "Ollama Qwen2.5-VL" --kind api --url http://localhost:11434/v1 --model qwen2.5vl:7b --json\n'
            '  ocrsa models add --name "My Local VL" --kind gguf --model-path C:\\m\\vl.gguf --mmproj C:\\m\\mmproj.gguf --json\n\n'
            f"{exit_footer}"
        ),
    )
    md_add.add_argument("--name", required=True, help="display name for the custom model")
    md_add.add_argument("--kind", required=True, choices=["api", "gguf"], help="api or gguf")
    md_add.add_argument(
        "--url", help="API base URL (required for --kind api), e.g. http://localhost:11434/v1"
    )
    md_add.add_argument("--model", help="remote model ID (for --kind api), e.g. qwen2.5vl:7b")
    md_add.add_argument("--api-key", help="optional API bearer token")
    md_add.add_argument("--model-path", help="path to local .gguf model (required for --kind gguf)")
    md_add.add_argument(
        "--mmproj", help="path to local vision projector mmproj .gguf (required for --kind gguf)"
    )
    md_add.add_argument("--prompt", help="optional custom OCR prompt")
    md_add.add_argument("--description", help="optional short description")
    md_add.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    md_add.set_defaults(func=cmd_models_add)

    md_rm = md_sub.add_parser(
        "remove",
        help="remove a registered custom OCR model (custom:*)",
        formatter_class=fmt,
        epilog=f"Example: ocrsa models remove custom:ollama-qwen2-5-vl --json\n\n{exit_footer}",
    )
    md_rm.add_argument("engine_id", help="custom engine id to remove, e.g. custom:my-vl")
    md_rm.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    md_rm.set_defaults(func=cmd_models_remove)

    sp = sub.add_parser(
        "setup",
        help="one-command bootstrap: fetch llama-server runtime + starter OCR model",
        formatter_class=fmt,
        description=(
            "Ensures `llama-server` (~30 MB Vulkan/CPU or CUDA) is installed for this PC\n"
            "and optionally downloads a starter OCR model preset from Hugging Face."
        ),
        epilog=(
            "Examples:\n"
            "  ocrsa setup --dry-run --json\n"
            "  ocrsa setup --preset fast --backend auto --json\n"
            "  ocrsa setup --preset accurate --backend vulkan --json\n"
            "  ocrsa setup --preset none --json                # runtime only\n\n"
            f"{exit_footer}"
        ),
    )
    sp.add_argument(
        "--preset",
        default="fast",
        choices=["fast", "accurate", "ocrsa", "none"],
        help="starter model preset to install (default: fast; use 'none' for runtime only)",
    )
    sp.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "cuda", "vulkan", "cpu"],
        help="llama-server runtime backend (default: auto)",
    )
    sp.add_argument(
        "--dry-run", action="store_true", help="inspect what would be downloaded without downloading"
    )
    sp.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    sp.set_defaults(func=cmd_setup)

    gd = sub.add_parser(
        "guide",
        help="print the complete compact AI agent workflow cheatsheet",
        formatter_class=fmt,
        description=(
            "Prints the self-contained decision tree for AI agents: which command to run,\n"
            "which export format to return to the user, how to redact PII, and exit codes."
        ),
        epilog=f"Examples:\n  ocrsa guide\n  ocrsa guide --json\n\n{exit_footer}",
    )
    gd.add_argument("--json", action="store_true", help="emit structured JSON cheatsheet on stdout")
    gd.set_defaults(func=cmd_guide)

    e = sub.add_parser(
        "engines",
        help="list built-in and custom OCR engines with real names and hardware fit",
        formatter_class=fmt,
        epilog=f"Example: ocrsa engines --json\n\n{exit_footer}",
    )
    e.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    e.set_defaults(func=cmd_engines)

    dr = sub.add_parser(
        "doctor",
        help="show hardware profile, runtime backend, and installed models",
        formatter_class=fmt,
        epilog=f"Example: ocrsa doctor --json\n\n{exit_footer}",
    )
    dr.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    dr.set_defaults(func=cmd_doctor)

    st = sub.add_parser(
        "status",
        help="check running daemon and loaded warm models",
        formatter_class=fmt,
        epilog=f"Example: ocrsa status --json\n\n{exit_footer}",
    )
    st.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    st.set_defaults(func=cmd_status)

    ul = sub.add_parser(
        "unload",
        help="unload warm models from running daemon to free RAM/VRAM",
        formatter_class=fmt,
        epilog=f"Example: ocrsa unload --json\n\n{exit_footer}",
    )
    ul.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    ul.set_defaults(func=cmd_unload)

    ag = sub.add_parser(
        "agent-setup",
        help="print ready-to-paste MCP config, skill path, or CLI reference",
        formatter_class=fmt,
        description="Emits exact stdio MCP configuration (always using python.exe, never pythonw.exe).",
        epilog=(
            "Examples:\n"
            "  ocrsa agent-setup --target mcp\n"
            "  ocrsa agent-setup --target claude --json\n"
            "  ocrsa agent-setup --target cli --json\n\n"
            f"{exit_footer}"
        ),
    )
    ag.add_argument(
        "--target",
        default="mcp",
        choices=["mcp", "claude", "cursor", "hermes", "antigravity", "skill", "cli"],
        help="output target (default: mcp)",
    )
    ag.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    ag.set_defaults(func=cmd_agent_setup)

    ls = sub.add_parser(
        "list",
        help="list documents and folders in the local library",
        formatter_class=fmt,
        epilog=f"Example: ocrsa list --json\n\n{exit_footer}",
    )
    ls.add_argument("--folder", help="filter by library folder")
    ls.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    ls.set_defaults(func=cmd_list)

    sh = sub.add_parser(
        "show",
        help="print extracted content of an already-read library document",
        formatter_class=fmt,
        epilog=f"Example: ocrsa show contract.pdf --pages 1-2 -f md --json\n\n{exit_footer}",
    )
    sh.add_argument("doc", help="document id (folder name) or filename")
    sh.add_argument("--pages", help="1-based pages to show, e.g. 1-3,7")
    sh.add_argument("-f", "--format", default="md", choices=["md", "markdown", "txt", "text", "json"])
    sh.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    sh.set_defaults(func=cmd_show)

    tb = sub.add_parser(
        "tables",
        help="extract structured tables (columns + rows JSON, optional .xlsx/.csv/.json)",
        formatter_class=fmt,
        description=(
            "Extract tables from a PDF/image file (ephemeral OCR) or an already-read library document.\n"
            "Returns clean columns/rows JSON and can optionally save real-number RTL .xlsx, .csv, or .json."
        ),
        epilog=(
            "Examples:\n"
            "  ocrsa tables statement.pdf --json\n"
            "  ocrsa tables statement.pdf -o tables.xlsx --json\n"
            "  ocrsa tables contract.pdf --pages 2-4 -o out.csv --json\n\n"
            f"{exit_footer}"
        ),
    )
    tb.add_argument("target", help="file path or library document id/name")
    tb.add_argument("--pages", help="1-based pages to inspect, e.g. 1-3")
    tb.add_argument(
        "--engine",
        default="auto",
        help="auto, preset (fast|accurate|ocrsa|charts), built-in id, or custom:<id>",
    )
    tb.add_argument("-o", "--out", help="optional output file (.xlsx, .csv, or .json)")
    tb.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    tb.set_defaults(func=cmd_tables)

    ex = sub.add_parser(
        "export",
        help="export a library document to md, txt, json, docx, xlsx, html, or searchable pdf",
        formatter_class=fmt,
        description=(
            "Export an already-read library document without re-running OCR.\n"
            f"Supported formats (-f, comma-separated): {fmt_list}.\n"
            "Use --redact to mask IDs, phones, IBANs, cards, and emails in exported files only."
        ),
        epilog=(
            "Examples:\n"
            "  ocrsa export contract.pdf -f docx,xlsx,pdf -o out --json\n"
            "  ocrsa export id_scan.pdf -f pdf,md --redact -o out --json\n\n"
            f"{exit_footer}"
        ),
    )
    ex.add_argument("doc", help="document id (folder name) or filename")
    ex.add_argument("-f", "--formats", required=True, help=f"comma-separated: {fmt_list}")
    ex.add_argument("-o", "--out", required=True, help="output directory")
    ex.add_argument(
        "--redact",
        action="store_true",
        help="mask personal data (IDs, phones, IBANs, cards, e-mails) in exported files only",
    )
    ex.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    ex.set_defaults(func=cmd_export)

    sv = sub.add_parser(
        "serve",
        help="start warm local HTTP daemon & REST API (auto-unloads idle models)",
        formatter_class=fmt,
        epilog=(
            "Examples:\n"
            "  ocrsa serve --port 8765 --idle-minutes 5\n"
            "  ocrsa serve --lan --port 8765 --token secret\n\n"
            "Set OCRSA_DAEMON_URL=http://127.0.0.1:8765 so `ocrsa mcp` reuses the warm daemon."
        ),
    )
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--lan", action="store_true", help="bind 0.0.0.0 for office LAN sharing")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--idle-minutes", type=float, default=5.0)
    sv.add_argument("--token", default="")
    sv.set_defaults(func=cmd_serve)

    wb = sub.add_parser(
        "web",
        help="launch the local Web Studio in your browser (optional --lan sharing)",
        formatter_class=fmt,
        epilog=(
            "Examples:\n  ocrsa web\n  ocrsa web --lan --port 8765\n  ocrsa web --no-browser --port 8765"
        ),
    )
    wb.add_argument("--host", default="127.0.0.1")
    wb.add_argument("--lan", action="store_true", help="share across your office LAN (binds 0.0.0.0)")
    wb.add_argument("--port", type=int, default=8765)
    wb.add_argument("--idle-minutes", type=float, default=5.0)
    wb.add_argument("--token", default="")
    wb.add_argument("--no-browser", action="store_true")
    wb.set_defaults(func=cmd_web)

    mc = sub.add_parser(
        "mcp",
        help="start stdio MCP server (13 tools) for Claude, Cursor, Hermes & Antigravity",
        formatter_class=fmt,
        description=(
            "Newline-delimited JSON-RPC 2.0 MCP server over stdio.\n"
            "Tools: ocr_document, extract_tables, search_documents, retrieve_passages, ask_documents,\n"
            "list_documents, get_document, export_document, list_engines, list_models,\n"
            "add_custom_model, system_info, unload_models."
        ),
        epilog=(
            "Example:\n"
            "  ocrsa agent-setup --target mcp        # print ready-to-paste config\n"
            "  ocrsa mcp --idle-minutes 5"
        ),
    )
    mc.add_argument("--idle-minutes", type=float, default=5.0)
    mc.set_defaults(func=cmd_mcp)

    d = sub.add_parser(
        "download",
        help="download an engine's model files (or preset)",
        formatter_class=fmt,
        epilog=f"Example: ocrsa download fast --json\n\n{exit_footer}",
    )
    d.add_argument("engine", help="preset (fast|accurate|ocrsa|charts) or built-in engine id")
    d.add_argument("--json", action="store_true", help="emit strict UTF-8 JSON on stdout")
    d.set_defaults(func=cmd_download)

    return ap


def main(argv: list[str] | None = None) -> int:
    global _JSON_STREAM

    _reconfigure_utf8()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    json_flag = "--json" in raw_argv

    real_stdout = sys.stdout
    _JSON_STREAM = real_stdout if json_flag else None
    try:
        ap = _build_parser(json_mode=json_flag)
        args = ap.parse_args(raw_argv)
        is_json = bool(getattr(args, "json", False))
        if is_json:
            _JSON_STREAM = real_stdout
            with contextlib.redirect_stdout(sys.stderr):
                return args.func(args)
        return args.func(args)
    except OcrsaError as err:
        code, hint = _classify_ocrsa_error(err)
        if json_flag:
            payload: dict[str, Any] = {
                "ok": False,
                "error": str(err),
                "code": _err_code_label(code),
                "exit_code": code,
            }
            if hint:
                payload["hint"] = hint
            _emit_json(payload)
        print(f"Error: {err}", file=sys.stderr)
        return code
    except KeyboardInterrupt:
        if json_flag:
            _emit_json(
                {
                    "ok": False,
                    "error": "Interrupted by user.",
                    "code": "interrupted",
                    "exit_code": 130,
                }
            )
        print(
            "\nStopped. Pages read so far are saved; run the same command again to continue.", file=sys.stderr
        )
        return 130
    finally:
        _JSON_STREAM = None


if __name__ == "__main__":
    sys.exit(main())
