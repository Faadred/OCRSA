"""Page-level OCR metrics.

Two families:

1. deep.sa's metric, reproduced so our numbers sit in the same table as theirs:
   text accuracy = 100 - CER, where CER = (wrong + missing reference characters) / reference characters,
   independent of line order, a page with no output = 0. Extra (inserted) text is NOT counted, as in
   their definition ("characters of the original text the system got wrong or dropped").

2. Our stricter and structure-aware metrics, which their number doesn't see:
   - strict CER: classic ordered edit distance (substitutions + deletions + insertions) / reference length
   - extra: inserted characters as % of reference (duplicated or invented text)
   - reading order: % of reference line pairs that come out in the right order
   - numbers: recall/precision of number tokens (a financial page lives or dies on these)
   - table cells: F1 over (row label, column position, value) triples, so merged or shifted columns count
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass

from rapidfuzz import fuzz
from rapidfuzz.distance import Levenshtein

from ocrsa.textnorm import normalize, numbers, parse_tables, to_plain

_MASK = "\x00"
_HAS_LETTER = re.compile(r"[^\W\d_]")
_MD_EMPHASIS = re.compile(r"\*\*|__")
_MIN_ORDER_LINE = 12  # lines shorter than this match too easily to say anything about order
_MIN_PLACE_LINE = 4  # table cells like "1,504" are short but distinctive


@dataclass
class PageScore:
    ref_chars: int
    accuracy: float  # deep.sa-style, 0-100, higher is better
    strict_cer: float  # %, lower is better
    extra: float  # % of reference length, lower is better
    reading_order: float | None  # 0-100
    num_recall: float | None  # 0-100
    num_precision: float | None  # 0-100
    table_f1: float | None  # 0-100, None when the reference page has no table

    def as_dict(self) -> dict:
        return asdict(self)


def _locate_lines(ref_flat: str, hyp_lines: list[str]) -> list[int]:
    """For each hypothesis line, where its text sits in the reference (character offset).

    Lines too short to place reliably ("2016", "12") or that don't match anything inherit the position
    of the line before them, so they stay next to their neighbours.
    """
    positions, prev = [], 0
    for line in hyp_lines:
        pos = prev
        if _MIN_PLACE_LINE <= len(line) <= len(ref_flat):
            # Repeated text ("30 يونيو" four times) should land on the next occurrence, not the first:
            # look after the previous line first, then fall back to the whole reference.
            rest = ref_flat[prev:]
            al = fuzz.partial_ratio_alignment(line, rest) if len(line) <= len(rest) else None
            if al is not None and al.score >= 85:
                pos = prev + al.dest_start
            elif (al := fuzz.partial_ratio_alignment(line, ref_flat)) is not None and al.score >= 60:
                pos = al.dest_start
        positions.append(pos)
        prev = pos
    return positions


def _order_score(hyp_lines: list[str], positions: list[int]) -> float | None:
    """% of pairs of (long enough) output lines that appear in the same order as in the reference."""
    pts = [p for line, p in zip(hyp_lines, positions) if len(line) >= _MIN_ORDER_LINE]
    if len(pts) < 3:
        return None
    good = total = 0
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            if pts[a] != pts[b]:
                total += 1
                good += pts[a] < pts[b]
    return 100.0 * good / total if total else None


def _drop_sparse_columns(table: list[list[str]], min_filled: float = 0.2) -> list[list[str]]:
    """Remove columns that are almost always empty (e.g. a 'note' column with one value).

    Otherwise a system that leaves such a column out would shift every cell after it, and the whole
    row would count as wrong for a harmless difference.
    """
    width = max((len(r) for r in table), default=0)
    rows = [r + [""] * (width - len(r)) for r in table]
    keep = [j for j in range(width) if sum(1 for r in rows if r[j].strip()) > min_filled * len(rows)]
    return [[r[j] for j in keep] for r in rows]


def _table_triples(tables, level: str) -> Counter:
    triples: Counter = Counter()
    for table in tables:
        for row in _drop_sparse_columns(table):
            # Markdown emphasis inside HTML cells ('**التخصص**', in some public refs) is markup, not text: without
            # this, no reading of those tables could ever match (every system scored 0 on 5 of 39 table pages).
            cells = [normalize(_MD_EMPHASIS.sub("", c), level).replace("\n", " ") for c in row]
            label_idx = next((k for k, c in enumerate(cells) if _HAS_LETTER.search(c)), None)
            label = cells[label_idx] if label_idx is not None else ""
            others = [c for k, c in enumerate(cells) if k != label_idx]
            for pos, value in enumerate(others):
                if value and value != label:
                    triples[(label, pos, value)] += 1
    return triples


def _hyp_triples(hyp_tables, ref_triples: Counter, level: str) -> Counter:
    """Triples of the output tables, each read in whichever column direction fits the reference better.

    Arabic tables get written either right-to-left (row label first, our reference convention) or in
    visual left-to-right order (label last). Both are consistent, so a fully mirrored table isn't an error.
    """
    total: Counter = Counter()
    for table in hyp_tables:
        as_is = _table_triples([table], level)
        mirrored = _table_triples([[list(reversed(row)) for row in table]], level)
        total += max(as_is, mirrored, key=lambda t: sum((t & ref_triples).values()))
    return total


def _f1(ref: Counter, hyp: Counter) -> float:
    if not ref:
        return 100.0 if not hyp else 0.0
    overlap = sum((ref & hyp).values())
    if overlap == 0:
        return 0.0
    p, r = overlap / sum(hyp.values()), overlap / sum(ref.values())
    return 100.0 * 2 * p * r / (p + r)


def score_page(ref_md: str, hyp_md: str, level: str = "light") -> PageScore:
    """Score one page. Both sides may be plain text, Markdown or HTML tables."""
    ref = normalize(to_plain(ref_md), level)
    hyp = normalize(to_plain(hyp_md), level)
    ref_flat = ref.replace("\n", " ")
    hyp_lines = hyp.split("\n") if hyp else []
    n = len(ref_flat) or 1

    # Strict: the output as it is, in its own order.
    strict_cer = 100.0 * Levenshtein.distance(ref_flat, " ".join(hyp_lines)) / n

    # deep.sa-style: put the output lines into reference order first, so line order can't cost anything,
    # then count only wrong + missing reference characters. Inserted characters are reported as "extra".
    if hyp_lines:
        positions = _locate_lines(ref_flat, hyp_lines)
        order = sorted(range(len(hyp_lines)), key=lambda k: (positions[k], k))
        # Line placement is fuzzy and can misplace a line, so also score the output in its own order and
        # keep the better result: ignoring order must never cost more than respecting it.
        errors, extra_chars = n, 0
        for candidate in (" ".join(hyp_lines[k] for k in order), " ".join(hyp_lines)):
            ops = Levenshtein.editops(ref_flat, candidate)
            e = sum(1 for op in ops if op.tag in ("replace", "delete"))
            if e < errors or (e == errors and extra_chars == 0):
                errors = e
                extra_chars = sum(
                    1 for op in ops if op.tag == "insert" and not candidate[op.dest_pos].isspace()
                )
        reading_order = _order_score(hyp_lines, positions)
    else:
        errors, extra_chars, reading_order = n, 0, None
    accuracy = max(0.0, 100.0 * (1 - errors / n))
    ref_letters = len(re.sub(r"\s+", "", ref)) or 1

    ref_nums, hyp_nums = Counter(numbers(ref)), Counter(numbers(hyp))
    overlap = sum((ref_nums & hyp_nums).values())
    num_recall = 100.0 * overlap / sum(ref_nums.values()) if ref_nums else None
    num_precision = 100.0 * overlap / sum(hyp_nums.values()) if hyp_nums else (None if not ref_nums else 0.0)

    ref_tables = parse_tables(ref_md)
    table_f1 = None
    if ref_tables:
        ref_triples = _table_triples(ref_tables, level)
        table_f1 = _f1(ref_triples, _hyp_triples(parse_tables(hyp_md), ref_triples, level))
    return PageScore(
        ref_chars=n,
        accuracy=round(accuracy, 2),
        strict_cer=round(strict_cer, 2),
        extra=round(100.0 * extra_chars / ref_letters, 2),
        reading_order=None if reading_order is None else round(reading_order, 1),
        num_recall=None if num_recall is None else round(num_recall, 1),
        num_precision=None if num_precision is None else round(num_precision, 1),
        table_f1=None if table_f1 is None else round(table_f1, 1),
    )
