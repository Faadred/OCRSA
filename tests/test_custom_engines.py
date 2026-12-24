"""Tests for custom BYO-OCR engines, OCRSA_MODEL_REPO, runtime_fetch, and daemon custom-engine endpoints."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from PIL import Image

from ocrsa.daemon import make_handler
from ocrsa.engines import all_engines, get_engine, shown_engines, ui_engines
from ocrsa.engines.custom import (
    DEFAULT_CUSTOM_OCR_PROMPT,
    CustomEngine,
    CustomEngineSpec,
    RemoteVisionServer,
    delete_custom_engine,
    load_custom_engines,
    save_custom_engine,
)
from ocrsa.engines.surya import SuryaTuned
from ocrsa.runtime_fetch import ensure_llama_server
from ocrsa.server import LlamaServer
from ocrsa.service import ModelManager
from ocrsa.ui import i18n


def test_save_load_delete_custom_engines(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    assert load_custom_engines() == []

    # Validation errors
    with pytest.raises(ValueError):
        save_custom_engine(CustomEngineSpec(name="", kind="api", url="http://127.0.0.1:11434"))
    with pytest.raises(ValueError):
        save_custom_engine(CustomEngineSpec(name="BadKind", kind="onnx", url="http://127.0.0.1:11434"))
    with pytest.raises(ValueError):
        save_custom_engine(CustomEngineSpec(name="BadURL", kind="api", url="ftp://example.com"))
    with pytest.raises(ValueError):
        save_custom_engine(CustomEngineSpec(name="BadGGUF", kind="gguf", model_path="only-one.gguf"))

    # Save API engine
    api = save_custom_engine(
        CustomEngineSpec(
            name="Local Ollama",
            kind="api",
            url="http://127.0.0.1:11434",
            model="qwen2.5vl:7b",
            api_key="secret",
        )
    )
    assert api.id == "custom:local-ollama"

    # Duplicate name gets unique suffix
    api2 = save_custom_engine(
        CustomEngineSpec(name="Local Ollama", kind="api", url="http://127.0.0.1:1234/v1")
    )
    assert api2.id == "custom:local-ollama-2"

    # Non-ASCII name still gets a clean id
    ar = save_custom_engine(CustomEngineSpec(name="نموذج مخصص", kind="api", url="http://127.0.0.1:11434"))
    assert ar.id.startswith("custom:model-")

    # Save GGUF engine
    model_file = tmp_path / "m.gguf"
    mmproj_file = tmp_path / "mm.gguf"
    model_file.write_bytes(b"g")
    mmproj_file.write_bytes(b"m")
    gguf = save_custom_engine(
        CustomEngineSpec(
            name="My GGUF VL",
            kind="gguf",
            model_path=str(model_file),
            mmproj_path=str(mmproj_file),
        )
    )

    loaded = load_custom_engines()
    assert [s.id for s in loaded] == [api.id, api2.id, ar.id, gguf.id]

    # Engine registry + UI helpers
    resolved = get_engine(api.id)
    assert isinstance(resolved, CustomEngine) and resolved.installed
    assert gguf.id in all_engines()
    assert api.id in ui_engines() and gguf.id in ui_engines()
    assert i18n.engine_title(api.id) == "Local Ollama"

    # GGUF engine server factory & installed check
    g_eng = get_engine(gguf.id)
    assert g_eng.installed
    assert isinstance(g_eng.make_server(), LlamaServer)
    model_file.unlink()
    assert not get_engine(gguf.id).installed

    # Delete
    assert delete_custom_engine(api.id) is True
    assert delete_custom_engine(api.id) is False
    assert api.id not in all_engines()


def test_remote_vision_server_and_custom_read_page():
    seen: dict = {}

    class MockHandler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            seen["path"] = self.path
            seen["auth"] = self.headers.get("Authorization")
            length = int(self.headers.get("Content-Length", "0"))
            seen["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
            resp = {
                "choices": [
                    {
                        "message": {
                            "content": "# عنوان تجريبي\n\n<table><tr><th>بند</th><th>قيمة</th></tr><tr><td>إجمالي</td><td>100</td></tr></table>"
                        },
                        "finish_reason": "stop",
                        "logprobs": {"content": [{"token": "عنوان", "logprob": -0.05}]},
                    }
                ],
                "usage": {"completion_tokens": 12},
            }
            data = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        spec = CustomEngineSpec(
            id="custom:mock-vl",
            name="Mock VL",
            kind="api",
            url=f"http://127.0.0.1:{port}",
            model="qwen-vl",
            api_key="tok-123",
        )
        engine = CustomEngine(spec)
        server = engine.make_server()
        assert isinstance(server, RemoteVisionServer)
        with server:
            assert server.running
            blocks = engine.read_page(server, Image.new("RGB", (600, 800), "white"))
        assert not server.running
        assert seen["path"] == "/v1/chat/completions"
        assert seen["auth"] == "Bearer tok-123"
        assert seen["body"]["model"] == "qwen-vl"
        content = seen["body"]["messages"][0]["content"]
        assert content[0]["image_url"]["url"].startswith("data:image/png;base64,")
        assert content[1]["text"] == DEFAULT_CUSTOM_OCR_PROMPT
        assert any(b.label == "section_header" and "عنوان تجريبي" in b.text for b in blocks)
        assert any(b.is_table and "100" in b.html for b in blocks)
    finally:
        srv.shutdown()
        srv.server_close()


def test_surya_tuned_env_repo(monkeypatch):
    monkeypatch.delenv("OCRSA_MODEL_REPO", raising=False)
    monkeypatch.delenv("OCRSA_COMMERCIAL", raising=False)
    assert SuryaTuned.files.repo == "Faadred/OCRSA-Models"
    assert SuryaTuned().files.repo == "Faadred/OCRSA-Models"

    monkeypatch.setenv("OCRSA_MODEL_REPO", "")
    assert SuryaTuned.files.repo == ""
    assert SuryaTuned().files.repo == ""

    monkeypatch.setenv("OCRSA_MODEL_REPO", "example/ocrsa-surya-gguf")
    assert SuryaTuned.files.repo == "example/ocrsa-surya-gguf"
    assert SuryaTuned().files.repo == "example/ocrsa-surya-gguf"
    assert "surya2_ocrsa" in shown_engines()


def test_ensure_llama_server_dry_run_and_existing(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("OCRSA_LLAMA_SERVER", raising=False)
    empty_dir = tmp_path / "empty"
    res = ensure_llama_server(backend="cpu", dry_run=True, dest=empty_dir)
    assert res["installed"] is False
    assert res["downloaded"] is False
    assert res["dry_run"] is True
    assert res["backend"] == "cpu"
    assert "llama.cpp" in res["url"]

    exe = tmp_path / "llama-server.exe"
    exe.write_bytes(b"bin")
    monkeypatch.setenv("OCRSA_LLAMA_SERVER", str(exe))
    res2 = ensure_llama_server(dry_run=True)
    assert res2["installed"] is True
    assert res2["downloaded"] is False
    assert res2["path"] == str(exe)


def test_daemon_custom_engines_endpoints(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    mgr = ModelManager(idle_seconds=0)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(mgr, port=0))
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"

        # Invalid payload -> 400
        bad_req = urllib.request.Request(
            f"{base}/v1/custom-engines",
            data=json.dumps({"name": "Oops", "kind": "api", "url": "not-a-url"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad_req, timeout=5)
        assert exc.value.code == 400

        # Valid POST -> 200
        ok_req = urllib.request.Request(
            f"{base}/v1/custom-engines",
            data=json.dumps(
                {
                    "name": "Office Ollama",
                    "kind": "api",
                    "url": "http://127.0.0.1:11434",
                    "model": "qwen2.5vl:7b",
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        created = json.loads(urllib.request.urlopen(ok_req, timeout=5).read())
        eid = created["engine"]["id"]
        assert eid == "custom:office-ollama"
        custom_entry = next(e for e in created["ui_engines"] if e["id"] == eid)
        assert custom_entry["custom"] is True
        assert custom_entry["kind"] == "api"
        assert custom_entry["url"] == "http://127.0.0.1:11434"
        assert custom_entry["model"] == "qwen2.5vl:7b"

        # GET /v1/config includes custom engine
        cfg = json.loads(urllib.request.urlopen(f"{base}/v1/config", timeout=5).read())
        assert any(e["id"] == eid and e["custom"] is True for e in cfg["ui_engines"])

        # DELETE with URL-encoded id -> 200
        quoted = urllib.parse.quote(eid, safe="")
        del_req = urllib.request.Request(f"{base}/v1/custom-engines/{quoted}", method="DELETE")
        deleted = json.loads(urllib.request.urlopen(del_req, timeout=5).read())
        assert deleted["deleted"] is True and deleted["id"] == eid
        assert not any(e["id"] == eid for e in deleted["ui_engines"])

        # Deleting again -> 404
        with pytest.raises(urllib.error.HTTPError) as exc2:
            urllib.request.urlopen(del_req, timeout=5)
        assert exc2.value.code == 404
    finally:
        srv.shutdown()
        srv.server_close()
        mgr.unload_all()
