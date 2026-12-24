"""Nuqta-Arabic-OCR 4B (SalahALHaismawi, Apache-2.0): a Qwen3.5-4B Arabic OCR model, read the way its own `nuqta-ocr`
library reads a document page (markdown mode, github.com/SalahAlHaismawi/nuqta-ocr, src/nuqta/*.py, Apache-2.0):

* pages are shown at the model's training size, 2.4 MP (smaller page-shaped images enlarged, larger ones capped);
* greedy decoding with thinking off, up to 8,192 new tokens;
* a reading that loops is read again at the page's native size, and runaway repetition is trimmed.

The app's default engine since 2026-11-06. Our eval (eval/run_app_engine.py nuqta4b, run app_nuqta4b2): 95.2 % on the
212 public Arabic pages (OCRSA's tuned Surya 94.6), 94.2 on the 78 Saudi pages (93.1), best at tables, 99.2 on the
Alinma bank statement. Two-column pages are read twice (a column was sometimes left out: see `two_columns`).
Still left out: English words inside logos (GASTAT, SAMA headers).

The model writes Markdown with HTML tables and no layout boxes. Blocks are cut from the Markdown (headings, paragraphs,
lists, tables) and their boxes are estimated from the page image (`estimate_boxes`): the printed lines are found and
shared out in reading order by how much text each block has. Good on single-column pages; on two-column pages the
boxes are rough (they still keep the reading order and the right part of the page height).
"""

from __future__ import annotations

import html
import io
import re

from PIL import Image

from ..document import Block
from ..server import LlamaServer
from .base import Engine, EngineFiles, mean_prob

PROMPT = (
    "Convert this document to Markdown: headings, paragraphs, lists and tables in reading order. Include only the "
    "diacritics visible in the image."
)
MAX_NEW_TOKENS = 8192
TRAIN_PIXELS = 2_400_000
PAGE_MIN_SHORT_SIDE = 450
PAGE_MAX_ASPECT = 2.0


class Nuqta4B(Engine):
    id = "nuqta4b"
    name = "Nuqta-Arabic-OCR 4B"
    files = EngineFiles(
        "SalahALHaismawi/Nuqta-Arabic-OCR-4B-GGUF",
        "nuqta-ocr-4b-Q8_0.gguf",
        "nuqta-ocr-4b-mmproj-f16.gguf",
        5256,
    )
    license = "Open (Apache-2.0): free for any use, including commercial"
    accuracy_note = "95.2 % on public Arabic pages, best at tables and bank statements"
    parallel = 4
    ctx_per_slot = 12288
    # Speed (Alinma statement, 15 pages, 2026-11-06): 94 s, of which ~25 % is the per-token confidence (llama-server
    # sorts the whole 248k vocabulary for each token's logprob). Tried: 8 slots (no gain), speculative decoding
    # (--spec-type ngram-mod 68 s / draft-mtp 71 s, but only by predicting second readings from first ones: once
    # table pages skip the second reading, 61 s with or without it, so it's off).
    server_args = ("--image-max-tokens", "4096", "--reasoning", "off")
    route_tables = False  # better at tables than dots.mocr (public table F1 54 vs 47)

    def read_page(self, server: LlamaServer, image: Image.Image) -> list[Block]:
        image = image.convert("RGB")
        text, tokens = self._ask(server, prepare(image))
        if looped(text):
            text, tokens = self._ask(server, plain(image))
        # it sometimes reads one column and stops: read again at another size. Not when the reading is mostly table:
        # a financial table's wide column gaps look like a gutter, and no such page gained from a second reading.
        if two_columns(image) and table_share(text) < TABLE_PAGE:
            second, second_tokens = self._ask(server, _scale_to(image, SECOND_PIXELS))
            if not looped(second) and found_more(second, text):
                text, tokens = second, second_tokens
        blocks = markdown_blocks(trim_loops(text), text, tokens)
        estimate_boxes(image, blocks)
        return blocks

    def _ask(self, server: LlamaServer, image: Image.Image) -> tuple[str, list[tuple[str, float]]]:
        out = server.chat(
            image, PROMPT, max_tokens=MAX_NEW_TOKENS, temperature=0.0, logprobs=self.confidence,
            extra={"chat_template_kwargs": {"enable_thinking": False}},
        )  # fmt: skip
        return clean(out.text), out.token_logprobs


class Nuqta4BLite(Nuqta4B):
    """Q4_K_M quantization of Nuqta 4B (Apache-2.0): fits comfortably on 6-8 GB GPUs."""

    id = "nuqta4b_q4"
    name = "Nuqta-Arabic-OCR 4B (Q4)"
    files = EngineFiles(
        "SalahALHaismawi/Nuqta-Arabic-OCR-4B-GGUF",
        "nuqta-ocr-4b-Q4_K_M.gguf",
        "nuqta-ocr-4b-mmproj-f16.gguf",
        3572,
    )
    accuracy_note = "Compact 4B (Q4) Arabic OCR for 6-8 GB graphics cards"


class Nuqta08B(Nuqta4B):
    """The 0.8B sibling (Apache-2.0), same reading policy: for small graphics cards. Our eval (eval/run_llamacpp.py
    nuqta08b): public 93.8, Saudi 78 93.1, ~2.6 GB of GPU memory, ~0.9 s/page on the 4090 (CPU only: ~28 s/page)."""

    id = "nuqta08b"
    name = "Nuqta-Arabic-OCR 0.8B"
    files = EngineFiles(
        "SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF",
        "nuqta-ocr-0.8b-Q8_0.gguf",
        "nuqta-ocr-0.8b-mmproj-f16.gguf",
        1028,
    )
    accuracy_note = "93.8 % on public Arabic pages; for small graphics cards (~3 GB)"


class Nuqta08BLite(Nuqta08B):
    """Q4_K_M quantization of Nuqta 0.8B (Apache-2.0): smallest commercial-safe engine for laptops & CPU."""

    id = "nuqta08b_q4"
    name = "Nuqta-Arabic-OCR 0.8B (Q4)"
    files = EngineFiles(
        "SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF",
        "nuqta-ocr-0.8b-Q4_K_M.gguf",
        "nuqta-ocr-0.8b-mmproj-f16.gguf",
        765,
    )
    accuracy_note = "Ultra-light 0.8B (Q4) Arabic OCR (~730 MB); runs on normal laptops & CPU"


# ---------------------------------------------------------------- the library's input and loop policy


def _scale_to(im: Image.Image, pixels: int) -> Image.Image:
    k = (pixels / (im.width * im.height)) ** 0.5
    return im.resize((max(32, int(im.width * k)), max(32, int(im.height * k))), Image.Resampling.LANCZOS)


def is_page(im: Image.Image) -> bool:
    w, h = im.size
    return max(w, h) / max(min(w, h), 1) <= PAGE_MAX_ASPECT and min(w, h) >= PAGE_MIN_SHORT_SIDE


def prepare(im: Image.Image) -> Image.Image:
    """A page smaller than 2.4 MP is enlarged to it; anything larger is capped; crops keep their size."""
    area = im.width * im.height
    if (is_page(im) and area < TRAIN_PIXELS) or area > TRAIN_PIXELS:
        return _scale_to(im, TRAIN_PIXELS)
    return im


def plain(im: Image.Image) -> Image.Image:
    """The retry's input: native size, only capped."""
    return _scale_to(im, TRAIN_PIXELS) if im.width * im.height > TRAIN_PIXELS else im


def png_bytes(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)
_FENCE = re.compile(r"^```\w*\n?|\n?```$")
_CHAR_RUN = re.compile(r"([^\s<])\1{199,}")
_CYCLE = re.compile(r"(.{8,200}?)(?:\s*\1){2,}", re.DOTALL)
LOOP_CHARS = 200  # a reading that loses more than this to trim_loops counts as looped
END_REPEATS = 5
RUNAWAY_REPEATS = 20
LINE_REPEATS = 10


def clean(text: str) -> str:
    text = _THINK.sub("", text or "")
    return _FENCE.sub("", text.strip()).strip()


def trim_loops(text: str) -> str:
    """Runaway repetition only: a span repeated to the very end (5+) or anywhere 20+ times keeps one copy, a run of
    200+ identical characters keeps one, a long line seen 10+ times is kept once. Real repeats stay."""
    text = _CHAR_RUN.sub(r"\1", text)

    def cut(m):
        unit = m.group(1)
        if not unit.replace("<", "").strip():  # MRZ filler
            return m.group(0)
        reps = len(m.group(0)) / max(len(unit), 1)
        at_end = m.end() >= len(m.string.rstrip()) - 1
        return unit if ((at_end and reps >= END_REPEATS) or reps >= RUNAWAY_REPEATS) else m.group(0)

    prev = None
    while prev != text:
        prev = text
        text = _CYCLE.sub(cut, text)
    lines = text.split("\n")
    keys = [re.sub(r"\s+", " ", line).strip() for line in lines]
    count: dict[str, int] = {}
    for k in keys:
        count[k] = count.get(k, 0) + 1
    seen, out = set(), []
    for line, k in zip(lines, keys):
        if len(k) >= 40 and count[k] >= LINE_REPEATS and k in seen:
            continue
        seen.add(k)
        out.append(line)
    return "\n".join(out)


def looped(text: str) -> bool:
    return len(text) - len(trim_loops(text)) > LOOP_CHARS


# ---------------------------------------------------------------- two-column pages: a column left out

# On pages with two columns side by side Nuqta now and then reads one column and stops: the English half of the
# Rajhi agreement p02 (score 47), an Arabic column of Umm al-Qura gazette pages (68, 84). The same page read at
# another size usually comes back whole (97, 91, 94); which size fails is random (Rajhi p03 dropped its English at
# 1.6 MP but not at 2.4). So two-column pages are read twice and the second reading is kept only when it clearly
# has more text. On the 24 two-column pages of the eval sets (2026-11-06) that fixed 4 pages and changed no other;
# the other 93 % of pages are read once, as before.
SECOND_PIXELS = 1_600_000
MORE_RATIO, MORE_LETTERS = 1.10, 100
_LETTER = re.compile(r"[A-Za-z؀-ۿ]")


def letters(text: str) -> int:
    return len(_LETTER.findall(re.sub(r"<[^>]+>", " ", text)))


TABLE_PAGE = (
    0.5  # share of the letters inside tables above which a page counts as a table page (Alinma: 0.71-0.81)
)


def table_share(text: str) -> float:
    tables = "".join(m.group(0) for m in _TABLE.finditer(text))
    return letters(tables) / max(letters(text), 1)


def found_more(second: str, first: str) -> bool:
    """The second reading has clearly more text: 10 % and 100 letters more (one-word differences don't count)."""
    a, b = letters(first), letters(second)
    return b >= a * MORE_RATIO and b >= a + MORE_LETTERS


def two_columns(image: Image.Image) -> bool:
    """Text in two columns side by side: a blank gutter in the middle third that runs the whole height of the text,
    with plenty of ink on both sides."""
    import numpy as np

    g = image.convert("L")
    k = 800 / max(g.size)
    g = g.resize((max(1, round(g.width * k)), max(1, round(g.height * k))))
    a = np.asarray(g)
    paper = int(np.median(a))
    if paper < 128:  # dark mode
        a, paper = 255 - a, 255 - paper
    ink = a < max(40, paper - 70)
    w = ink.shape[1]
    rows = np.flatnonzero(ink.sum(axis=1) >= 2)
    if len(rows) < 20 or w < 100:
        return False
    body = ink[rows[0] : rows[-1] + 1]
    col = body[body.any(axis=1)].mean(axis=0)  # per pixel column: share of text rows inked there
    n = max(1, w // 100)
    col = np.convolve(col, np.ones(n) / n, mode="same")
    lo, hi = int(w * 0.35), int(w * 0.65)
    gx = int(np.argmin(col[lo:hi])) + lo
    left, right = body[:, :gx].sum(), body[:, gx:].sum()
    if min(left, right) < 0.3 * (left + right):
        return False
    fill = min(np.median(col[int(w * 0.1) : gx]), np.median(col[gx : int(w * 0.9)]))
    return fill > 0.04 and col[gx] < 0.15 * fill


# ---------------------------------------------------------------- Markdown -> blocks

_TABLE = re.compile(r"<table\b.*?</table>", re.DOTALL | re.IGNORECASE)
_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+•]|\d+[.)]|[٠-٩]+[.)-])\s+")
_PIPE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_INLINE_OK = re.compile(r"&lt;(/?)(b|i|u|sup|sub|strong|em|br)\s*/?&gt;", re.IGNORECASE)


def inline_html(text: str) -> str:
    """Markdown text -> safe HTML: everything escaped (a stray "<" stays text), **bold** kept, a few inline tags
    the model writes (<u>, <sup>, <br>) kept, line breaks as <br/>."""
    out = html.escape(text, quote=False)
    out = _INLINE_OK.sub(lambda m: f"<{m.group(1)}{m.group(2).lower()}>", out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return out.replace("\n", "<br/>")


def pipe_table(lines: list[str]) -> str:
    """A Markdown pipe table -> <table> (first row as header when a --- row follows it)."""
    rows = [ln.strip().strip("|").split("|") for ln in lines if not _PIPE_SEP.match(ln)]
    has_head = len(lines) > 1 and _PIPE_SEP.match(lines[1]) is not None
    out = ["<table>"]
    for i, cells in enumerate(rows):
        tag = "th" if has_head and i == 0 else "td"
        out.append("<tr>" + "".join(f"<{tag}>{inline_html(c.strip())}</{tag}>" for c in cells) + "</tr>")
    out.append("</table>")
    return "".join(out)


def _segments(text: str) -> list[tuple[str, str]]:
    """(kind, source) pieces in order: "table" for each <table>…</table>, "md" for the Markdown between them."""
    out, pos = [], 0
    for m in _TABLE.finditer(text):
        if text[pos : m.start()].strip():
            out.append(("md", text[pos : m.start()]))
        out.append(("table", m.group(0)))
        pos = m.end()
    if text[pos:].strip():
        out.append(("md", text[pos:]))
    return out


def _md_blocks(md: str) -> list[tuple[str, str, str]]:
    """(label, html, source text) per heading, paragraph, list or pipe table."""
    out: list[tuple[str, str, str]] = []
    para: list[str] = []
    kind = ""

    def flush():
        nonlocal para, kind
        if para:
            src = "\n".join(para)
            if kind == "pipe":
                out.append(("table", pipe_table(para), src))
            elif kind == "list":
                items = [_LIST_ITEM.sub(lambda m: "• " if m.group(0).strip()[0] in "-*+•" else m.group(0), ln)
                         for ln in para]  # fmt: skip
                out.append(("list", inline_html("\n".join(i.strip() for i in items)), src))
            else:
                out.append(("text", inline_html("\n".join(ln.strip() for ln in para)), src))
        para, kind = [], ""

    for line in md.split("\n"):
        if not line.strip():
            flush()
            continue
        h = _HEADING.match(line)
        if h:
            flush()
            level = min(len(h.group(1)) + 1, 6)
            out.append(("section_header", f"<h{level}>{inline_html(h.group(2).strip())}</h{level}>", line))
            continue
        this = "pipe" if line.lstrip().startswith("|") else "list" if _LIST_ITEM.match(line) else "text"
        if para and this != kind and not (kind == "list" and this == "text" and line.startswith((" ", "\t"))):
            flush()
        if not para:
            kind = this
        para.append(line)
    flush()
    return out


def markdown_blocks(text: str, raw: str = "", tokens: list[tuple[str, float]] | None = None) -> list[Block]:
    """Blocks from the model's Markdown, each with the mean probability of the tokens that wrote it (when the
    block's text can be found in `raw`, the output the tokens came from), else the page's."""
    pieces: list[tuple[str, str, str]] = []
    for kind, src in _segments(text):
        if kind == "table":
            pieces.append(("table", src.strip(), src))
        else:
            pieces.extend(_md_blocks(src))
    spans = _token_offsets(raw, tokens or [])
    page_conf = mean_prob([lp for _, lp in spans])
    blocks, pos = [], 0
    for label, body, src in pieces:
        conf = page_conf
        start = raw.find(src.strip()[:40], pos) if raw and src.strip() else -1
        if start >= 0:
            end = start + len(src.strip())
            conf = mean_prob([lp for off, lp in spans if start <= off < end]) or page_conf
            pos = end
        blocks.append(Block(label, (0.0, 0.0, 0.0, 0.0), body, conf))
    return [b for b in blocks if b.text.strip()]


def _token_offsets(raw: str, tokens: list[tuple[str, float]]) -> list[tuple[int, float]]:
    spans, pos = [], 0
    for tok, lp in tokens:
        if not tok:
            continue
        found = raw.find(tok, pos)
        if found == -1 or found - pos > 8:
            found = pos
        spans.append((found, lp))
        pos = found + len(tok)
    return spans


# ---------------------------------------------------------------- boxes from the page image


def text_lines(image: Image.Image) -> list[tuple[int, int, int, int]]:
    """Printed lines as (x0, y0, x1, y1), top to bottom: rows with dark pixels, grouped, with their ink extent."""
    import numpy as np

    g = image.convert("L")
    scale = min(1.0, 1200 / max(g.height, 1))
    if scale < 1:
        g = g.resize((max(1, round(g.width * scale)), max(1, round(g.height * scale))))
    a = np.asarray(g)
    h, w = a.shape
    ink = a < max(40, int(np.median(a)) - 70)  # clearly darker than the paper
    counts = ink.sum(axis=1)
    min_ink = max(2, w // 200)
    rows: list[tuple[int, int] | None] = []
    for y in range(h):
        if counts[y] >= min_ink:
            xs = np.flatnonzero(ink[y])
            rows.append((int(xs[0]), int(xs[-1])))
        else:
            rows.append(None)
    lines, y = [], 0
    while y < h:
        if rows[y] is None:
            y += 1
            continue
        y0, x0, x1 = y, rows[y][0], rows[y][1]
        gap = 0
        while y < h and gap <= 1:
            if rows[y] is None:
                gap += 1
            else:
                gap = 0
                x0, x1 = min(x0, rows[y][0]), max(x1, rows[y][1])
            y += 1
        y1 = y - gap
        if y1 - y0 >= 2:
            lines.append((x0, y0, x1 + 1, y1))
    k = 1 / scale
    return [(round(a * k), round(b * k), round(c * k), round(d * k)) for a, b, c, d in lines]


def estimate_boxes(image: Image.Image, blocks: list[Block]) -> None:
    """Give each block a box: the page's printed lines are shared out in reading order, each block taking a share of
    the lines' total width in proportion to its text length (at least one line). Without lines, the whole page."""
    if not blocks:
        return
    lines = text_lines(image)
    if not lines:
        for b in blocks:
            b.bbox = (0.0, 0.0, float(image.width), float(image.height))
        return
    widths = [max(1, x1 - x0) for x0, _, x1, _ in lines]
    total_w = sum(widths)
    sizes = [max(1, len(b.text)) for b in blocks]
    total_s = sum(sizes)
    i, used_w, done_s = 0, 0, 0
    for n, (b, s) in enumerate(zip(blocks, sizes)):
        done_s += s
        start = min(i, len(lines) - 1)
        left = len(blocks) - n - 1  # keep a line for every block still to come, when there are enough
        last = max(start, len(lines) - 1 - left)
        target = total_w * done_s / total_s
        j = start
        used_w += widths[j]
        while j < last and used_w + widths[j + 1] / 2 <= target:
            j += 1
            used_w += widths[j]
        chosen = lines[start : j + 1]
        b.bbox = (
            float(min(c[0] for c in chosen)), float(chosen[0][1]),
            float(max(c[2] for c in chosen)), float(chosen[-1][3]),
        )  # fmt: skip
        i = j + 1
