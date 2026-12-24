"""Tests for the persistent SQLite library search index."""

import shutil
import time
from pathlib import Path

from ocrsa.document import Block, Document, Page
from ocrsa.search import Index
from ocrsa.store import DB_NAME, sync_and_load


def _make_doc(lib: Path, slug: str, name: str, text: str) -> Path:
    d = lib / slug
    d.mkdir(parents=True, exist_ok=True)
    page = Page(
        0,
        400,
        500,
        "page-0001.png",
        status="done",
        blocks=[Block("text", (0, 0, 400, 100), text)],
    )
    doc = Document(source=f"C:/{name}", name=name, pages=[page], folder=str(d))
    doc.save()
    return d


def test_store_caches_updates_and_prunes(tmp_path: Path, monkeypatch):
    lib = tmp_path / "library"
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    d1 = _make_doc(lib, "alpha-1111", "alpha.pdf", "تقرير الأرباح السنوية للشركة")
    d2 = _make_doc(lib, "beta-2222", "beta.pdf", "عقد إيجار المبنى الرئيسي")

    entries = sync_and_load(lib)
    assert (lib / DB_NAME).is_file()
    assert len(entries) == 2

    idx = Index.from_library(lib)
    assert idx.search("الأرباح")[0].doc_name == "alpha.pdf"
    assert idx.search("إيجار")[0].doc_name == "beta.pdf"

    # Update d1 with a new document.json (different content/size/mtime)
    time.sleep(0.02)
    doc1 = Document.load(d1)
    doc1.pages[0].blocks[0].html = "خطة التوسع الجديدة لعام 2027"
    doc1.save()
    idx2 = Index.from_library(lib)
    assert not idx2.search("الأرباح")
    assert idx2.search("التوسع")[0].doc_name == "alpha.pdf"

    # Delete d2: stale rows are pruned automatically
    shutil.rmtree(d2)
    idx3 = Index.from_library(lib)
    assert not idx3.search("إيجار")
    assert len(idx3.entries) == 1
