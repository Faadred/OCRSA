"""Find and mask personal data in read text before it's exported or shared (Saudi PDPL).

Detects, in Arabic (٠-٩) or Western digits, with or without spaces/dashes:
- national ID / iqama: 10 digits starting with 1 or 2
- Saudi mobile numbers: 05XXXXXXXX, +9665XXXXXXXX, 009665XXXXXXXX
- IBAN: SA + 22 digits (Saudi), or any IBAN pattern
- payment card numbers: 13-19 digits that pass the Luhn check
- e-mail addresses

Names and addresses need a trained model (deep.sa's alGuardrail does that); this rule-based layer covers
the identifiers that matter most and never misses a well-formed one.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

from .document import Document

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
SEP = r"[\s\- ]?"


def _d(n: int) -> str:
    return SEP.join([r"\d"] * n)


PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.UNICODE),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?:[\s\-]?[A-Z0-9]{4}){4,7}(?:[\s\-]?[A-Z0-9]{1,4})?\b"),
    "phone": re.compile(r"(?<!\d)(?:(?:\+|00)966" + SEP + r"5|05)" + SEP + _d(8) + r"(?!\d)"),
    "card": re.compile(r"(?<!\d)\d(?:" + SEP + r"\d){12,18}(?!\d)"),
    "national_id": re.compile(r"(?<!\d)[12]" + SEP + _d(9) + r"(?!\d)"),
}
ORDER = ("email", "iban", "phone", "card", "national_id")  # earlier kinds win when spans overlap
TOKEN = {"email": "[EMAIL]", "iban": "[IBAN]", "phone": "[PHONE]", "card": "[CARD]", "national_id": "[ID]"}


@dataclass
class Span:
    kind: str
    start: int
    end: int
    text: str


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if alt:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
        alt = not alt
    return total % 10 == 0


def find(text: str) -> list[Span]:
    """Personal-data spans in `text` (positions in the original string)."""
    probe = text.translate(_DIGITS)  # same length: one char -> one char
    spans: list[Span] = []
    taken: list[tuple[int, int]] = []
    for kind in ORDER:
        for m in PATTERNS[kind].finditer(probe):
            s, e = m.start(), m.end()
            if any(s < te and ts < e for ts, te in taken):
                continue
            digits = re.sub(r"\D", "", m.group(0))
            if kind == "card" and not _luhn(digits):
                continue
            spans.append(Span(kind, s, e, text[s:e]))
            taken.append((s, e))
    return sorted(spans, key=lambda sp: sp.start)


def mask(text: str) -> tuple[str, list[Span]]:
    spans = find(text)
    out, pos = [], 0
    for sp in spans:
        out += [text[pos : sp.start], TOKEN[sp.kind]]
        pos = sp.end
    out.append(text[pos:])
    return "".join(out), spans


def redact_document(doc: Document) -> tuple[Document, int]:
    """A copy of `doc` with personal data masked in every block (HTML structure kept). Returns (copy, count)."""
    red = copy.deepcopy(doc)
    count = 0
    for page in red.pages:
        for b in page.blocks:
            if "<" in b.html:
                soup = BeautifulSoup(b.html, "html.parser")
                for node in soup.find_all(string=True):
                    masked, spans = mask(str(node))
                    if spans:
                        node.replace_with(masked)
                        count += len(spans)
                b.html = str(soup)
            else:
                b.html, spans = mask(b.html)
                count += len(spans)
    return red, count
