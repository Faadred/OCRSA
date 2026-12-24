"""Engine-free tests of the app core: parsing model output, tables, numbers, exports, documents."""

from pathlib import Path

import openpyxl
from docx import Document as Docx
from PIL import Image

from ocrsa.document import Block, Document, Page
from ocrsa.engines.base import scale_to_fit
from ocrsa.engines.dots import markdown_to_html, parse_items
from ocrsa.engines.surya import parse_blocks
from ocrsa.export import is_rtl, save_all, to_markdown
from ocrsa.tables import grid_to_html, html_to_grids, to_number

SURYA_OUT = (
    '<div data-bbox="100 50 900 100" data-label="Section-Header"><h2>تعميم إلى جميع الأشخاص</h2></div>'
    '<div data-bbox="50 120 950 300" data-label="Text"><p>نص <b>مهم</b> هنا<br/>سطر ثان</p></div>'
    '<div data-bbox="0 0 100 100" data-label="Image"></div>'
    '<div data-bbox="10 10 20 20" data-label="Text"><p> </p></div>'
)

TABLE_LTR = (  # how Surya writes Arabic tables: labels in the last column
    "<table><tr><th colspan='2'>2011</th><th>البند</th></tr>"
    "<tr><td>(7,090)</td><td>1,504</td><td>عائدات</td></tr>"
    "<tr><td>23.3%</td><td>٢٠٢٠</td><td>نسبة</td></tr></table>"
)


def test_surya_blocks_labels_boxes_and_skips():
    blocks = parse_blocks(SURYA_OUT, (2000, 3000), [])
    assert [b.label for b in blocks] == ["section_header", "text", "picture"]  # empty text block dropped
    assert blocks[0].bbox == (200.0, 150.0, 1800.0, 300.0)  # 0-1000 -> page pixels
    assert blocks[1].text == "نص مهم هنا\nسطر ثان"
    assert blocks[2].html == ""


def test_surya_confidence_per_block_from_token_logprobs():
    cut = SURYA_OUT.index("<div", 1)  # where the second block starts
    tokens = [(SURYA_OUT[:cut], 0.0), (SURYA_OUT[cut : cut + 80], -2.0)]
    blocks = parse_blocks(SURYA_OUT, (1000, 1000), tokens)
    assert abs(blocks[0].confidence - 1.0) < 1e-9  # its only token had logprob 0
    assert abs(blocks[1].confidence - 0.1353) < 1e-3  # exp(-2)


def test_dots_items_recovered_from_cut_off_json():
    raw = '[{"bbox": [1,2,3,4], "category": "Text", "text": "أ"}, {"bbox": [5,6,7,8], "category": "Ta'
    assert parse_items(raw) == [{"bbox": [1, 2, 3, 4], "category": "Text", "text": "أ"}]
    assert markdown_to_html("## عنوان **غامق**\nسطر") == "عنوان <b>غامق</b><br/>سطر"


def test_scale_to_fit_grid():
    out = scale_to_fit(Image.new("RGB", (5000, 7000)))
    assert out.width % 28 == 0 and out.height % 28 == 0 and out.width * out.height <= 3072 * 2048


def test_numbers_for_excel():
    assert to_number("(17,432)") == -17432
    assert to_number("1,504") == 1504
    assert abs(to_number("23.3%") - 0.233) < 1e-9
    assert to_number("٢٠٢٠") == 2020
    assert to_number("2020/03/31") is None
    assert to_number("-") is None
    assert to_number("نص") is None
    assert to_number("23.3▼") == -23.3  # decrease marker (GASTAT tables and charts)
    assert to_number("▼52876") == -52876
    assert to_number("5.1▲") == 5.1
    assert to_number("▼") is None


def test_tables_flip_to_arabic_order_and_round_trip():
    (g,) = html_to_grids(TABLE_LTR)
    m = g.matrix()
    assert m[1] == ["عائدات", "1,504", "(7,090)"]  # label first: the rightmost column on the page
    assert m[0][1] == m[0][2] == "2011"  # colspan kept
    (g2,) = html_to_grids(grid_to_html(g), rtl=False)
    assert g2.matrix() == m


def test_block_text_ignores_html_source_line_breaks():
    b = Block(
        "table",
        (0, 0, 1, 1),
        "<table>\n<tr>\n<td>30 يونيو<br/>2010</td>\n<td>صافي الدخل</td>\n</tr>\n</table>",
    )
    assert b.text == "30 يونيو\n2010\tصافي الدخل"
    assert Block("text", (0, 0, 1, 1), "<p>سطر\nواحد</p>").text == "سطر واحد"


def test_is_rtl():
    assert is_rtl("مرحبا Hello") and not is_rtl("Hello مرحبا") and is_rtl("2020")


def _doc(tmp_path: Path) -> Document:
    page = Page(0, 1000, 1000, "page-0001.png", status="done")
    page.blocks = [
        Block("title", (0, 0, 1, 1), "قائمة الدخل"),
        Block("text", (0, 0, 1, 1), "نص <b>عادي</b>"),
        Block("table", (0, 0, 1, 1), TABLE_LTR),
        Block("picture", (0, 0, 1, 1), ""),
    ]
    return Document(source=str(tmp_path / "x.pdf"), name="x.pdf", pages=[page], folder=str(tmp_path / "doc"))


def test_document_save_and_load(tmp_path):
    doc = _doc(tmp_path)
    doc.pages[0].blocks[1].edited = True
    doc.save()
    again = Document.load(Path(doc.folder))
    assert again.pages[0].blocks[1].edited and again.pages[0].blocks[2].bbox == (0, 0, 1, 1)


def test_exports(tmp_path):
    doc = _doc(tmp_path)
    md = to_markdown(doc)
    assert md.startswith("# قائمة الدخل") and "| عائدات | 1,504 | (7,090) |" in md
    paths = save_all(doc, tmp_path / "out", ["md", "txt", "json", "docx", "xlsx", "html"])
    assert all(p.exists() and p.stat().st_size > 0 for p in paths)
    ws = openpyxl.load_workbook(paths[4]).worksheets[0]
    assert ws.sheet_view.rightToLeft and ws.cell(2, 3).value == -7090 and ws.cell(2, 1).value == "عائدات"
    d = Docx(str(paths[3]))
    assert len(d.tables) == 1 and d.tables[0].cell(1, 0).text == "عائدات"


def test_drop_repeats_stops_decoding_loops():
    from ocrsa.engines.base import drop_repeats

    loop = Block("text", (0, 0, 1, 1), "المادة الأولى " * 12)
    same = [
        Block("text", (0, 0, 1, 1), "فقرة طويلة بما يكفي لتُعد مكررة هنا"),
        Block("text", (0, 0, 1, 1), "فقرة طويلة بما يكفي لتُعد مكررة هنا"),
    ]
    out = drop_repeats([loop, *same])
    assert out[0].html.count("المادة الأولى") == 1
    assert len(out) == 2


def test_surya_loop_detector():
    from ocrsa.engines.surya import is_looping

    looped = (
        '<div data-bbox="0 0 9 9" data-label="Table"><table><tr><td>عنوان</td></tr>'
        + "<tr><td></td></tr>\n" * 40
    )
    assert is_looping(looped)
    assert is_looping(looped[:-7])  # cut mid-row by the token cap
    assert not is_looping(SURYA_OUT)
    finished = looped + '</table></div><div data-bbox="0 9 9 9" data-label="Page-Footer"><p>صفحة 12</p></div>'
    assert not is_looping(finished)  # many empty rows followed by more of the page is fine
    assert not is_looping("")
    assert is_looping(looped + "<tr><td>نص")  # a half-written copy at the very end


def test_surya_rereads_a_looping_page_at_higher_temperature():
    from ocrsa.engines.surya import Surya2
    from ocrsa.server import Completion

    looped = '<div data-bbox="0 0 900 900" data-label="Text"><p>سطر</p>' + "<p></p>" * 300

    class Server:
        def __init__(self, answers):
            self.answers, self.calls = list(answers), []

        def chat(self, image, prompt, temperature=0.0, extra=None, **kw):
            self.calls.append((temperature, (extra or {}).get("top_p")))
            text, finish = self.answers.pop(0)
            return Completion(text, finish, 0, [])

    image = Image.new("RGB", (1000, 1400), "white")
    server = Server([(looped, "length"), (SURYA_OUT, "stop")])
    blocks = Surya2().read_page(server, image)
    assert server.calls == [(0.0, None), (0.2, 0.95)]
    assert [b.label for b in blocks] == ["section_header", "text", "picture"]

    server = Server([(SURYA_OUT, "stop")])  # a clean first reading is used as it is: one request
    Surya2().read_page(server, image)
    assert server.calls == [(0.0, None)]

    server = Server([(looped, "length")] * 4)  # every attempt loops: keep a reading rather than nothing
    blocks = Surya2().read_page(server, image)
    assert [t for t, _ in server.calls] == [0.0, 0.2, 0.4, 0.6] and blocks[0].text.startswith("سطر")
