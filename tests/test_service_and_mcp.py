"""Tests for ocrsa.service (ModelManager + headless operations) and ocrsa.mcp_server (JSON-RPC stdio)."""

import io
import json
from pathlib import Path

from PIL import Image

from ocrsa.document import Block, Document, Page
from ocrsa.mcp_server import MCPServer
from ocrsa.service import (
    ModelManager,
    export_document_service,
    extract_tables_service,
    get_document_service,
    list_library_service,
    ocr_source,
    retrieve_passages_service,
    search_library_service,
    system_info_service,
)


def _seed_library(home: Path) -> Document:
    doc_dir = home / "library" / "contract-12345678"
    doc_dir.mkdir(parents=True)
    Image.new("RGB", (400, 500), "white").save(doc_dir / "page-0001.png")
    page = Page(
        0,
        400,
        500,
        "page-0001.png",
        status="done",
        blocks=[
            Block("section_header", (0, 0, 400, 40), "<h2>مدة العقد والغرامات</h2>"),
            Block("text", (0, 50, 400, 120), "مدة العقد ثلاث سنوات تبدأ من تاريخ التوقيع."),
            Block(
                "table",
                (0, 130, 400, 260),
                "<table><tr><th>البند</th><th>المبلغ</th></tr><tr><td>غرامة التأخير</td><td>5,000</td></tr></table>",
            ),
        ],
    )
    doc = Document(source="C:/docs/contract.pdf", name="contract.pdf", pages=[page], folder=str(doc_dir))
    doc.save()
    return doc


class _FakeReader:
    class _Eng:
        render_dpi = 150

    def __init__(self, eid, table_eid=None, confidence=True, cfg=None):
        self.engine_id = eid
        self.confidence = confidence
        self.engine = self._Eng()
        self.stopped = False

    def stop(self):
        self.stopped = True

    def read(self, doc, redo=False):
        for p in doc.pages:
            p.status = "done"
            p.engine = self.engine_id
            p.seconds = 0.1
            p.blocks = [
                Block("text", (0, 0, 100, 30), "نص تجريبي من صفحة"),
                Block(
                    "table",
                    (0, 40, 100, 100),
                    "<table><tr><th>الصنف</th><th>السعر</th></tr><tr><td>كتاب</td><td>45</td></tr></table>",
                ),
            ]
        return doc


def test_model_manager_switch_and_unload(monkeypatch):
    created = []

    def fake_reader(eid, te=None, confidence=True, cfg=None):
        r = _FakeReader(eid, te, confidence, cfg)
        created.append(r)
        return r

    monkeypatch.setattr("ocrsa.service.Reader", fake_reader)
    mgr = ModelManager(idle_seconds=0)
    r1 = mgr.get_reader("nuqta4b")
    r2 = mgr.get_reader("nuqta4b")
    assert r1 is r2 and len(created) == 1
    r3 = mgr.get_reader("athr08b_q4")
    assert r1.stopped and r3 is not r1
    assert mgr.status()["loaded_ocr_engine"] == "athr08b_q4"
    res = mgr.unload_all()
    assert res["unloaded_ocr"] is True and r3.stopped and mgr.status()["loaded_ocr_engine"] is None


def test_service_library_and_ephemeral_ocr(tmp_path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.setattr("ocrsa.service.Reader", _FakeReader)
    _seed_library(tmp_path)
    mgr = ModelManager(idle_seconds=0)

    lib = list_library_service()
    assert lib["count"] == 1 and lib["documents"][0]["doc_id"] == "contract-12345678"

    got = get_document_service("contract-12345678", output_format="markdown")
    assert "ثلاث سنوات" in got["content"] and len(got["tables"]) == 1

    exp = export_document_service("contract-12345678", ["md", "json"], tmp_path / "exp")
    assert len(exp["outputs"]) == 2 and all(Path(p).exists() for p in exp["outputs"])

    hits = search_library_service(mgr, "غرامة التأخير", use_meaning=False)
    assert hits["count"] >= 1 and hits["hits"][0]["doc_id"] == "contract-12345678"

    passages = retrieve_passages_service(mgr, "مدة العقد", k=2, use_meaning=False)
    assert passages["count"] >= 1 and "ثلاث سنوات" in passages["passages"][0]["text"]

    # Ephemeral OCR does NOT add to data/library/
    img_path = tmp_path / "sample.png"
    Image.new("RGB", (200, 200), "white").save(img_path)
    ocr = ocr_source(mgr, path=img_path, engine="nuqta4b", save_to_library=False, confidence=False)
    assert "نص تجريبي" in ocr["content"] and len(ocr["tables"]) == 1
    assert list_library_service()["count"] == 1

    tbl = extract_tables_service(mgr, path=img_path, engine="nuqta4b", out_path=tmp_path / "tables.json")
    assert tbl["table_count"] == 1 and Path(tbl["saved_to"]).exists()
    assert system_info_service(mgr)["runtime"]["loaded_ocr_engine"] == "nuqta4b"
    mgr.unload_all()


def test_mcp_protocol_tools_and_resources(tmp_path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.setattr("ocrsa.service.Reader", _FakeReader)
    _seed_library(tmp_path)
    server = MCPServer(manager=ModelManager(idle_seconds=0))

    init = server.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}
    )
    assert init["result"]["serverInfo"]["name"] == "ocrsa"
    assert init["result"]["protocolVersion"] == "2024-11-05"

    assert server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    tools = server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
    names = {t["name"] for t in tools}
    assert {
        "ocr_document",
        "extract_tables",
        "search_documents",
        "retrieve_passages",
        "list_documents",
        "system_info",
    }.issubset(names)

    call_res = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "retrieve_passages",
                "arguments": {"query": "مدة العقد", "use_meaning": False},
            },
        }
    )
    assert not call_res["result"]["isError"]
    assert call_res["result"]["structuredContent"]["count"] >= 1

    bad_tool = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "no_such_tool", "arguments": {}},
        }
    )
    assert bad_tool["result"]["isError"] is True

    resources = server.handle_message({"jsonrpc": "2.0", "id": 5, "method": "resources/list"})["result"][
        "resources"
    ]
    assert any(r["uri"] == "ocrsa://document/contract-12345678" for r in resources)

    read_res = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "resources/read",
            "params": {"uri": "ocrsa://document/contract-12345678"},
        }
    )
    assert "ثلاث سنوات" in read_res["result"]["contents"][0]["text"]

    # Round-trip serve() over in-memory streams
    inp = io.StringIO(json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}) + "\n")
    out = io.StringIO()
    assert server.serve(inp, out) == 0
    assert json.loads(out.getvalue().strip()) == {"jsonrpc": "2.0", "id": 7, "result": {}}
