"""Tests for agent-first CLI commands, strict --json output, exit codes, MCP list_models, and ask API key."""

import json
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from ocrsa import ask, cli
from ocrsa.document import Block, Document, Page
from ocrsa.errors import OcrsaError
from ocrsa.mcp_server import MCPServer
from ocrsa.service import ModelManager


def _seed(home: Path) -> None:
    d = home / "library" / "memo-11223344"
    d.mkdir(parents=True)
    Image.new("RGB", (300, 400), "white").save(d / "page-0001.png")
    page = Page(
        0,
        300,
        400,
        "page-0001.png",
        status="done",
        blocks=[
            Block("section_header", (0, 0, 300, 40), "<h2>إشعار</h2>"),
            Block("text", (0, 50, 300, 120), "موعد التسليم هو 2026/12/30."),
        ],
    )
    Document(source="C:/docs/memo.pdf", name="memo.pdf", pages=[page], folder=str(d)).save()


class _FakeReader:
    class _Eng:
        render_dpi = 150

    def __init__(self, eid, te=None, confidence=True, cfg=None):
        self.eid = eid
        self.confidence = confidence
        self.engine = self._Eng()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def read(self, doc, on_page=None, cancel=None, redo=False):
        for p in doc.pages:
            p.status = "done"
            p.blocks = [Block("text", (0, 0, 100, 30), "محتوى مؤقت")]
        return doc


def test_cli_doctor_engines_list_show_export_retrieve(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    _seed(tmp_path)

    assert cli.main(["doctor", "--json"]) == 0
    doc_info = json.loads(capsys.readouterr().out)
    assert "hardware" in doc_info and "recommended_engine" in doc_info

    assert cli.main(["engines", "--json"]) == 0
    engines = json.loads(capsys.readouterr().out)
    assert any(e["id"] == "athr08b" for e in engines)

    assert cli.main(["list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 1

    assert cli.main(["show", "memo.pdf", "--json"]) == 0
    assert "2026/12/30" in json.loads(capsys.readouterr().out)["content"]

    assert cli.main(["export", "memo.pdf", "-f", "md,txt", "-o", str(tmp_path / "out"), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["outputs"]) == 2

    assert cli.main(["retrieve", "موعد التسليم", "--words-only", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] >= 1


def test_cli_read_ephemeral_no_save_fast(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    img = tmp_path / "p.png"
    Image.new("RGB", (200, 200), "white").save(img)

    seen = {}

    class SpyReader(_FakeReader):
        def __init__(self, eid, te=None, confidence=True, cfg=None):
            seen["confidence"] = confidence
            super().__init__(eid, te, confidence, cfg)

    monkeypatch.setattr("ocrsa.pipeline.Reader", SpyReader)
    rc = cli.main(["read", str(img), "--no-library", "--no-save", "--fast", "--json"])
    assert rc == 0
    rows = json.loads(capsys.readouterr().out)
    assert seen["confidence"] is False
    assert "محتوى مؤقت" in rows[0]["markdown"]
    assert not (tmp_path / "library").exists()


def test_cli_redact_parity_read_batch_export(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    _seed(tmp_path)

    pii_text = "الهوية 1098765432 جوال 0551234567 بريد user@example.com"

    class PiiReader(_FakeReader):
        def read(self, doc, on_page=None, cancel=None, redo=False):
            for p in doc.pages:
                p.status = "done"
                p.blocks = [Block("text", (0, 0, 100, 30), pii_text)]
            doc.save()
            return doc

    monkeypatch.setattr("ocrsa.pipeline.Reader", PiiReader)

    in_dir = tmp_path / "scans"
    out_read = tmp_path / "out_read"
    out_batch = tmp_path / "out_batch"
    out_exp = tmp_path / "out_exp"
    in_dir.mkdir()
    img_a = in_dir / "a.png"
    Image.new("RGB", (120, 120), "white").save(img_a)

    # read --redact masks both inline JSON and saved file
    assert (
        cli.main(["read", str(img_a), "--redact", "-f", "txt", "-o", str(out_read), "--inline", "--json"])
        == 0
    )
    read_rows = json.loads(capsys.readouterr().out)
    assert read_rows[0]["masked"] >= 3
    assert "1098765432" not in read_rows[0]["text"]
    assert "user@example.com" not in read_rows[0]["text"]
    assert "1098765432" not in (out_read / "a.txt").read_text(encoding="utf-8")

    # Stored library copy remains unmasked
    assert cli.main(["show", "a.png", "--json"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert "1098765432" in shown["content"]

    # batch --redact masks outputs and reports masked count
    assert (
        cli.main(
            [
                "batch",
                str(in_dir),
                "--glob",
                "*.png",
                "--no-library",
                "--redact",
                "-f",
                "md",
                "-o",
                str(out_batch),
                "--json",
            ]
        )
        == 0
    )
    batch_sum = json.loads(capsys.readouterr().out)
    assert batch_sum["results"][0]["masked"] >= 3
    assert "0551234567" not in (out_batch / "a.md").read_text(encoding="utf-8")

    # export --redact masks exported files
    assert cli.main(["export", "a.png", "--redact", "-f", "txt", "-o", str(out_exp), "--json"]) == 0
    exp_res = json.loads(capsys.readouterr().out)
    assert exp_res["masked"] >= 3
    assert "1098765432" not in (out_exp / "a.txt").read_text(encoding="utf-8")


def test_cli_exit_codes_and_json_errors(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))

    # Missing file -> exit 2 + valid JSON on stdout
    rc = cli.main(["read", str(tmp_path / "nonexistent.pdf"), "--json"])
    captured = capsys.readouterr()
    assert rc == 2
    err = json.loads(captured.out)
    assert err["ok"] is False and err["exit_code"] == 2 and err["code"] == "invalid_input"

    # Bad --pages -> exit 2 + valid JSON on stdout
    img = tmp_path / "ok.png"
    Image.new("RGB", (100, 100), "white").save(img)
    rc_pages = cli.main(["read", str(img), "--pages", "abc", "--json"])
    err_pages = json.loads(capsys.readouterr().out)
    assert rc_pages == 2 and err_pages["code"] == "invalid_input"

    # Missing model -> exit 3 + valid JSON with install hint
    class MissingModelReader:
        def __init__(self, *a, **kw):
            raise OcrsaError("This reading engine isn't downloaded yet: choose it in Settings.")

    monkeypatch.setattr("ocrsa.pipeline.Reader", MissingModelReader)
    rc_model = cli.main(["read", str(img), "--no-library", "--no-save", "--json"])
    err_model = json.loads(capsys.readouterr().out)
    assert rc_model == 3
    assert err_model["exit_code"] == 3 and err_model["code"] == "model_not_installed"
    assert "models install" in err_model["hint"]


def test_cli_json_stdout_purity_redirects_stray_prints(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    _seed(tmp_path)

    orig = cli.system_info_service

    def noisy_system_info():
        print("noisy warning from dependency")
        return orig()

    monkeypatch.setattr(cli, "system_info_service", noisy_system_info)
    assert cli.main(["doctor", "--json"]) == 0
    captured = capsys.readouterr()
    assert "noisy warning" in captured.err
    assert "noisy warning" not in captured.out
    assert "hardware" in json.loads(captured.out)


def test_cli_models_list_and_install_dry_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.delenv("OCRSA_COMMERCIAL", raising=False)

    assert cli.main(["models", "list", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert "presets" in data and "models" in data and "active_engine" in data
    preset_names = {p["preset"] for p in data["presets"]}
    assert {"fast", "accurate"}.issubset(preset_names)
    assert all("hardware_fit" in m and "installed" in m for m in data["models"])

    assert cli.main(["models", "install", "fast", "--dry-run", "--json"]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert dry["ok"] is True and dry["dry_run"] is True and dry["preset"] == "fast"
    assert dry["engine"] in ("athr08b", "athr08b_q4")

    # Commercial mode maps fast -> nuqta08b*
    monkeypatch.setenv("OCRSA_COMMERCIAL", "1")
    assert cli.main(["models", "install", "fast", "--dry-run", "--json"]) == 0
    dry_comm = json.loads(capsys.readouterr().out)
    assert dry_comm["engine"] in ("nuqta08b", "nuqta08b_q4")

    # Unknown preset -> exit 2
    assert cli.main(["models", "install", "does_not_exist", "--dry-run", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["code"] == "invalid_input"


def test_cli_batch_mocked(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    in_dir = tmp_path / "scans"
    out_dir = tmp_path / "out"
    in_dir.mkdir()
    Image.new("RGB", (120, 120), "white").save(in_dir / "a.png")
    Image.new("RGB", (120, 120), "white").save(in_dir / "b.png")
    (in_dir / "ignore.txt").write_text("not an image", encoding="utf-8")

    monkeypatch.setattr("ocrsa.pipeline.Reader", _FakeReader)
    rc = cli.main(
        [
            "batch",
            str(in_dir),
            "--glob",
            "*.png",
            "--fast",
            "--no-library",
            "-f",
            "md,json",
            "-o",
            str(out_dir),
            "--json",
        ]
    )
    assert rc == 0
    captured = capsys.readouterr()
    summary = json.loads(captured.out)
    assert summary["ok"] is True and summary["total"] == 2 and summary["succeeded"] == 2
    assert summary["failed"] == 0 and len(summary["outputs"]) == 4
    assert all(r["status"] == "ok" for r in summary["results"])


def test_cli_status_unload_and_agent_setup(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.setattr("ocrsa.client.discover_daemon", lambda timeout=0.5: None)

    assert cli.main(["status", "--json"]) == 0
    st = json.loads(capsys.readouterr().out)
    assert st["ok"] is True and st["daemon_running"] is False and "hardware_profile" in st

    assert cli.main(["unload", "--json"]) == 0
    ul = json.loads(capsys.readouterr().out)
    assert ul["ok"] is True and ul["daemon_running"] is False

    for target in ("mcp", "claude", "cursor", "hermes", "antigravity", "skill", "cli"):
        assert cli.main(["agent-setup", "--target", target, "--json"]) == 0
        cfg = json.loads(capsys.readouterr().out)
        assert cfg["ok"] is True and cfg["target"] == target
        assert not cfg["command"].lower().endswith("pythonw.exe")
        assert "mcpServers" in cfg["mcp_config"]


def test_cli_help_and_guide(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))

    # Root --help documents formats, --redact, --json, exit codes, and examples
    try:
        cli.main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    root_help = capsys.readouterr().out
    for token in ("docx", "xlsx", "pdf", "md", "txt", "json", "html", "--redact", "--json", "setup", "guide"):
        assert token in root_help, f"missing {token!r} in root --help"

    # Key subcommands print rich --help cleanly
    for cmd in (
        ["read", "--help"],
        ["batch", "--help"],
        ["export", "--help"],
        ["tables", "--help"],
        ["search", "--help"],
        ["retrieve", "--help"],
        ["models", "--help"],
        ["setup", "--help"],
        ["guide", "--help"],
        ["agent-setup", "--help"],
        ["web", "--help"],
        ["serve", "--help"],
        ["mcp", "--help"],
    ):
        try:
            cli.main(cmd)
        except SystemExit as exc:
            assert exc.code == 0
        out = capsys.readouterr().out
        assert len(out) > 80

    # ocrsa guide (text + JSON)
    assert cli.main(["guide"]) == 0
    guide_text = capsys.readouterr().out
    assert "Decision Tree" in guide_text and "--redact" in guide_text and "docx" in guide_text

    assert cli.main(["guide", "--json"]) == 0
    guide_json = json.loads(capsys.readouterr().out)
    assert guide_json["ok"] is True
    assert set(guide_json["export_formats"]) == {"md", "txt", "json", "docx", "xlsx", "html", "pdf"}
    assert len(guide_json["workflows"]) >= 6


def test_cli_setup_dry_run_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.delenv("OCRSA_COMMERCIAL", raising=False)
    monkeypatch.delenv("OCRSA_MODEL_REPO", raising=False)

    assert cli.main(["setup", "--dry-run", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True and data["dry_run"] is True and data["preset"] == "fast"
    assert "runtime" in data and "installed" in data["runtime"] and "path" in data["runtime"]
    assert data["model"]["engine"] in ("athr08b", "athr08b_q4")

    assert cli.main(["setup", "--preset", "none", "--dry-run", "--json"]) == 0
    none_data = json.loads(capsys.readouterr().out)
    assert none_data["ok"] is True and none_data["model"] is None

    assert cli.main(["setup", "--preset", "ocrsa", "--dry-run", "--json"]) == 0
    ocrsa_data = json.loads(capsys.readouterr().out)
    assert ocrsa_data["ok"] is True and ocrsa_data["model"]["engine"] == "surya2_ocrsa"


def test_cli_models_add_list_remove_and_real_names(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.delenv("OCRSA_COMMERCIAL", raising=False)

    # Register API custom model (secret key must NOT be leaked by models list)
    assert (
        cli.main(
            [
                "models",
                "add",
                "--name",
                "Ollama Qwen2.5-VL",
                "--kind",
                "api",
                "--url",
                "http://localhost:11434/v1",
                "--model",
                "qwen2.5vl:7b",
                "--api-key",
                "super-secret-token",
                "--description",
                "Local Ollama test",
                "--json",
            ]
        )
        == 0
    )
    added = json.loads(capsys.readouterr().out)
    assert added["ok"] is True and added["id"] == "custom:ollama-qwen2-5-vl"
    assert added["custom"] is True and added["has_api_key"] is True

    # Verify list includes real display names + OCRSA + custom model without exposing api_key
    assert cli.main(["models", "list", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert "super-secret-token" not in json.dumps(listed)
    by_id = {m["id"]: m for m in listed["models"]}
    assert "custom:ollama-qwen2-5-vl" in by_id
    assert by_id["custom:ollama-qwen2-5-vl"]["custom"] is True
    assert by_id["nuqta4b"]["display_name"].startswith("Nuqta 4B")
    assert by_id["athr08b"]["display_name"].startswith("ATHR-OCR-v1")
    assert by_id["surya2_ocrsa"]["display_name"].startswith("OCRSA")

    # Verify preset 'ocrsa' is listed and 'charts' alias still resolves cleanly
    preset_names = {p["preset"] for p in listed["presets"]}
    assert {"fast", "accurate", "ocrsa"}.issubset(preset_names)
    assert cli.main(["models", "install", "charts", "--dry-run", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["engine"] == "surya2_ocrsa"

    # Remove custom model
    assert cli.main(["models", "remove", "custom:ollama-qwen2-5-vl", "--json"]) == 0
    removed = json.loads(capsys.readouterr().out)
    assert removed["ok"] is True and removed["removed"] is True

    # Removing missing or built-in engine -> exit 2
    assert cli.main(["models", "remove", "custom:does-not-exist", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["code"] == "invalid_input"
    assert cli.main(["models", "remove", "nuqta4b", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["code"] == "invalid_input"


def test_mcp_list_models_and_add_custom_model_tool(tmp_path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    server = MCPServer(manager=ModelManager(idle_seconds=0))
    tools = server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    names = {t["name"] for t in tools}
    assert {"list_models", "list_engines", "add_custom_model"}.issubset(names)
    assert len(names) == 13

    add_resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "add_custom_model",
                "arguments": {
                    "name": "LM Studio VL",
                    "kind": "api",
                    "url": "http://localhost:1234/v1",
                    "model": "qwen2.5-vl",
                },
            },
        }
    )
    assert add_resp["result"]["isError"] is False
    assert add_resp["result"]["structuredContent"]["id"] == "custom:lm-studio-vl"

    resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "list_models", "arguments": {}},
        }
    )
    assert resp["result"]["isError"] is False
    sc = resp["result"]["structuredContent"]
    assert "presets" in sc and "models" in sc
    assert any(m["id"] == "custom:lm-studio-vl" and m["custom"] for m in sc["models"])


def test_ask_sends_bearer_token_header():
    captured = {}

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def read(self):
            return json.dumps({"data": [{"id": "gpt-test"}]}).encode()

    def fake_urlopen(req, timeout=5):
        captured["auth"] = req.get_header("Authorization")
        return FakeResp()

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        ids = ask.server_models("https://example.com/v1", api_key="secret-123")
    assert ids == ["gpt-test"] and captured["auth"] == "Bearer secret-123"
