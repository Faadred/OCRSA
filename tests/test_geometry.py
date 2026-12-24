from PIL import Image, ImageDraw

from ocrsa.document import Block, Document, Page
from ocrsa.engines.base import is_dark, prepare
from ocrsa.geometry import cell_rect, table_bands
from ocrsa.search import Index


def _ruled_table(rows=4, cols=3, w=600, h=400, dark=False):
    """A ruled table image with a bit of 'text' in every cell; returns image and the true row/col edges."""
    bg, ink = ((20, 20, 20), (230, 230, 230)) if dark else ((255, 255, 255), (0, 0, 0))
    img = Image.new("RGB", (w + 40, h + 40), bg)
    d = ImageDraw.Draw(img)
    ys = [20 + h * r // rows for r in range(rows + 1)]
    xs = [20 + w * c // cols for c in range(cols + 1)]
    for y in ys:
        d.line([(20, y), (20 + w, y)], fill=ink, width=2)
    for x in xs:
        d.line([(x, 20), (x, 20 + h)], fill=ink, width=2)
    for r in range(rows):
        for c in range(cols):
            d.rectangle([xs[c] + 30, ys[r] + 35, xs[c + 1] - 30, ys[r] + 50], fill=ink)
    return img, ys, xs


def test_ruled_table_rows_and_columns_found():
    img, ys, xs = _ruled_table()
    rows, cols = table_bands(img, (20, 20, 620, 420), 4, 3)
    assert all(abs(a - y) <= 3 for (a, _), y in zip(rows, ys[:-1], strict=True))
    assert all(abs(a - x) <= 3 for (a, _), x in zip(cols, xs[:-1], strict=True))
    # Arabic order: grid column 0 is the rightmost band
    x0, y0, _x1, y1 = cell_rect(rows, cols, 1, 0, rtl=True)
    assert abs(x0 - xs[2]) <= 3 and abs(y0 - ys[1]) <= 3 and abs(y1 - ys[2]) <= 3


def test_whitespace_table_and_dark_mode():
    img = Image.new("RGB", (640, 440), "white")
    d = ImageDraw.Draw(img)
    for r in range(5):  # no lines at all: rows of text with white gaps between them
        for c in range(3):
            d.rectangle([40 + c * 200, 40 + r * 80, 160 + c * 200, 60 + r * 80], fill="black")
    rows, cols = table_bands(img, (20, 20, 620, 420), 5, 3)
    assert len(rows) == 5 and len(cols) == 3
    assert rows[0][1] < 100 < rows[1][1]  # first separator falls in the gap after the first text row
    dark, ys, _ = _ruled_table(dark=True)
    rows, _ = table_bands(dark, (20, 20, 620, 420), 4, 3)
    assert abs(rows[1][0] - ys[1]) <= 3


def test_too_few_lines_falls_back_to_an_even_split():
    img = Image.new("RGB", (400, 400), "white")
    rows, cols = table_bands(img, (0, 0, 400, 400), 4, 2)
    assert [round(a) for a, _ in rows] == [0, 100, 200, 300] and len(cols) == 2


def test_prepare_inverts_dark_and_enlarges_small_images():
    dark = Image.new("RGB", (800, 1200), (15, 15, 20))
    assert is_dark(dark)
    sent, scale = prepare(dark)
    assert sent.getpixel((0, 0))[0] > 200 and scale == 2.0 and sent.width == 1600
    page = Image.new("RGB", (1650, 2550), "white")
    sent, scale = prepare(page)
    assert scale == 1.0 and sent.size == page.size and not is_dark(page)


def test_search_hit_knows_its_table_row():
    p = Page(0, 1, 1, "p.png", status="done")
    p.blocks = [Block("table", (0, 0, 1, 1), "<table><tr><th>الرقم</th><th>الكائنات</th></tr>"
                      "<tr><td>1</td><td>الثديات البحرية</td></tr><tr><td>2</td><td>الزواحف البحرية</td></tr></table>")]  # fmt: skip
    hits = Index.from_documents([Document(source="", name="g", folder="G", pages=[p])]).search("الزواحف")
    assert hits[0].row == 2 and "الزواحف" in hits[0].snippet
