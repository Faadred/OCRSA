"""Tests for simplified ui_engines(), mcp_python_exe(), and Web UI daemon endpoints."""

import json
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from PIL import Image

from ocrsa import daemon as daemon_mod
from ocrsa import ensure_stdio, mcp_python_exe
from ocrsa.daemon import make_handler, run_daemon
from ocrsa.document import Block, Document, Page
from ocrsa.engines import ui_engines
from ocrsa.hardware import HardwareInfo
from ocrsa.service import ModelManager


def test_ui_engines_simplified_to_2_or_3(monkeypatch):
    monkeypatch.delenv("OCRSA_COMMERCIAL", raising=False)
    for prof, vram, vendor in (
        ("high", 24.0, "nvidia"),
        ("medium", 8.0, "nvidia"),
        ("lite", 4.0, "amd"),
        ("cpu", 0.0, "none"),
    ):
        hw = HardwareInfo("win32", 8, 16.0, "GPU", vendor, vram, prof, "cuda", "nuqta4b")
        picks = ui_engines(hw)
        assert 2 <= len(picks) <= 3, (prof, picks)
    # Commercial build never includes non-commercial ATHR or Surya
    monkeypatch.setenv("OCRSA_COMMERCIAL", "1")
    hw_cpu = HardwareInfo("win32", 8, 16.0, "", "none", 0.0, "cpu", "cpu", "nuqta08b_q4")
    picks_comm = ui_engines(hw_cpu)
    assert len(picks_comm) == 2
    assert not any(e.startswith(("athr", "surya")) for e in picks_comm)


def test_mcp_python_exe_prefers_python_over_pythonw(tmp_path: Path):
    py = tmp_path / "python.exe"
    pyw = tmp_path / "pythonw.exe"
    py.write_bytes(b"")
    pyw.write_bytes(b"")
    assert mcp_python_exe(str(pyw)) == str(py)
    assert mcp_python_exe(str(py)) == str(py)


def test_web_ui_static_and_rest_api(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    doc_dir = tmp_path / "library" / "report-abcd1234"
    doc_dir.mkdir(parents=True)
    Image.new("RGB", (300, 400), "white").save(doc_dir / "page-0001.png")
    page = Page(
        0,
        300,
        400,
        "page-0001.png",
        status="done",
        blocks=[Block("text", (10, 10, 290, 80), "تقرير تجريبي")],
    )
    Document(source="C:/report.pdf", name="report.pdf", pages=[page], folder=str(doc_dir)).save()

    mgr = ModelManager(idle_seconds=0)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(mgr, port=0))
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        # Static Web UI
        html = urllib.request.urlopen(f"{base}/", timeout=5).read().decode("utf-8")
        assert "OCRSA" in html and "/static/app.js" in html
        assert urllib.request.urlopen(f"{base}/static/styles.css", timeout=5).status == 200
        assert urllib.request.urlopen(f"{base}/static/app.js", timeout=5).status == 200

        # Config + simplified ui_engines + python.exe MCP
        cfg = json.loads(urllib.request.urlopen(f"{base}/v1/config", timeout=5).read())
        assert 2 <= len(cfg["ui_engines"]) <= 3
        assert "mcpServers" in cfg["mcp_config"]

        # Folders create
        req = urllib.request.Request(
            f"{base}/v1/folders",
            data=json.dumps({"action": "create", "name": "Finance"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        fl = json.loads(urllib.request.urlopen(req, timeout=5).read())
        assert any(f["name"] == "Finance" for f in fl["folders"])

        # Pages + image + thumb
        pages_data = json.loads(
            urllib.request.urlopen(f"{base}/v1/library/report-abcd1234/pages", timeout=5).read()
        )
        assert pages_data["pages"][0]["blocks"][0]["text"] == "تقرير تجريبي"
        assert (
            urllib.request.urlopen(f"{base}/v1/library/report-abcd1234/page/1/image", timeout=5).status == 200
        )
        assert (
            urllib.request.urlopen(f"{base}/v1/library/report-abcd1234/page/1/thumb", timeout=5).status == 200
        )

        # Edit blocks (PUT)
        put_req = urllib.request.Request(
            f"{base}/v1/library/report-abcd1234/page/1/blocks",
            data=json.dumps(
                {"blocks": [{"label": "title", "bbox": [10, 10, 290, 80], "html": "عنوان معدل"}]}
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="PUT",
        )
        updated = json.loads(urllib.request.urlopen(put_req, timeout=5).read())
        assert updated["blocks"][0]["label"] == "title" and "معدل" in updated["blocks"][0]["text"]

        # Download markdown export
        md = (
            urllib.request.urlopen(f"{base}/v1/library/report-abcd1234/download/md", timeout=5)
            .read()
            .decode("utf-8")
        )
        assert "عنوان معدل" in md
    finally:
        srv.shutdown()
        srv.server_close()
        mgr.unload_all()


def test_ensure_stdio_replaces_none_streams(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    ensure_stdio("web.log")
    stream = sys.stdout
    assert stream is not None and sys.stderr is stream
    try:
        sys.stdout.write("stdout line\n")
        sys.stderr.write("stderr line\n")
        stream.flush()
    finally:
        stream.close()
    log_file = tmp_path / "logs" / "web.log"
    content = log_file.read_text(encoding="utf-8")
    assert "stdout line" in content and "stderr line" in content


def test_run_daemon_and_log_message_safe_with_none_stderr(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "stderr", None)

    class StubServer:
        def __init__(self, _addr, _handler):
            self.server_address = ("0.0.0.0", 8765)

        def serve_forever(self):
            pass

        def server_close(self):
            pass

    monkeypatch.setattr(daemon_mod, "ThreadingHTTPServer", StubServer)
    assert run_daemon(host="0.0.0.0", port=8765, open_browser=False) == 0

    handler_cls = make_handler(ModelManager(idle_seconds=0), port=8765)
    dummy = object.__new__(handler_cls)
    dummy.client_address = ("127.0.0.1", 12345)
    dummy.log_message("GET %s", "/")


def test_run_daemon_opens_browser_when_already_running(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))

    class BusyServer:
        def __init__(self, _addr, _handler):
            raise OSError("Address already in use")

    opened: list[str] = []
    monkeypatch.setattr(daemon_mod, "ThreadingHTTPServer", BusyServer)
    monkeypatch.setattr(daemon_mod, "_daemon_healthy", lambda _port: True)
    monkeypatch.setattr(daemon_mod.webbrowser, "open", lambda url: opened.append(url) or True)

    assert run_daemon(port=8765, open_browser=True) == 0
    assert opened == ["http://127.0.0.1:8765"]
