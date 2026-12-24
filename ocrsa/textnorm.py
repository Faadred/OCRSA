"""Arabic text normalization, Markdown-to-plain conversion and table parsing.

Used by the eval scorer, and later by the pipeline itself. Normalization levels:

- "raw":   Unicode NFC + whitespace cleanup only.
- "light": also NFKC (folds presentation forms such as U+FE8E back to normal letters), removes
           diacritics (tashkeel), tatweel and invisible direction marks, and maps Eastern Arabic digits
           to 0-9. This is the default for scoring: these differences don't change what the text says.
- "loose": also folds letter variants that OCR systems (and people) mix up: alef forms -> ا,
           ى -> ي, ة -> ه, and drops punctuation. Use it to see how many errors are "only spelling".
"""

from __future__ import annotations

import html
import re
import unicodedata

LEVELS = ("raw", "light", "loose")


def _char_class(*ranges: tuple[int, int]) -> re.Pattern[str]:
    """Regex character class from code point ranges (keeps invisible characters out of the source)."""
    return re.compile("[" + "".join(re.escape(chr(a)) + "-" + re.escape(chr(b)) for a, b in ranges) + "]")


# Harakat, superscript alef, Quranic annotation marks.
_DIACRITICS = _char_class(
    (0x064B, 0x0652), (0x0670, 0x0670), (0x06D6, 0x06DC), (0x06DF, 0x06E8), (0x06EA, 0x06ED)
)
_TATWEEL = chr(0x0640)
# Bidi controls, zero-width characters, BOM, soft hyphen, Arabic letter mark.
_INVISIBLE = _char_class(
    (0x200B, 0x200F), (0x202A, 0x202E), (0x2066, 0x2069), (0xFEFF, 0xFEFF), (0x00AD, 0x00AD), (0x061C, 0x061C)
)
_DIGITS = str.maketrans(
    {**{0x0660 + i: str(i) for i in range(10)}, **{0x06F0 + i: str(i) for i in range(10)}}
)
# Arabic thousands/decimal separators -> ASCII, so Arabic-written "12,345.6" equals the ASCII form.
_SEPARATORS = str.maketrans({0x066C: ",", 0x066B: "."})
_LOOSE_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه"})
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
# Spaces, tabs, no-break space and the other Unicode space characters.
_SPACES = re.compile(
    _char_class(
        (0x20, 0x20), (0x09, 0x09), (0xA0, 0xA0), (0x2000, 0x200A), (0x202F, 0x202F), (0x3000, 0x3000)
    ).pattern
    + "+"
)


def normalize(text: str, level: str = "light") -> str:
    """Normalize text for comparison. Keeps line breaks; collapses other whitespace."""
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}, expected one of {LEVELS}")
    text = unicodedata.normalize("NFC", text)
    if level in ("light", "loose"):
        text = unicodedata.normalize("NFKC", text)
        text = _DIACRITICS.sub("", text).replace(_TATWEEL, "")
        text = _INVISIBLE.sub("", text)
        text = text.translate(_DIGITS).translate(_SEPARATORS)
    if level == "loose":
        text = text.translate(_LOOSE_LETTERS)
        text = _PUNCT.sub(" ", text)
    lines = (_SPACES.sub(" ", line).strip() for line in text.replace("\r\n", "\n").split("\n"))
    return "\n".join(line for line in lines if line)


# ---------------------------------------------------------------- Markdown -> plain text

_MD_SEPARATOR_ROW = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_MD_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
_MD_BULLET = re.compile(r"^\s*[-*+]\s+(?=\S)")
_MD_EMPHASIS = re.compile(r"(\*\*|__|\*|_|`)(?=\S)(.+?)(?<=\S)\1")
_HTML_TAG = re.compile(r"<[^>]+>")
_HTML_CELL_END = re.compile(r"</t[dh]\s*>", re.IGNORECASE)
_HTML_ROW_END = re.compile(r"</tr\s*>|<br\s*/?>", re.IGNORECASE)


def to_plain(text: str) -> str:
    """Turn Markdown/HTML output into plain text lines, so CER compares words, not markup.

    Each table cell becomes its own line, so a table written in mirrored column order (common for Arabic)
    reads the same once line order is ignored; the table score judges the structure separately. Bullet markers ("- ") are dropped;
    numbered markers ("1.", "أ-") are kept because numbered clauses are real document text.
    """
    text = _HTML_CELL_END.sub("\n", text)
    text = _HTML_ROW_END.sub("\n", text)
    text = _HTML_TAG.sub(" ", text)
    text = html.unescape(text)
    out = []
    for line in text.split("\n"):
        if _MD_SEPARATOR_ROW.match(line):
            continue
        line = _MD_BULLET.sub("", _MD_HEADING.sub("", line))
        if "|" in line:
            line = "\n".join(cell.strip() for cell in line.strip().strip("|").split("|"))
        line = _MD_EMPHASIS.sub(r"\2", line)
        out.append(line)
    return "\n".join(out)


# ---------------------------------------------------------------- tables

Table = list[list[str]]


def parse_tables(text: str) -> list[Table]:
    """Find Markdown pipe tables and HTML <table>s; return each as a list of rows of cell strings.

    HTML colspan cells are repeated across the columns they span, matching our reference convention.
    """
    tables: list[Table] = []
    tables.extend(_parse_html_tables(text))
    text = re.sub(r"<table.*?</table>", "\n", text, flags=re.IGNORECASE | re.DOTALL)
    current: Table = []
    for line in text.split("\n"):
        stripped = line.strip()
        if _MD_SEPARATOR_ROW.match(line):
            continue  # "|---|---|" belongs to the table it's in
        if stripped.startswith("|") or stripped.count("|") >= 2:
            current.append([c.strip() for c in stripped.strip("|").split("|")])
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables


def _parse_html_tables(text: str) -> list[Table]:
    tables = []
    for tmatch in re.finditer(r"<table.*?</table>", text, flags=re.IGNORECASE | re.DOTALL):
        rows = []
        for rmatch in re.finditer(r"<tr.*?>(.*?)</tr>", tmatch.group(0), flags=re.IGNORECASE | re.DOTALL):
            row = []
            for cmatch in re.finditer(
                r"<t([dh])([^>]*)>(.*?)</t\1>", rmatch.group(1), flags=re.IGNORECASE | re.DOTALL
            ):
                span = re.search(r'colspan\s*=\s*"?(\d+)', cmatch.group(2), flags=re.IGNORECASE)
                cell = html.unescape(_HTML_TAG.sub(" ", cmatch.group(3))).strip()
                row.extend([cell] * (int(span.group(1)) if span else 1))
            rows.append(row)
        if rows:
            tables.append(rows)
    return tables


_NUMBER = re.compile(r"\(?[-−]?\d[\d,]*(?:\.\d+)?\)?%?")


def numbers(text: str) -> list[str]:
    """All number tokens in (already normalized) text, e.g. '300,799', '(17,432)', '23.3', '2020'."""
    return [m.group(0).replace("−", "-") for m in _NUMBER.finditer(text)]
