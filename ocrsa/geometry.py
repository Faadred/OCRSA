"""Where the rows and columns of a table sit on the page image, so the app can highlight one cell or row.

OCR models give one box per block, not per cell. Inside a table's box we look for the lines between rows and
columns: ruled lines (dark runs across most of the box) and white gaps (no ink). The strongest n-1 of them,
not too close together, split the box into n rows; the same across for columns. Works for ruled tables and for
the whitespace-aligned ones in financial statements; a dark-mode image is inverted first. When too few lines are
found, the box is split evenly, so a highlight always lands roughly in the right place.

    rows, cols = table_bands(image, bbox, n_rows, n_cols)   # [(y0, y1)...], [(x0, x1)...] in image pixels
    cell_rect(rows, cols, row, col, rowspan, colspan, rtl=True)   # column 0 = rightmost when rtl
"""

from __future__ import annotations

import itertools
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

INK = 170  # grey level below which a pixel counts as ink (coloured rules included, light row shading not)
RULE = 0.5  # a line with ink across this share of the box is a ruled line
GAP = 0.004  # ... and with at most this share, white space


def _profile(img: Image.Image, axis: int) -> list[float]:
    """Share of ink per row (axis=0) or per column (axis=1)."""
    w, h = img.size
    ink = img.point(lambda p: 255 if p < INK else 0)
    # Box-shrinking to one pixel wide (tall) averages each row (column): its share of ink, fast and exact.
    line = ink.resize((1, h) if axis == 0 else (w, 1), Image.Resampling.BOX)
    return [v / 255 for v in line.tobytes()]


def _separators(profile: list[float], n: int, min_gap: float) -> list[float]:
    """Positions of the n-1 best separators: ruled lines first, then the widest white gaps."""
    size = len(profile)
    cands = []  # (strength, centre)
    i = 0
    while i < size:
        kind = "rule" if profile[i] >= RULE else "gap" if profile[i] <= GAP else ""
        j = i
        while (
            j + 1 < size
            and kind
            and ((kind == "rule" and profile[j + 1] >= RULE) or (kind == "gap" and profile[j + 1] <= GAP))
        ):
            j += 1
        if kind and i > 2 and j < size - 3:  # not the box's own edges
            length = j - i + 1
            # A ruled line is thin; a thick dark run is content (a dense text row, a filled header), not a line.
            if kind == "rule" and length > max(6, size * 0.012):
                i = j + 1
                continue
            cands.append(((1000 if kind == "rule" else 0) + length, (i + j) / 2))
        i = j + 1
    chosen: list[float] = []
    for _, centre in sorted(cands, reverse=True):
        if len(chosen) == n - 1:
            break
        if all(abs(centre - c) >= min_gap for c in chosen):
            chosen.append(centre)
    return sorted(chosen)


def _bands(profile: list[float], n: int) -> list[tuple[float, float]]:
    size = len(profile)
    if n <= 1 or size < n * 4:
        return [(size * k / n, size * (k + 1) / n) for k in range(max(n, 1))]
    seps = _separators(profile, n, min_gap=0.3 * size / n)
    if len(seps) < n - 1:  # not enough lines found: even split
        return [(size * k / n, size * (k + 1) / n) for k in range(n)]
    edges = [0.0, *seps, float(size)]
    return list(itertools.pairwise(edges))


def table_bands(
    image: Image.Image,
    bbox: tuple[float, float, float, float],
    n_rows: int,
    n_cols: int,
    header_rows: int = 0,
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Row bands (y0, y1) and column bands (x0, x1) of a table, in image pixels, left to right / top to bottom."""
    x0, y0, x1, y1 = (round(v) for v in bbox)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(image.width, max(x1, x0 + 1)), min(image.height, max(y1, y0 + 1))
    crop = image.crop((x0, y0, x1, y1)).convert("L")
    if sum(crop.resize((60, 60)).tobytes()) / 3600 < 100:  # dark mode: light text on dark
        crop = ImageOps.invert(crop)
    scale, small = 1.0, crop  # full resolution: thin rules and narrow gaps survive
    rows = _bands(_profile(small, 0), n_rows)
    # Columns from the body only: merged header cells would hide the gaps between columns.
    if 0 < header_rows < n_rows:
        top = round(rows[header_rows][0])
        body = small.crop((0, top, small.width, small.height))
    else:
        body = small
    cols = _bands(_profile(body, 1), n_cols)
    return (
        [(y0 + a / scale, y0 + b / scale) for a, b in rows],
        [(x0 + a / scale, x0 + b / scale) for a, b in cols],
    )


def cell_rect(
    rows: list[tuple[float, float]],
    cols: list[tuple[float, float]],
    row: int,
    col: int,
    rowspan: int = 1,
    colspan: int = 1,
    rtl: bool = True,
) -> tuple[float, float, float, float]:
    """Box (x0, y0, x1, y1) of a cell. Grid column 0 is the first one read: the rightmost when rtl."""
    n = len(cols)
    r0, r1 = max(0, min(row, len(rows) - 1)), max(0, min(row + rowspan - 1, len(rows) - 1))
    picks = [n - 1 - k if rtl else k for k in range(col, col + colspan) if 0 <= k < n] or [0]
    xs = [cols[k] for k in picks]
    return (min(a for a, _ in xs), rows[r0][0], max(b for _, b in xs), rows[r1][1])


@lru_cache(maxsize=64)
def cached_bands(image_path: str, bbox: tuple, n_rows: int, n_cols: int, header_rows: int):
    with Image.open(Path(image_path)) as im:
        return table_bands(im.convert("RGB"), bbox, n_rows, n_cols, header_rows)
