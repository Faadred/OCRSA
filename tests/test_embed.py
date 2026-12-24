import numpy as np

from ocrsa.document import Block, Document, Page
from ocrsa.embed import Meaning, passage_text
from ocrsa.search import Index

# A fake embedding model: one dimension per topic, found by keywords in Arabic or English, so "meaning" here is
# "same topic, any language". Enough to test caching and the blend without the real 640 MB model.
TOPICS = [("غرام", "fine", "penalt"), ("ادخار", "saving"), ("ضريب", "vat", "tax")]


class FakeEmbedder:
    def __init__(self):
        self.calls = 0

    def embed(self, texts, query=False):
        self.calls += len(texts)
        out = []
        for t in texts:
            low = t.lower()
            v = np.array([1.0 if any(k in low for k in words) else 0.0 for words in TOPICS] + [0.05])
            out.append(v / np.linalg.norm(v))
        return np.asarray(out, dtype=np.float32)


def _docs(tmp_path):
    p = Page(0, 1, 1, "p.png", status="done")
    p.blocks = [
        Block("text", (0, 0, 1, 1), "الجدول (3) - غرامات صيد الكائنات البحرية"),
        Block(
            "table",
            (0, 0, 1, 1),
            "<table><tr><th>الرقم</th><th>الكائنات</th><th>الحد الأعلى</th></tr>"
            "<tr><td>1</td><td>الثديات البحرية</td><td>1,500,000</td></tr></table>",
        ),
        Block("text", (0, 0, 1, 1), "مدة خطة الادخار من 6 أشهر إلى 12 شهراً"),
        Block("text", (0, 0, 1, 1), "Al Rajhi bank customer service number 920003344 for any question"),
    ]
    folder = tmp_path / "doc"
    folder.mkdir()
    return [Document(source="", name="d", folder=str(folder), pages=[p])]


def test_table_rows_carry_caption_and_header_for_meaning(tmp_path):
    idx = Index.from_documents(_docs(tmp_path))
    row = next(e for e in idx.entries if e.row == 1)
    assert "غرامات صيد" in row.context and "الحد الأعلى" in row.context
    assert "غرامات" in passage_text(row.section, row.text, row.context)
    assert "غرامات" not in "".join(row.terms)  # word search: the row's own words only


def test_english_question_finds_arabic_passage_and_stray_words_dont_win(tmp_path):
    idx = Index.from_documents(_docs(tmp_path))
    # Words alone: no Arabic match, only the English passage on the stray word "for".
    assert all(h.block == 3 for h in idx.search("What is the fine for marine mammals?"))
    idx.meaning = Meaning.build(idx, FakeEmbedder())
    hits = idx.search("What is the fine for marine mammals?", limit=3)
    # The fines table (its caption or its row), found by meaning; the fake model can't tell those two apart.
    assert {h.block for h in hits[:2]} == {0, 1}
    # One stray English word ("bank") doesn't pull the English passage above the answer about savings.
    hits = idx.search("savings plan duration bank", limit=2)
    assert hits[0].block == 2


def test_vectors_are_cached_per_document(tmp_path):
    docs = _docs(tmp_path)
    emb = FakeEmbedder()
    Meaning.build(Index.from_documents(docs), emb)
    first = emb.calls
    assert first > 0 and (tmp_path / "doc" / "vectors.npz").exists()
    Meaning.build(Index.from_documents(docs), emb)
    assert emb.calls == first  # nothing embedded again
    docs[0].pages[0].blocks[2].html = "مدة خطة الادخار من سنة إلى سنتين"  # an edit: only that passage again
    Meaning.build(Index.from_documents(docs), emb)
    assert emb.calls == first + 1


def test_exact_codes_still_found_by_words(tmp_path):
    idx = Index.from_documents(_docs(tmp_path))
    idx.meaning = Meaning.build(idx, FakeEmbedder())
    assert idx.search("920003344", limit=1)[0].block == 3


def test_document_folder_is_where_it_was_loaded_from(tmp_path):
    docs = _docs(tmp_path)
    docs[0].folder = str(tmp_path / "somewhere_else")  # e.g. the library was copied or moved
    real = tmp_path / "doc"
    docs[0].folder, saved = str(real), docs[0]
    saved.folder = "D:/old/place"
    (real / "document.json").write_text("", encoding="utf-8")
    import json
    from dataclasses import asdict

    (real / "document.json").write_text(json.dumps(asdict(saved), ensure_ascii=False), encoding="utf-8")
    assert Document.load(real).folder == str(real)
