"""Pure-stdlib Model Context Protocol (MCP) server over stdio (newline-delimited JSON-RPC 2.0).

Run:
    ocrsa mcp [--idle-minutes 5]

Logs strictly to stderr so stdout only ever carries valid JSON-RPC frames.
Backed by a warm `ModelManager` (or forwards to a running OCRSA daemon if `OCRSA_DAEMON_URL` is set).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
from typing import Any, TextIO

from . import __version__
from .client import DaemonClient
from .errors import OcrsaError
from .service import (
    ModelManager,
    add_custom_model_service,
    ask_library_service,
    engines_service,
    export_document_service,
    extract_tables_service,
    get_document_service,
    list_library_service,
    models_list_service,
    ocr_source,
    retrieve_passages_service,
    search_library_service,
    system_info_service,
)

SUPPORTED_PROTOCOLS = ("2025-03-26", "2024-11-05")

TOOLS: list[dict[str, Any]] = [
    {
        "name": "ocr_document",
        "description": (
            "Read text, headings, and tables from an Arabic/bilingual/multilingual PDF or image on this PC. "
            "Returns extracted Markdown/text and structured tables directly."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to a PDF or image file."},
                "image_base64": {"type": "string", "description": "Optional base64-encoded image."},
                "pages": {"type": "string", "description": "Optional 1-based page spec, e.g. '1-3,7'."},
                "engine": {
                    "type": "string",
                    "description": (
                        "Engine ID (built-in or custom:*), preset ('fast', 'accurate', 'ocrsa'), "
                        "or 'auto' (recommended for this PC's hardware)."
                    ),
                    "default": "auto",
                },
                "format": {
                    "type": "string",
                    "enum": ["markdown", "text", "json"],
                    "default": "markdown",
                },
                "save_to_library": {
                    "type": "boolean",
                    "description": "If false (default), runs ephemerally without cluttering the library.",
                    "default": False,
                },
                "redact": {
                    "type": "boolean",
                    "description": "Mask Saudi IDs, phones, IBANs, cards, and emails in the output.",
                    "default": False,
                },
                "fast": {
                    "type": "boolean",
                    "description": "Skip per-token confidence scores for faster OCR (25-45% faster).",
                    "default": False,
                },
            },
        },
    },
    {
        "name": "extract_tables",
        "description": (
            "Extract structured tables (columns + rows JSON) from a PDF/image file or an already-read "
            "library document, optionally saving to .xlsx, .csv, or .json."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to a PDF or image file."},
                "doc_id": {"type": "string", "description": "Existing library document id or name."},
                "pages": {"type": "string", "description": "Optional 1-based page spec, e.g. '1-3'."},
                "engine": {"type": "string", "default": "auto"},
                "out_path": {
                    "type": "string",
                    "description": "Optional output path ending in .xlsx, .csv, or .json.",
                },
            },
        },
    },
    {
        "name": "search_documents",
        "description": "Search all OCR'd documents in the local OCRSA library (Arabic-aware hybrid BM25 + semantic).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query (Arabic or English)."},
                "folder": {"type": "string", "description": "Optional library folder name."},
                "limit": {"type": "integer", "default": 10},
                "use_meaning": {"type": "boolean", "default": True},
            },
            "required": ["query"],
        },
    },
    {
        "name": "retrieve_passages",
        "description": (
            "Retrieve expanded document passages with citations [1], [2]... from the local OCRSA library "
            "so you (the AI agent) can answer questions directly without needing a separate local chat LLM."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Question or topic."},
                "folder": {"type": "string", "description": "Optional library folder name."},
                "k": {"type": "integer", "default": 6},
                "use_meaning": {"type": "boolean", "default": True},
            },
            "required": ["query"],
        },
    },
    {
        "name": "ask_documents",
        "description": (
            "Optional: answer a question using OCRSA's configured local/external chat LLM (if the user set one up). "
            "Prefer retrieve_passages when you are already an LLM answering the user."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "folder": {"type": "string"},
                "k": {"type": "integer"},
                "llm_url": {"type": "string"},
            },
            "required": ["question"],
        },
    },
    {
        "name": "list_documents",
        "description": "List documents and folders in the local OCRSA library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string", "description": "Optional library folder filter."},
            },
        },
    },
    {
        "name": "get_document",
        "description": "Get extracted text/markdown/tables for an already-read document in the OCRSA library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "doc_id": {"type": "string", "description": "Document id (folder name) or filename."},
                "pages": {"type": "string", "description": "Optional 1-based page spec."},
                "format": {
                    "type": "string",
                    "enum": ["markdown", "text", "json"],
                    "default": "markdown",
                },
            },
            "required": ["doc_id"],
        },
    },
    {
        "name": "export_document",
        "description": "Export a library document to md, txt, json, docx, xlsx, html, or searchable pdf.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "doc_id": {"type": "string"},
                "formats": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of formats: md, txt, json, docx, xlsx, html, pdf.",
                },
                "out_dir": {"type": "string"},
                "redact": {"type": "boolean", "default": False},
            },
            "required": ["doc_id", "formats", "out_dir"],
        },
    },
    {
        "name": "list_engines",
        "description": "List available OCR engines, whether each is downloaded, license, and recommended engine for this PC.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_models",
        "description": (
            "List recommended presets (fast, accurate, ocrsa) and all built-in + custom OCR engines "
            "with real display_name, installed status, size MB, hardware fit, and active engine."
        ),
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "add_custom_model",
        "description": (
            "Register a user-supplied custom OCR model (external Vision API such as Ollama/LM Studio/"
            "OpenAI-compatible, or a local GGUF vision model + mmproj). Returns its custom:* engine id."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Display name, e.g. 'Ollama Qwen2.5-VL'."},
                "kind": {
                    "type": "string",
                    "enum": ["api", "gguf"],
                    "description": "'api' for Ollama/LM Studio/OpenAI-compatible server, 'gguf' for local files.",
                    "default": "api",
                },
                "url": {
                    "type": "string",
                    "description": "API base URL (required for kind='api'), e.g. http://localhost:11434/v1.",
                },
                "model": {
                    "type": "string",
                    "description": "Remote model ID (for kind='api'), e.g. qwen2.5vl:7b.",
                },
                "api_key": {"type": "string", "description": "Optional API bearer token."},
                "model_path": {
                    "type": "string",
                    "description": "Path to local vision .gguf file (required for kind='gguf').",
                },
                "mmproj_path": {
                    "type": "string",
                    "description": "Path to local vision projector mmproj .gguf file (required for kind='gguf').",
                },
                "prompt": {"type": "string", "description": "Optional custom OCR prompt."},
                "description": {"type": "string", "description": "Optional short note shown in Settings."},
            },
            "required": ["name", "kind"],
        },
    },
    {
        "name": "system_info",
        "description": "Return detected hardware profile, GPU/VRAM, llama-server backend, installed engines, and loaded models.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "unload_models",
        "description": "Immediately unload any warm OCR/embedding models to free RAM/VRAM.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class MCPServer:
    """Synchronous JSON-RPC 2.0 handler for OCRSA MCP stdio transport."""

    def __init__(self, manager: ModelManager | None = None, daemon_url: str = ""):
        self.manager = manager or ModelManager(idle_seconds=300.0)
        self.daemon_url = daemon_url or os.environ.get("OCRSA_DAEMON_URL", "").strip()
        self.client = DaemonClient(self.daemon_url) if self.daemon_url else None

    def _call_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if self.client is not None:
            if name == "ocr_document":
                body = dict(args)
                if "fast" in body:
                    body["confidence"] = not bool(body.pop("fast"))
                return self.client.post("/v1/ocr", body)
            if name == "extract_tables":
                return self.client.post("/v1/tables", args)
            if name == "search_documents":
                return self.client.post("/v1/search", args)
            if name == "retrieve_passages":
                return self.client.post("/v1/retrieve", args)
            if name == "ask_documents":
                return self.client.post("/v1/ask", args)
            if name == "list_documents":
                return self.client.get("/v1/library", {"folder": args.get("folder")})
            if name == "get_document":
                doc_id = urllib.parse.quote(str(args["doc_id"]), safe="")
                return self.client.get(
                    f"/v1/library/{doc_id}",
                    {"pages": args.get("pages"), "format": args.get("format", "markdown")},
                )
            if name == "export_document":
                doc_id = urllib.parse.quote(str(args["doc_id"]), safe="")
                return self.client.post(f"/v1/library/{doc_id}/export", args)
            if name == "list_engines":
                return self.client.get("/v1/engines")
            if name == "list_models":
                return models_list_service()
            if name == "add_custom_model":
                return self.client.post("/v1/custom-engines", args)
            if name == "system_info":
                return self.client.get("/v1/system")
            if name == "unload_models":
                return self.client.post("/v1/unload", {})
            raise OcrsaError(f"Unknown tool: {name}")

        if name == "ocr_document":
            conf = False if args.get("fast") else None
            return ocr_source(
                self.manager,
                path=args.get("path"),
                image_base64=args.get("image_base64"),
                pages=args.get("pages"),
                engine=args.get("engine", "auto"),
                output_format=args.get("format", "markdown"),
                save_to_library=bool(args.get("save_to_library", False)),
                redact=bool(args.get("redact", False)),
                confidence=conf,
            )
        if name == "extract_tables":
            return extract_tables_service(
                self.manager,
                path=args.get("path"),
                doc_id=args.get("doc_id"),
                pages=args.get("pages"),
                engine=args.get("engine", "auto"),
                out_path=args.get("out_path"),
            )
        if name == "search_documents":
            return search_library_service(
                self.manager,
                query=str(args.get("query", "")),
                folder=args.get("folder"),
                limit=int(args.get("limit", 10)),
                use_meaning=bool(args.get("use_meaning", True)),
            )
        if name == "retrieve_passages":
            return retrieve_passages_service(
                self.manager,
                query=str(args.get("query", "")),
                folder=args.get("folder"),
                k=int(args.get("k", 6)),
                use_meaning=bool(args.get("use_meaning", True)),
            )
        if name == "ask_documents":
            return ask_library_service(
                self.manager,
                question=str(args.get("question", "")),
                folder=args.get("folder"),
                k=args.get("k"),
                llm_url=args.get("llm_url"),
            )
        if name == "list_documents":
            return list_library_service(folder=args.get("folder"))
        if name == "get_document":
            return get_document_service(
                doc_id=str(args["doc_id"]),
                pages=args.get("pages"),
                output_format=args.get("format", "markdown"),
            )
        if name == "export_document":
            return export_document_service(
                doc_id=str(args["doc_id"]),
                formats=args["formats"],
                out_dir=str(args["out_dir"]),
                redact=bool(args.get("redact", False)),
            )
        if name == "list_engines":
            return engines_service()
        if name == "list_models":
            return models_list_service()
        if name == "add_custom_model":
            return add_custom_model_service(
                name=str(args.get("name", "")),
                kind=str(args.get("kind", "api")),
                url=str(args.get("url", "")),
                model=str(args.get("model", "")),
                api_key=str(args.get("api_key", "")),
                model_path=str(args.get("model_path", "")),
                mmproj_path=str(args.get("mmproj_path", "")),
                prompt=str(args.get("prompt", "")),
                description=str(args.get("description", "")),
            )
        if name == "system_info":
            return system_info_service(self.manager)
        if name == "unload_models":
            return self.manager.unload_all()
        raise OcrsaError(f"Unknown tool: {name}")

    def _list_resources(self) -> list[dict[str, Any]]:
        lib = self._call_tool("list_documents", {})
        resources = [
            {
                "uri": "ocrsa://library",
                "name": "OCRSA Library Index",
                "description": "List of documents and folders in the local OCRSA library.",
                "mimeType": "application/json",
            }
        ]
        for d in lib.get("documents", []):
            resources.append(
                {
                    "uri": f"ocrsa://document/{urllib.parse.quote(d['doc_id'], safe='')}",
                    "name": d["name"],
                    "description": f"{d['pages_done']}/{d['pages']} pages read",
                    "mimeType": "text/markdown",
                }
            )
        return resources

    def _read_resource(self, uri: str) -> dict[str, Any]:
        if uri == "ocrsa://library":
            data = self._call_tool("list_documents", {})
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps(data, ensure_ascii=False, indent=2),
                    }
                ]
            }
        prefix = "ocrsa://document/"
        if uri.startswith(prefix):
            doc_id = urllib.parse.unquote(uri[len(prefix) :])
            data = self._call_tool("get_document", {"doc_id": doc_id, "format": "markdown"})
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "text/markdown",
                        "text": data["content"],
                    }
                ]
            }
        raise OcrsaError(f"Unknown resource URI: {uri}")

    def handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        method = msg.get("method", "")
        msg_id = msg.get("id")
        params = msg.get("params") or {}

        # Notifications have no id and receive no response.
        if msg_id is None:
            return None

        try:
            if method == "initialize":
                req_ver = params.get("protocolVersion", "")
                ver = req_ver if req_ver in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "protocolVersion": ver,
                        "capabilities": {"tools": {}, "resources": {}},
                        "serverInfo": {"name": "ocrsa", "version": __version__},
                    },
                }
            if method == "ping":
                return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
            if method == "tools/list":
                return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
            if method == "tools/call":
                name = str(params.get("name", ""))
                args = params.get("arguments") or {}
                try:
                    data = self._call_tool(name, args)
                    return {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                            "structuredContent": data,
                            "isError": False,
                        },
                    }
                except Exception as e:  # noqa: BLE001 - report tool errors cleanly to the agent
                    return {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "content": [{"type": "text", "text": f"Error: {e}"}],
                            "isError": True,
                        },
                    }
            if method == "resources/list":
                return {"jsonrpc": "2.0", "id": msg_id, "result": {"resources": self._list_resources()}}
            if method == "resources/read":
                uri = str(params.get("uri", ""))
                return {"jsonrpc": "2.0", "id": msg_id, "result": self._read_resource(uri)}
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        except Exception as e:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32603, "message": str(e)},
            }

    def serve(self, inp: TextIO | None = None, out: TextIO | None = None) -> int:
        inp = inp or sys.stdin
        out = out or sys.stdout
        try:
            for line in inp:
                raw = line.strip()
                if not raw:
                    continue
                try:
                    msg = json.loads(raw)
                except ValueError as e:
                    err = {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": f"Parse error: {e}"},
                    }
                    out.write(json.dumps(err, ensure_ascii=False) + "\n")
                    out.flush()
                    continue
                resp = self.handle_message(msg)
                if resp is not None:
                    out.write(json.dumps(resp, ensure_ascii=False) + "\n")
                    out.flush()
        finally:
            self.manager.unload_all()
        return 0


def run_mcp(idle_minutes: float = 5.0) -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    manager = ModelManager(idle_seconds=idle_minutes * 60.0)
    return MCPServer(manager=manager).serve()
