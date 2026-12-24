"""Tests for ATHR-OCR-v1 engine registration, prompt output parsing, loop retry, and confidence flag."""

from PIL import Image, ImageDraw

from ocrsa.engines import ENGINES, shown_engines
from ocrsa.engines.athr import Athr08B, Athr08BLite, parse_athr_output
from ocrsa.engines.dots import DotsMocr
from ocrsa.engines.surya import Surya2
from ocrsa.server import Completion


def _sample_page() -> Image.Image:
    im = Image.new("RGB", (1000, 1000), "white")
    d = ImageDraw.Draw(im)
    for y in (100, 200, 700, 800):
        d.rectangle((100, y, 900, y + 20), fill="black")
    return im


def test_athr_registered_and_non_commercial(monkeypatch):
    assert "athr08b" in ENGINES and "athr08b_q4" in ENGINES
    assert not Athr08B.commercial and not Athr08BLite.commercial
    assert Athr08B.render_dpi == 200
    monkeypatch.delenv("OCRSA_COMMERCIAL", raising=False)
    shown = shown_engines()
    assert "athr08b" in shown and "athr08b_q4" in shown
    monkeypatch.setenv("OCRSA_COMMERCIAL", "1")
    sell = shown_engines()
    assert "athr08b" not in sell and "athr08b_q4" not in sell


def test_parse_athr_keeps_picture_bboxes_and_tables():
    md = (
        "# تقرير مالي\n\n"
        '<img src="images/bbox_100_250_900_650.jpg" />\n\n'
        "<table><tr><th>البند</th><th>2026</th></tr><tr><td>الإيرادات</td><td>1,250</td></tr></table>"
    )
    im = _sample_page()
    blocks = parse_athr_output(md, md, im)
    assert [b.label for b in blocks] == ["section_header", "picture", "table"]
    assert blocks[1].bbox == (100.0, 250.0, 900.0, 650.0)
    assert blocks[1].html == ""
    assert blocks[0].bbox != (0.0, 0.0, 0.0, 0.0)
    assert blocks[2].bbox != (0.0, 0.0, 0.0, 0.0)
    assert "1,250" in blocks[2].html


def test_athr_retries_loop_and_respects_confidence_off():
    loop = "مقدمة\n" + "نص متكرر جدا جدا جدا في كل سطر. " * 40
    good = "عنوان الصفحة\n\nنص عربي وإنجليزي bilingual text."
    calls = []

    class FakeServer:
        def __init__(self, replies):
            self.replies = list(replies)

        def chat(self, image, prompt, **kw):
            calls.append((image.size, kw.get("logprobs")))
            return Completion(self.replies.pop(0), "stop", 10, [])

    e = Athr08B()
    e.confidence = False
    blocks = e.read_page(FakeServer([loop, good]), _sample_page())
    assert len(calls) == 2 and all(lp is False for _, lp in calls)
    assert any("bilingual text" in b.text for b in blocks)


def test_surya_and_dots_respect_confidence_off():
    seen = []

    class FakeServer:
        def chat(self, image, prompt, **kw):
            seen.append(kw.get("logprobs"))
            return Completion("", "stop", 0, [])

    s = Surya2()
    s.confidence = False
    s.read_page(FakeServer(), Image.new("RGB", (400, 400), "white"))
    d = DotsMocr()
    d.confidence = False
    d.read_page(FakeServer(), Image.new("RGB", (400, 400), "white"))
    assert seen == [False, False]
