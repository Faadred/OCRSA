"""HTML tables (as OCR models write them) -> a grid of cells, with merged-cell spans kept.

Excel and Word need a real grid: every row the same width, a cell spanning 2 columns or 3 rows recorded once
with its span. Numbers in Arabic financial tables ("(17,432)", "1,504", "٢٣٫٣٪") become real numbers for Excel.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

_SERIAL = {"م", "#", "ر", "ت", "رقم", "الرقم", "مسلسل", "التسلسل", "no", "s/n", "sr"}  # serial-number headers
_DASHES = re.compile(r"[-–—_.\s]+")  # "-" for zero / nothing
_DIGITS_ONLY = re.compile(r"[\d\s,.\-/:()%٪٫٬]*\d[\d\s,.\-/:()%٪٫٬]*")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٬٫", "01234567890123456789,.")


@dataclass
class Cell:
    text: str
    row: int
    col: int
    rowspan: int = 1
    colspan: int = 1
    header: bool = False


@dataclass
class Grid:
    rows: int
    cols: int
    cells: list[Cell] = field(default_factory=list)  # only the top-left cell of each merged area

    def matrix(self) -> list[list[str]]:
        """Plain rows x cols text; merged areas repeat their text in every position they cover."""
        m = [["" for _ in range(self.cols)] for _ in range(self.rows)]
        for c in self.cells:
            for r in range(c.row, c.row + c.rowspan):
                for k in range(c.col, c.col + c.colspan):
                    if r < self.rows and k < self.cols:
                        m[r][k] = c.text
        return m

    def mirrored(self) -> Grid:
        """Same table with columns in the opposite order (first column becomes the last)."""
        cells = [
            Cell(c.text, c.row, self.cols - c.col - c.colspan, c.rowspan, c.colspan, c.header)
            for c in self.cells
        ]
        return Grid(self.rows, self.cols, cells)

    def is_left_to_right(self) -> bool:
        """True when the model wrote the table in visual left-to-right order (Arabic tables read right-to-left:
        serial number and row labels first).

        Signs, strongest first: a serial-number header ("م", "#", "الرقم") at one end; a column counting 1, 2,
        3… at one end; labels in the last column and numbers or blanks in the first (financial tables). Anything
        else (text in both end columns) is left as the model wrote it.
        """
        if self.cols < 2:
            return False
        m = self.matrix()
        head = [c.strip().lower().strip(".:") for c in m[0]]
        first, last = head[0] in _SERIAL, head[-1] in _SERIAL
        if first != last:
            return last
        header_rows = {c.row for c in self.cells if c.header} or {0}
        body = [row for r, row in enumerate(m) if r not in header_rows] or m
        # Section rows spanning the whole width ("الموجودات") put their text in both end columns: not a sign.
        body = [row for row in body if not (row[0].strip() and row[0] == row[-1])] or body
        first, last = _counts_up([row[0] for row in body]), _counts_up([row[-1] for row in body])
        if first != last:
            return last
        # Financial tables: labels in the last column, amounts (or blanks) in the first.
        return (
            _label_share([row[-1] for row in body]) >= 0.5 and _label_share([row[0] for row in body]) <= 0.3
        )


def _counts_up(cells: list[str]) -> bool:
    """A serial-number column: whole numbers going up by one (1, 2, 3 or 13, 14, 15), at least 3 of them."""
    nums = [to_number(c) for c in cells if c.strip()]
    if len(nums) < 3 or not all(isinstance(n, int) for n in nums):
        return False
    return all(b - a == 1 for a, b in itertools.pairwise(nums))


def _label_share(cells: list[str]) -> float:
    """Share of the cells holding words (row labels), not numbers, dates or nothing."""
    if not cells:
        return 0.0

    def label(c: str) -> bool:  # codes like "HFV083" count as labels; amounts and dates don't
        c = c.strip()
        return bool(c) and to_number(c) is None and not _DIGITS_ONLY.fullmatch(c) and not _DASHES.fullmatch(c)

    return sum(1 for c in cells if label(c)) / len(cells)


def grid_to_html(grid: Grid) -> str:
    """Back to an HTML table, spans kept (used after the user edits cells)."""
    import html as html_lib

    by_pos = {(c.row, c.col): c for c in grid.cells}
    rows = []
    for r in range(grid.rows):
        cells = []
        for k in range(grid.cols):
            c = by_pos.get((r, k))
            if c is None:
                continue  # covered by a merged cell, or empty position
            tag = "th" if c.header else "td"
            attrs = (f' rowspan="{c.rowspan}"' if c.rowspan > 1 else "") + (
                f' colspan="{c.colspan}"' if c.colspan > 1 else ""
            )
            text = html_lib.escape(c.text).replace("\n", "<br/>")
            cells.append(f"<{tag}{attrs}>{text}</{tag}>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return "<table>" + "".join(rows) + "</table>"


def html_to_grids(html: str, rtl: bool = True) -> list[Grid]:
    """Tables in `html` as grids. With rtl=True a table written in visual left-to-right order is flipped, so
    column 0 is always the first column an Arabic reader reads (the rightmost)."""
    soup = BeautifulSoup(html, "html.parser")
    grids = [g for t in soup.find_all("table") if (g := _table_to_grid(t)).rows]
    return [g.mirrored() if rtl and g.is_left_to_right() else g for g in grids]


def _cell_text(td) -> str:
    for br in td.find_all("br"):
        br.replace_with("\n")
    return "\n".join(line.strip() for line in td.get_text().split("\n") if line.strip())


def _span(td, attr: str) -> int:
    try:
        return max(1, min(100, int(str(td.get(attr, "1")).strip() or 1)))
    except ValueError:
        return 1


def _table_to_grid(table) -> Grid:
    occupied: set[tuple[int, int]] = set()
    cells: list[Cell] = []
    rows = [tr for tr in table.find_all("tr") if tr.find_parent("table") is table]
    for r, tr in enumerate(rows):
        col = 0
        for td in tr.find_all(["td", "th"], recursive=False):
            while (r, col) in occupied:
                col += 1
            rs, cs = _span(td, "rowspan"), _span(td, "colspan")
            cells.append(Cell(_cell_text(td), r, col, rs, cs, td.name == "th"))
            for dr in range(rs):
                for dc in range(cs):
                    occupied.add((r + dr, col + dc))
            col += cs
    if not cells:
        return Grid(0, 0)
    n_rows = max(r for r, _ in occupied) + 1
    n_cols = max(c for _, c in occupied) + 1
    return Grid(n_rows, n_cols, cells)


_NUMBER = re.compile(r"^\(?[-−]?\s*[\d,]*\.?\d+\s*\)?\s*%?$")
_DOWN = ("▼", "▾", "↓", "⬇")  # decrease markers in statistics tables and charts
_UP = ("▲", "▴", "↑", "⬆")


def to_number(text: str) -> float | int | None:
    """'(17,432)' -> -17432, '1,504' -> 1504, '23.3%' -> 0.233, '٢٠٢٠' -> 2020; anything else -> None.

    Dates like 2020/03/31 or 1441/11/25 stay text. A down arrow beside a number means a decrease, as statistics
    reports print it ('23.3▼' -> -23.3); an up arrow means an increase ('5.1▲' -> 5.1).
    """
    t = text.strip().translate(_ARABIC_DIGITS).replace("−", "-").replace("٪", "%")
    down = any(a in t for a in _DOWN)
    if down or any(a in t for a in _UP):
        t = t.strip("".join(_DOWN + _UP) + " ")
        if down and not t.startswith(("-", "(")):
            t = "-" + t
    if not t or not _NUMBER.match(t) or t.count(".") > 1:
        return None
    negative = t.startswith("(") and t.endswith(")") or t.lstrip("(").startswith("-")
    percent = t.endswith("%")
    digits = re.sub(r"[^\d.]", "", t)
    if not digits or digits == ".":
        return None
    value = float(digits) if "." in digits else int(digits)
    if percent:
        value = value / 100
    return -value if negative else value
