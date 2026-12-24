import os
import time

from PIL import Image

from ocrsa.document import Block, Document, Page
from ocrsa.folders import Folders
from ocrsa.loader import document_folder
from ocrsa.search import Index


def test_create_move_rename_delete(tmp_path):
    f = Folders.load(tmp_path)
    assert f.names == []
    f.create("  HR  ")
    f.create("Finance")
    f.move(tmp_path / "memo-1234", "HR")
    f.move(tmp_path / "stmt-5678", "Finance")
    f.save()

    g = Folders.load(tmp_path)
    assert g.names == ["HR", "Finance"]
    assert g.folder_of("x/memo-1234") == "HR"  # keyed by the document folder's name, wherever the library is
    g.rename("HR", "الموارد البشرية")
    assert g.folder_of("memo-1234") == "الموارد البشرية"
    g.delete("Finance")
    assert g.folder_of("stmt-5678") == ""  # the document stays, just in no folder
    g.move("memo-1234", "")
    assert g.docs == {}


def test_unknown_folder_entries_are_dropped(tmp_path):
    (tmp_path / "folders.json").write_text('{"folders": [{"name": "HR"}], "docs": {"a": "HR", "b": "Gone"}}',
                                           encoding="utf-8")  # fmt: skip
    f = Folders.load(tmp_path)
    assert f.docs == {"a": "HR"}


def test_broken_file_starts_empty(tmp_path):
    (tmp_path / "folders.json").write_text("{not json", encoding="utf-8")
    assert Folders.load(tmp_path).names == []


def test_watched_files(tmp_path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path / "home"))
    scans = tmp_path / "scans"
    scans.mkdir()
    old = scans / "old.png"
    Image.new("RGB", (10, 10)).save(old)
    os.utime(old, (time.time() - 60, time.time() - 60))
    fresh = scans / "fresh.png"
    Image.new("RGB", (10, 10)).save(fresh)  # still being written: wait for the next look
    (scans / "notes.txt").write_text("x")  # not a page

    f = Folders.load(tmp_path / "lib")
    f.create("HR")
    f.set_watch("HR", str(scans))
    assert [(p.name, n) for p, n in f.new_watched_files()] == [("old.png", "HR")]
    f.mark_seen(document_folder(old))
    assert f.new_watched_files() == []  # added once (or removed by the user): never again
    assert [p.name for p, _ in f.new_watched_files(now=time.time() + 60)] == ["fresh.png"]


def test_missing_watched_folder_is_skipped(tmp_path):
    f = Folders.load(tmp_path)
    f.create("HR")
    f.set_watch("HR", str(tmp_path / "unplugged"))
    assert f.new_watched_files() == []


def _doc(folder: str, text: str) -> Document:
    page = Page(0, 100, 100, "p.png", [Block("text", (0, 0, 1, 1), text)], status="done")
    return Document(source="", name=folder, pages=[page], folder=folder)


def test_search_scope():
    index = Index.from_documents(
        [_doc("hr", "سياسة الإجازة السنوية للموظفين"), _doc("fin", "الإجازة المالية والميزانية")]
    )
    assert {h.doc_folder for h in index.search("الإجازة")} == {"hr", "fin"}
    index.scope = {"hr"}
    assert {h.doc_folder for h in index.search("الإجازة")} == {"hr"}
    index.scope = set()
    assert index.search("الإجازة") == []
    index.scope = None
    assert len(index.search("الإجازة")) == 2
