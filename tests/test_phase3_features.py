"""Tests for Phase 3 features: themes, multi-turn Ask history, in-doc find, and onboarding presets."""

import json
from unittest.mock import patch

from ocrsa import ask
from ocrsa.config import Config
from ocrsa.document import Block, Document, Page
from ocrsa.hardware import HardwareInfo
from ocrsa.search import Index
from ocrsa.ui import theme
from ocrsa.ui.app import find_in_document
from ocrsa.ui.onboarding import default_preset_for, onboarding_presets


def test_theme_switching_updates_constants_and_css():
    dark_css = theme.set_theme("dark")
    assert theme.current_theme() == "dark"
    assert theme.THEMES["dark"]["BG"] in dark_css
    assert theme.BG == theme.THEMES["dark"]["BG"]

    light_css = theme.set_theme("light")
    assert theme.current_theme() == "light"
    assert theme.THEMES["light"]["BG"] in light_css
    assert theme.BG == theme.THEMES["light"]["BG"]

    # Restore default
    theme.set_theme("dark")


def test_ask_answer_forwards_multi_turn_history():
    captured_body = {}

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def __iter__(self):
            payload = {"choices": [{"delta": {"content": "جواب المتابعة [1]"}, "finish_reason": "stop"}]}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n".encode()
            yield b"data: [DONE]\n"

    def fake_urlopen(req, timeout=600):
        captured_body.update(json.loads(req.data.decode("utf-8")))
        return FakeResp()

    doc = Document(
        source="c.pdf",
        name="c.pdf",
        folder="/tmp/doc",
        pages=[
            Page(
                0,
                100,
                100,
                "p1.png",
                status="done",
                blocks=[Block("text", (0, 0, 1, 1), "مدة العقد ثلاث سنوات")],
            )
        ],
    )
    idx = Index.from_documents([doc])
    cfg = Config(llm_mode="external", llm_url="https://example.com/v1")
    history = [("سؤال أول", "جواب أول"), ("سؤال ثان", "جواب ثان")]
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        ans = ask.answer("مدة العقد", idx, cfg, history=history)

    assert "جواب المتابعة" in ans.text
    msgs = captured_body["messages"]
    assert msgs[0]["role"] == "system"
    assert msgs[1] == {"role": "user", "content": "سؤال أول"}
    assert msgs[2] == {"role": "assistant", "content": "جواب أول"}
    assert msgs[3] == {"role": "user", "content": "سؤال ثان"}
    assert msgs[4] == {"role": "assistant", "content": "جواب ثان"}
    assert msgs[5]["role"] == "user" and "مدة العقد" in msgs[5]["content"]


def test_find_in_document_arabic_loose():
    doc = Document(
        source="a.pdf",
        name="a.pdf",
        folder="/tmp/a",
        pages=[
            Page(
                0,
                100,
                100,
                "p1.png",
                status="done",
                blocks=[
                    Block("text", (0, 0, 1, 1), "الْإدارة الماليّة"),
                    Block("picture", (0, 0, 1, 1), ""),
                ],
            ),
            Page(
                1,
                100,
                100,
                "p2.png",
                status="done",
                blocks=[Block("text", (0, 0, 1, 1), "مراجعة الإدارة العامة")],
            ),
        ],
    )
    assert find_in_document(doc, "الادارة") == [(0, 0), (1, 0)]
    assert find_in_document(doc, "غير موجود") == []


def test_onboarding_presets_and_defaults():
    hw_cpu = HardwareInfo("win32", 8, 16.0, "", "none", 0.0, "cpu", "cpu", "athr08b_q4")
    hw_med = HardwareInfo("win32", 8, 16.0, "RTX 4060", "nvidia", 8.0, "medium", "cuda", "nuqta4b_q4")
    hw_high = HardwareInfo("win32", 16, 64.0, "RTX 4090", "nvidia", 24.0, "high", "cuda", "nuqta4b")
    assert default_preset_for(hw_cpu, commercial=False) == "athr08b_q4"
    assert default_preset_for(hw_cpu, commercial=True) == "nuqta08b_q4"
    assert default_preset_for(hw_med, commercial=False) == "nuqta4b_q4"
    assert default_preset_for(hw_high, commercial=False) == "nuqta4b"
    assert len(onboarding_presets(commercial=False)) == 3
