"""Search every read document in the library: Arabic-aware keyword search with BM25 ranking.

Each hit is one block (paragraph, table, heading…) with its document, page and section path, so the app can
jump straight to it and an assistant can cite it. A first step toward alRetrieval-style search; meaning-based
search (embeddings) can be added on top later.

Arabic matching: diacritics, tatweel and letter variants are folded (أإآٱ→ا, ى→ي, ة→ه, ؤ→و, ئ→ي), Eastern
digits become 0-9, and common prefixes are stripped (و، ف، ب، ل، ك، ال، وال، بال، لل…) so "والمصرف" finds
"المصرف" and "مصرف". Words that don't match exactly fall back to near matches (one letter off), for typos.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .document import Document
from .loader import library_dir
from .textnorm import normalize

_PREFIXES = ("وبال", "وال", "بال", "فال", "كال", "لل", "ال", "و", "ف", "ب", "ل", "ك")
_SUFFIXES = ("هما", "كما", "ها", "هم", "كم", "نا", "ات", "ون", "ين", "ان", "ه", "ي", "ك")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def stem(word: str) -> str:
    """Light Arabic stemmer: strip one common prefix and one suffix, keeping at least 3 letters."""
    for p in _PREFIXES:
        if word.startswith(p) and len(word) - len(p) >= 3:
            word = word[len(p) :]
            break
    for s in _SUFFIXES:
        if word.endswith(s) and len(word) - len(s) >= 3:
            word = word[: -len(s)]
            break
    return word


def tokens(text: str) -> list[str]:
    folded = normalize(text, "loose").translate(str.maketrans({"ؤ": "و", "ئ": "ي"})).lower()
    return [stem(w) for w in _WORD.findall(folded)]


@dataclass
class Hit:
    doc_folder: str
    doc_name: str
    page: int  # 0-based
    block: int
    label: str
    section: str  # nearest heading above the block on that page, "" if none
    snippet: str
    score: float
    row: int = -1  # table row of the hit (grid row), -1 if the block isn't a table


@dataclass
class _Entry:
    doc_folder: str
    doc_name: str
    page: int
    block: int
    label: str
    section: str
    text: str
    terms: Counter
    row: int = -1
    context: str = ""  # table rows: the table's caption and header row (a row alone rarely says what it is)


def _table_rows(block) -> list[tuple[int, str]]:
    """(grid row, text) per non-empty row of the block's first table, cells in reading order joined by " · ".
    Rows of further tables in the same block follow, numbered on."""
    from .tables import html_to_grids

    out, offset = [], 0
    for g in html_to_grids(block.html):
        for r in range(g.rows):
            cells = [c.text.replace("\n", " ") for c in sorted(g.cells, key=lambda c: c.col) if c.row == r]
            text = " · ".join(c for c in cells if c.strip())
            if text.strip():
                out.append((offset + r, text))
        offset += g.rows
    return out or [(-1, block.text)]


WORD_WEIGHT = 0.2  # weight of word matches next to meaning (cosine); tuned on eval/retrieval_questions.json


def _doc_entries(doc: Document) -> list[_Entry]:
    entries: list[_Entry] = []
    for page in doc.pages:
        section = ""
        caption = ""  # the short text just before a table ("الجدول (3) - غرامات صيد …")
        for i, b in enumerate(page.blocks):
            if b.label == "picture":
                continue
            text = b.text
            heading = b.label in ("title", "section_header")
            if heading:
                section = text.split("\n")[0][:120]
            # Tables: one entry per row (cells joined), so a hit is the row with its numbers. The row
            # number is kept, so opening the hit can highlight that row on the page. Each row carries
            # the table's caption and header row, so "1,500,000" is known to be a fine for mammals.
            pieces = _table_rows(b) if b.is_table else [(-1, text)]
            context = ""
            if b.is_table and len(pieces) > 1:
                context = "\n".join(x for x in (caption, pieces[0][1]) if x)
            for row, piece in pieces:
                # Like alRetrieval: indexed together with the heading it sits under, so a paragraph
                # that never repeats its section's name is still found by it.
                extra = (context if row != pieces[0][0] else caption) if b.is_table else ""
                # Words: heading + passage. The row's table context goes to meaning search only (in
                # word search it made every row of a table match the header's words: 47 -> 43 % top-1).
                parts = (None if heading else section, piece)
                terms = Counter(tokens("\n".join(x for x in parts if x)))
                if terms:
                    entry = _Entry(doc.folder, doc.name, page.index, i, b.label, section, piece, terms)
                    entry.row, entry.context = row, extra
                    entries.append(entry)
            # A short text right before a table is usually its caption; a heading keeps the last one.
            if heading:
                continue
            caption = text[:200] if not b.is_table and len(text) < 200 else ""
    return entries


class Index:
    """In-memory BM25 index over block texts. Rebuild with `Index.from_library()`; cheap for thousands of pages."""

    k1, b = 1.4, 0.75

    def __init__(self, entries: list[_Entry]):
        self.entries = entries
        self.meaning = None  # embed.Meaning: when set, search blends word and meaning results
        # Document folders to search in (a library folder or the documents the user ticked); None = all.
        # Ask finds its passages through `search`, so it follows the same scope.
        self.scope: set[str] | None = None
        self.df: Counter = Counter()
        for e in entries:
            self.df.update(e.terms.keys())
        self.avg_len = sum(sum(e.terms.values()) for e in entries) / max(1, len(entries))
        self.vocab_by_len: dict[int, set[str]] = defaultdict(set)
        for term in self.df:
            self.vocab_by_len[len(term)].add(term)

    @classmethod
    def from_documents(cls, docs: list[Document]) -> Index:
        entries: list[_Entry] = []
        for doc in docs:
            entries.extend(_doc_entries(doc))
        return cls(entries)

    @classmethod
    def from_library(cls, folder: Path | None = None) -> Index:
        import sqlite3

        from . import store

        try:
            return cls(store.sync_and_load(folder))
        except (sqlite3.Error, OSError, ValueError):
            docs = []
            for f in sorted((folder or library_dir()).glob("*/document.json")):
                try:
                    docs.append(Document.load(f.parent))
                except (OSError, ValueError, TypeError, KeyError):
                    continue
            return cls.from_documents(docs)

    def _expand(self, term: str) -> list[str]:
        """The term itself, or vocabulary words one edit away (typos) when it's not in the index."""
        if term in self.df or len(term) < 4:
            return [term]
        near = []
        for n in (len(term) - 1, len(term), len(term) + 1):
            near += [w for w in self.vocab_by_len.get(n, ()) if _one_edit(term, w)]
        return near or [term]

    def search(self, query: str, limit: int = 20) -> list[Hit]:
        """Best passages for the query: word matches (BM25), blended with meaning matches when `meaning` is set.

        Blend = cosine similarity + WORD_WEIGHT x (BM25 / best BM25) x (share of the query's words the passage
        has)². The coverage factor keeps a stray matching word (an English "bank" in a bilingual page) from
        pulling a passage up, while exact terms (codes, names, numbers) still count. Measured on 30 questions
        (eval/retrieval_eval.py): top-5 97 % vs 60 % words only and 93 % meaning only; plain rank fusion was
        worse at putting the right page first."""
        q_terms = [t for t in tokens(query) if t]
        allowed = self._allowed()
        if allowed is not None and not allowed.any():
            return []
        words = self._bm25(q_terms, 50 if self.meaning else limit, allowed) if q_terms else []
        if self.meaning is None:
            return [self._hit(self.entries[i], sc, q_terms) for i, sc in words[:limit]]
        try:
            meaning = self.meaning.rank(query, 50, only=allowed)
        except Exception:  # noqa: BLE001 - the search model stopped: word results still work
            meaning = []
        fused: dict[int, float] = defaultdict(float)
        for i, cos in meaning:
            fused[i] += cos
        top = words[0][1] if words else 1.0
        wanted = [set(self._expand(t)) for t in dict.fromkeys(q_terms)]
        for i, sc in words:
            terms = self.entries[i].terms
            have = sum(1 for alts in wanted if alts & terms.keys()) / max(1, len(wanted))
            fused[i] += WORD_WEIGHT * (sc / top) * have**2
        best = sorted(fused.items(), key=lambda kv: -kv[1])[:limit]
        return [self._hit(self.entries[i], round(sc * 100, 1), q_terms) for i, sc in best]

    def _allowed(self):
        """Boolean mask over entries for the scope (numpy array), or None when everything is searched."""
        if self.scope is None:
            return None
        import numpy as np

        return np.fromiter((e.doc_folder in self.scope for e in self.entries), bool, len(self.entries))

    def _bm25(self, q_terms: list[str], limit: int, allowed=None) -> list[tuple[int, float]]:
        if not self.entries:
            return []
        n = len(self.entries)  # word statistics stay library-wide: a folder's scores mean the same as before
        scores: dict[int, float] = defaultdict(float)
        for qt in q_terms:
            for term in self._expand(qt):
                df = self.df.get(term, 0)
                if not df:
                    continue
                idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
                for i, e in enumerate(self.entries):
                    if allowed is not None and not allowed[i]:
                        continue
                    tf = e.terms.get(term)
                    if tf:
                        length = sum(e.terms.values())
                        scores[i] += (
                            idf
                            * tf
                            * (self.k1 + 1)
                            / (tf + self.k1 * (1 - self.b + self.b * length / self.avg_len))
                        )
        return sorted(scores.items(), key=lambda kv: -kv[1])[:limit]

    def _hit(self, e: _Entry, score: float, q_terms: list[str]) -> Hit:
        return Hit(
            e.doc_folder,
            e.doc_name,
            e.page,
            e.block,
            e.label,
            e.section,
            snippet(e.text, q_terms),
            score,
            e.row,
        )


def _one_edit(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diffs = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diffs) == 1 or (
            len(diffs) == 2
            and diffs[1] == diffs[0] + 1
            and a[diffs[0]] == b[diffs[1]]
            and a[diffs[1]] == b[diffs[0]]
        )
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    for i in range(len(long_)):
        if long_[:i] + long_[i + 1 :] == short:
            return True
    return False


def snippet(text: str, q_terms: list[str], width: int = 180) -> str:
    """A short piece of `text` around the first word that matches the query."""
    flat = " ".join(text.split())
    words = flat.split(" ")
    for i, w in enumerate(words):
        if tokens(w) and tokens(w)[0] in q_terms:
            start = max(0, i - 8)
            piece = " ".join(words[start : start + 30])
            return ("… " if start else "") + piece[:width] + (" …" if len(piece) > width else "")
    return flat[:width] + (" …" if len(flat) > width else "")
