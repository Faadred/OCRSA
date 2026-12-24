import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar

import pytest

from ocrsa.ask import (
    LocalLLM,
    _visible,
    answer,
    chat,
    cited_numbers,
    find_models,
    find_passages,
    link_citations,
    server_models,
    split_args,
)
from ocrsa.config import Config
from ocrsa.document import Block, Document, Page
from ocrsa.errors import OcrsaError
from ocrsa.search import Index


def _index():
    p = Page(0, 1, 1, "p1.png", status="done")
    p.blocks = [
        Block("section_header", (0, 0, 1, 1), "تعميم إلى جميع الأشخاص المرخص لهم"),
        Block("text", (0, 0, 1, 1), "قررت الهيئة تمديد مدد تزويد الهيئة ببعض المتطلبات وفقاً لما يلي:"),
        Block("list", (0, 0, 1, 1), "1. تعليق تحديث الحساب الاستثماري حتى 2020/07/16م."),
        Block("list", (0, 0, 1, 1), "2. تعليق تجميد الحساب الاستثماري حتى 2020/07/16م."),
        Block("section_header", (0, 0, 1, 1), "أحكام أخرى"),
        Block("text", (0, 0, 1, 1), "يستمر تمديد العمل بالإجراءات الاحترازية."),
    ]
    return Index.from_documents([Document(source="c.pdf", name="c.pdf", folder="C", pages=[p])])


# ---- passages and citations
def test_passage_brings_the_list_after_the_intro_and_skips_covered_blocks():
    hits = find_passages(_index(), "تمديد مدد تزويد الهيئة بالمتطلبات", k=6)
    first = hits[0]
    assert first.block == 1 and "تعليق تحديث" in first.snippet and "تجميد" in first.snippet
    assert "أحكام أخرى" not in first.snippet  # stops at the next heading
    assert [h.block for h in hits].count(2) == 0  # inside passage 1 already: not repeated


def test_citations_found_and_linked():
    text = "المدة ستة أشهر [2] وتمدد [1، 3] ثم [٢]"
    assert cited_numbers(text) == [2, 1, 3]
    md = link_citations(text, {1, 2, 3})
    assert "[\\[2\\]](cite:2)" in md and "[\\[1\\]](cite:1)[\\[3\\]](cite:3)" in md
    assert link_citations("انظر [9]", {1, 2}) == "انظر [9]"  # unknown number stays plain


def test_thinking_hidden():
    assert _visible("<think>let me see</think>\nالجواب [1]") == "\nالجواب [1]"
    assert _visible("<think>still thinking") == ""
    assert _visible("plan…</think>Answer") == "Answer"
    assert _visible("الجواب") == "الجواب"


# ---- models folder
def test_find_models_skips_projectors_split_parts_and_stubs(tmp_path):
    def make(rel, mb):
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("wb") as fh:
            fh.truncate(mb * 1_000_000)

    make("org/model-a/model-a-Q4_K_M.gguf", 60)
    make("org/model-a/mmproj-model-a-BF16.gguf", 60)
    make("org/big/big-00001-of-00002.gguf", 60)
    make("org/big/big-00002-of-00002.gguf", 60)
    make("org/tiny/tiny.gguf", 1)
    make(".cache/hidden.gguf", 60)
    names = [p.name for p in find_models(tmp_path)]
    assert names == ["big-00001-of-00002.gguf", "model-a-Q4_K_M.gguf"]
    assert find_models(tmp_path / "missing") == [] and find_models("") == []


def test_extra_args_keep_windows_paths():
    assert split_args('--lora "D:\\My Models\\a.gguf" -ctk q8_0') == [
        "--lora",
        "D:\\My Models\\a.gguf",
        "-ctk",
        "q8_0",
    ]
    assert split_args("  ") == []


def test_builtin_command_turns_thinking_off():
    cmd = LocalLLM("m.gguf", ctx=8192, gpu_layers=40, extra_args="--flash-attn on").command(1234)
    assert cmd[cmd.index("-c") + 1] == "8192" and cmd[cmd.index("-ngl") + 1] == "40"
    assert "--reasoning" in cmd and cmd[-2:] == ["--flash-attn", "on"]
    assert "--reasoning" not in LocalLLM("m.gguf", think=True).command(1234)


def test_old_settings_with_only_a_url_become_external(tmp_path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    (tmp_path / "config.json").write_text(json.dumps({"llm_url": "http://x:1/v1", "llm_gguf": ""}))
    assert Config.load().llm_mode == "external"
    (tmp_path / "config.json").write_text(json.dumps({"llm_gguf": "m.gguf"}))
    assert Config.load().llm_mode == "builtin"


# ---- talking to a server (a tiny fake OpenAI-compatible one)
class _Fake(BaseHTTPRequestHandler):
    requests: ClassVar[list] = []
    chunks: ClassVar[list] = [
        {"reasoning_content": "thinking…"},
        {"content": "المدة ستة "},
        {"content": "أشهر [1]."},
    ]

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"data": [{"id": "model-a"}, {"id": "model-b"}]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        _Fake.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for delta in self.chunks:
            self.wfile.write(f"data: {json.dumps({'choices': [{'delta': delta}]})}\n\n".encode())
        self.wfile.write(b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')


@pytest.fixture
def server():
    _Fake.requests = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/v1"
    httpd.shutdown()


def test_chat_streams_answer_without_thinking(server):
    seen = []
    text = chat(server, "sys", "q", model="model-a", think=False, on_text=seen.append)
    assert text == "المدة ستة أشهر [1]."
    assert seen == ["المدة ستة ", "المدة ستة أشهر [1]."]
    req = _Fake.requests[0]
    assert req["stream"] and req["model"] == "model-a"
    assert req["chat_template_kwargs"] == {"enable_thinking": False}


def test_server_models_and_unreachable(server):
    assert server_models(server) == ["model-a", "model-b"]
    with pytest.raises(OcrsaError):
        server_models("http://127.0.0.1:9/v1", timeout=1)


def test_answer_external_returns_sources(server):
    cfg = Config(llm_mode="external", llm_url=server, llm_passages=3)
    statuses = []
    a = answer("تمديد مدد تزويد الهيئة", _index(), cfg, on_status=statuses.append)
    assert a.text.endswith("[1].") and a.sources and a.sources[0][0] == 1
    assert statuses == ["searching", "answering"]
    assert "[1] (c.pdf، صفحة 1" in _Fake.requests[0]["messages"][1]["content"]


def test_answer_needs_a_model():
    with pytest.raises(OcrsaError):
        answer("تمديد", _index(), Config(llm_mode="builtin", llm_gguf=""))


def test_nothing_found_needs_no_model():
    cfg = Config(llm_mode="builtin", llm_gguf="")
    a = answer("zzzz qqqq", _index(), cfg)
    assert not a.sources and a.text.startswith("I found nothing")  # answered in the question's language
    assert answer("سؤال غريب جدا", _index(), cfg).text.startswith("لم أجد")


@pytest.mark.skipif(sys.platform != "win32", reason="job objects are Windows-only")
def test_helper_programs_end_with_us():
    code = (
        "import sys, os; sys.path.insert(0, '.'); from ocrsa import proc; "
        "p = proc.popen([sys.executable, '-c', 'import time; time.sleep(60)']); print(p.pid, flush=True); os._exit(0)"
    )
    pid = int(
        subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True
        ).stdout
    )
    out = ""
    for _ in range(20):  # the child is killed when the parent's job handle closes
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, check=False
        ).stdout
        if str(pid) not in out:
            break
        threading.Event().wait(0.25)
    assert str(pid) not in out
