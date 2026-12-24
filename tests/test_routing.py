from PIL import Image

from ocrsa.document import Block, Document, Page
from ocrsa.pipeline import Reader


class FakeServer:
    def __init__(self):
        self.started = 0

    def start(self):
        self.started += 1

    def stop(self):
        pass


class FakeEngine:
    parallel = 2

    def __init__(self, eid, blocks, fail=False):
        self.id, self._blocks, self.fail, self.calls = eid, blocks, fail, 0

    def read(self, server, image):
        self.calls += 1
        if self.fail:
            raise RuntimeError("model crashed")
        return [Block(b.label, b.bbox, b.html) for b in self._blocks]


def _reader(first, second):
    r = Reader.__new__(Reader)  # no real models: wire fakes in
    import threading

    r.engine, r.server = first, FakeServer()
    r.table_engine, r.table_server = second, FakeServer() if second else None
    r._lock, r._table_lock = threading.Lock(), threading.Lock()
    return r


def _doc(tmp_path, n=2):
    for i in range(n):
        Image.new("RGB", (100, 100), "white").save(tmp_path / f"p{i}.png")
    return Document(source="", name="d", folder=str(tmp_path),
                    pages=[Page(i, 100, 100, f"p{i}.png") for i in range(n)])  # fmt: skip


TEXT = [Block("text", (0, 0, 1, 1), "نص فقط")]
TABLE = [Block("table", (0, 0, 1, 1), "<table><tr><td>1</td></tr></table>")]
DOTS = [Block("table", (0, 0, 1, 1), "<table><tr><td>1</td><td>جديد</td></tr></table>")]


def test_only_pages_with_a_table_are_read_again(tmp_path):
    doc = _doc(tmp_path)
    surya = FakeEngine("surya2", TEXT)
    dots = FakeEngine("dots_mocr", DOTS)
    r = _reader(surya, dots)
    r.read(doc)
    assert dots.calls == 0 and r.table_server.started == 0  # no table: the second engine never starts
    surya._blocks = TABLE
    r.read(doc, redo=True)
    assert dots.calls == 2 and all("جديد" in p.blocks[0].html for p in doc.pages)
    assert all(p.engine == "surya2+dots_mocr" for p in doc.pages)


def test_first_reading_kept_when_the_table_engine_fails(tmp_path):
    doc = _doc(tmp_path, 1)
    r = _reader(FakeEngine("surya2", TABLE), FakeEngine("dots_mocr", DOTS, fail=True))
    r.read(doc)
    page = doc.pages[0]
    assert page.status == "done" and page.engine == "surya2" and "جديد" not in page.blocks[0].html


def test_no_table_engine_is_plain_reading(tmp_path):
    doc = _doc(tmp_path, 1)
    r = _reader(FakeEngine("surya2", TABLE), None)
    r.read(doc)
    assert doc.pages[0].engine == "surya2"
