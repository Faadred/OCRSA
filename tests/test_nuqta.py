from PIL import Image, ImageDraw

from ocrsa.engines import DEFAULT_ENGINE, ENGINES
from ocrsa.engines.nuqta import (
    TRAIN_PIXELS,
    Nuqta4B,
    estimate_boxes,
    found_more,
    looped,
    markdown_blocks,
    prepare,
    text_lines,
    trim_loops,
    two_columns,
)

PAGE = """مصرف الإنماء
# قائمة الدخل
## للفترة المنتهية

<table><tr><th>البند</th><th>2011</th></tr><tr><td>دخل العمولات</td><td>1,234</td></tr></table>

- البند الأول
- البند الثاني
١. بند مرقم

< **بم تفسر** تدهور الصناعة

| الاسم | القيمة |
|---|---|
| أ | 1 |
"""


def test_markdown_blocks_kinds_in_order():
    blocks = markdown_blocks(PAGE)
    assert [b.label for b in blocks] == [
        "text",
        "section_header",
        "section_header",
        "table",
        "list",
        "text",
        "table",
    ]
    assert blocks[1].html == "<h2>قائمة الدخل</h2>"
    assert "<td>1,234</td>" in blocks[3].html
    assert blocks[4].text.splitlines()[0] == "• البند الأول"
    assert blocks[4].text.splitlines()[2].startswith("١.")


def test_stray_angle_bracket_stays_text():
    b = markdown_blocks(PAGE)[5]
    assert b.html.startswith("&lt; <b>بم تفسر</b>")
    assert b.text == "< بم تفسر تدهور الصناعة"  # nothing swallowed as a tag


def test_pipe_table_becomes_html():
    t = markdown_blocks(PAGE)[6]
    assert t.is_table and "<th>الاسم</th>" in t.html and "<td>1</td>" in t.html


def test_confidence_from_tokens():
    raw = "عنوان\n\nنص الفقرة"
    tokens = [("عنوان", -0.01), ("\n\n", 0.0), ("نص", -2.0), (" الفقرة", -2.0)]
    a, b = markdown_blocks(raw, raw, tokens)
    assert a.confidence > 0.95 and b.confidence < 0.2


def test_loop_guard():
    loop = "مقدمة\n" + "هذا سطر يتكرر بلا نهاية. " * 40
    assert looped(loop) and not looped("نص عادي قصير")
    assert trim_loops(loop).count("يتكرر") == 1
    table = "<table>" + "<tr><td>0</td><td>0</td></tr>" * 6 + "</table>"  # identical rows inside a table stay
    assert trim_loops(table) == table


def test_prepare_enlarges_pages_and_keeps_crops():
    page = prepare(Image.new("RGB", (612, 792), "white"))
    assert abs(page.width * page.height - TRAIN_PIXELS) < TRAIN_PIXELS * 0.01
    line = Image.new("RGB", (900, 60), "white")
    assert prepare(line).size == line.size  # a line crop keeps its size


def _page_with_lines(n=6):
    im = Image.new("RGB", (800, 1000), "white")
    d = ImageDraw.Draw(im)
    for i in range(n):
        y = 100 + i * 120
        d.rectangle((100, y, 700 - (i % 2) * 200, y + 20), fill="black")
    return im


def test_text_lines_found():
    lines = text_lines(_page_with_lines())
    assert len(lines) == 6
    assert lines[0][1] < lines[1][1] and 95 <= lines[0][0] <= 105


def test_estimate_boxes_shares_lines_in_order():
    blocks = markdown_blocks("عنوان قصير\n\n" + "نص طويل " * 40 + "\n\nسطر أخير")
    estimate_boxes(_page_with_lines(), blocks)
    tops = [b.bbox[1] for b in blocks]
    assert tops == sorted(tops) and len(set(tops)) == 3  # in reading order, no two blocks on one line
    assert (
        blocks[1].bbox[3] - blocks[1].bbox[1] > blocks[0].bbox[3] - blocks[0].bbox[1]
    )  # long text, taller box


def test_estimate_boxes_blank_page():
    blocks = markdown_blocks("نص")
    estimate_boxes(Image.new("RGB", (300, 400), "white"), blocks)
    assert blocks[0].bbox == (0.0, 0.0, 300.0, 400.0)


def test_engine_registered():
    e = ENGINES["nuqta4b"]()
    assert e.files.repo and not e.route_tables and "--reasoning" in e.server_args


def _columns_page(two: bool) -> Image.Image:
    im = Image.new("RGB", (1200, 1600), "white")
    d = ImageDraw.Draw(im)
    for i in range(40):
        y = 100 + i * 35
        if two:
            d.rectangle((80, y, 570, y + 14), fill="black")
            d.rectangle((630, y, 1120, y + 14), fill="black")
        else:
            d.rectangle((80, y, 1120 - (i % 3) * 150, y + 14), fill="black")
    return im


def test_two_columns():
    assert two_columns(_columns_page(True))
    assert not two_columns(_columns_page(False))
    assert not two_columns(Image.new("RGB", (800, 1000), "white"))


def test_found_more_needs_a_clear_gain():
    first = "نص عربي " * 100
    assert found_more(first + "English column text " * 30, first)
    assert not found_more(first + "word", first)  # a word more isn't a column
    assert not found_more("قصير " * 5 + "x" * 50, "قصير " * 5)  # 10 % more but under 100 letters


class _Reply:
    def __init__(self, text):
        self.text, self.token_logprobs = text, []


class _Server:
    """Answers with the next canned reading; records the image sizes it was shown."""

    def __init__(self, *texts):
        self.texts, self.sizes = list(texts), []

    def chat(self, image, prompt, **kw):
        self.sizes.append(image.size)
        return _Reply(self.texts.pop(0))


def test_two_column_page_read_again_when_a_column_is_missing():
    arabic = " ".join(f"البند {i} من العمود العربي" for i in range(60))  # not repeated: no loop retry
    english = " ".join(f"Clause {i} of the English column." for i in range(30))
    srv = _Server(arabic, arabic + "\n\n" + english)
    blocks = Nuqta4B().read_page(srv, _columns_page(True))
    assert len(srv.sizes) == 2 and "English column" in " ".join(b.text for b in blocks)

    srv = _Server(arabic + english, arabic)  # the second reading lost a column: keep the first
    assert "English column" in " ".join(b.text for b in Nuqta4B().read_page(srv, _columns_page(True)))

    srv = _Server(arabic)  # one column: read once
    Nuqta4B().read_page(srv, _columns_page(False))
    assert len(srv.sizes) == 1


def test_nuqta_is_the_default():
    assert DEFAULT_ENGINE == "nuqta4b" and next(iter(ENGINES)) == "nuqta4b"


def test_table_pages_are_not_read_twice():
    rows = "".join(f"<tr><td>البند {i}</td><td>{i * 1000:,}</td><td>{i * 900:,}</td></tr>" for i in range(40))
    table_page = f"قائمة المركز المالي\n\n<table>{rows}</table>"
    srv = _Server(table_page)  # a second reading would pop from an empty list and fail
    Nuqta4B().read_page(srv, _columns_page(True))
    assert len(srv.sizes) == 1


def test_confidence_off_skips_logprobs():
    asked = []

    class Srv(_Server):
        def chat(self, image, prompt, **kw):
            asked.append(kw.get("logprobs"))
            return super().chat(image, prompt, **kw)

    e = Nuqta4B()
    e.confidence = False
    blocks = e.read_page(Srv("نص قصير في صفحة"), _columns_page(False))
    assert asked == [False] and all(b.confidence is None for b in blocks)
