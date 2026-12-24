"""Persistent SQLite cache for the library search index (`<library>/index.sqlite`).

Only documents whose `document.json` (mtime, size) changed are re-parsed and re-tokenized, so opening Search
or Ask on a large library stays fast. Falls back gracefully to full JSON scan if SQLite cannot write.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING

from .document import Document
from .loader import library_dir

if TYPE_CHECKING:
    from .search import _Entry

DB_NAME = "index.sqlite"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (
    folder TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    mtime REAL NOT NULL,
    size INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_folder TEXT NOT NULL,
    doc_name TEXT NOT NULL,
    page INTEGER NOT NULL,
    block INTEGER NOT NULL,
    label TEXT NOT NULL,
    section TEXT NOT NULL,
    row INTEGER NOT NULL,
    text TEXT NOT NULL,
    context TEXT NOT NULL,
    terms_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entries_folder ON entries(doc_folder);
"""


def sync_and_load(library: Path | None = None) -> list[_Entry]:
    """Incrementally sync `<library>/index.sqlite` against `*/document.json` and return all `_Entry` rows."""
    from .search import _doc_entries, _Entry

    lib = library or library_dir()
    if not lib.is_dir():
        return []
    db_path = lib / DB_NAME
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(_SCHEMA)
        existing = {
            row[0]: (row[1], row[2])
            for row in conn.execute("SELECT folder, mtime, size FROM docs").fetchall()
        }
        on_disk: dict[str, tuple[Path, float, int]] = {}
        for json_path in sorted(lib.glob("*/document.json")):
            try:
                st = json_path.stat()
            except OSError:
                continue
            on_disk[str(json_path.parent)] = (json_path.parent, st.st_mtime, st.st_size)

        removed = set(existing) - set(on_disk)
        for folder in removed:
            conn.execute("DELETE FROM entries WHERE doc_folder = ?", (folder,))
            conn.execute("DELETE FROM docs WHERE folder = ?", (folder,))

        changed = False
        for folder, (path, mtime, size) in on_disk.items():
            prev = existing.get(folder)
            if prev is not None and prev[0] == mtime and prev[1] == size:
                continue
            try:
                doc = Document.load(path)
            except (OSError, ValueError, TypeError, KeyError):
                continue
            conn.execute("DELETE FROM entries WHERE doc_folder = ?", (folder,))
            rows = [
                (
                    e.doc_folder,
                    e.doc_name,
                    e.page,
                    e.block,
                    e.label,
                    e.section,
                    e.row,
                    e.text,
                    e.context,
                    json.dumps(dict(e.terms), ensure_ascii=False),
                )
                for e in _doc_entries(doc)
            ]
            if rows:
                conn.executemany(
                    "INSERT INTO entries "
                    "(doc_folder, doc_name, page, block, label, section, row, text, context, terms_json) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
            conn.execute(
                "INSERT OR REPLACE INTO docs (folder, name, mtime, size) VALUES (?, ?, ?, ?)",
                (folder, doc.name, mtime, size),
            )
            changed = True

        if removed or changed:
            conn.commit()

        out: list[_Entry] = []
        for row in conn.execute(
            "SELECT doc_folder, doc_name, page, block, label, section, row, text, context, terms_json "
            "FROM entries ORDER BY doc_folder, page, block, row, id"
        ):
            doc_folder, doc_name, page, block, label, section, r_idx, text, context, terms_json = row
            e = _Entry(
                doc_folder, doc_name, page, block, label, section, text, Counter(json.loads(terms_json))
            )
            e.row, e.context = r_idx, context
            out.append(e)
        return out
    finally:
        conn.close()
