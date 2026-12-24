"""Surya OCR 2 (datalab-to), full-page mode: one request per page returns every block with label and box.

Prompt, image sizing and output format follow surya-ocr (Apache-2.0 code): the prompt wording is the model's
training-time contract. Model weights: Datalab's modified OpenRAIL-M licence, free for research, personal use
and startups under $5M funding/revenue.

Our eval (212 public Arabic pages): 94.5 % in the app (official pipeline 94.1 %), the best of the open models we
tested. `SuryaTuned` is the same model fine-tuned by OCRSA (train/README.md, trial 3).
"""

from __future__ import annotations

import os
import re

from bs4 import BeautifulSoup
from PIL import Image

from ..document import Block
from ..server import LlamaServer
from .base import Engine, EngineFiles, drop_repeats, mean_prob, scale_to_fit

PROMPT = (
    "OCR this image to HTML. Each block is a div with data-label and data-bbox "
    "(x0 y0 x1 y1, normalized 0-1000)."
)
MAX_TOKENS = 12288
# Greedy first; a reading that ends in a loop (the same row or phrase until the token cap) is asked again at a
# higher temperature, up to 3 times. This is what surya-ocr's own client does on every request
# (openai_client.chat_completions_batch: temperature +0.2 per retry, top_p 0.95). Without it, 3 of the first 100
# misraj pages looped and lost 40-60 points each: the whole app-vs-official gap (eval/README.md).
ATTEMPTS = ((0.0, None), (0.2, 0.95), (0.4, 0.95), (0.6, 0.95))
_END_MARKERS = ("<|im_end!>", "<|im_end|>", "<|endoftext|>")
_DIV_TAG = re.compile(r"<(/?)div\b[^>]*?(/?)>", re.IGNORECASE)

LABELS = {
    "Caption": "caption", "Footnote": "footnote", "Equation-Block": "formula", "List-Group": "list",
    "Page-Header": "page_header", "Page-Footer": "page_footer", "Image": "picture", "Figure": "picture",
    "Diagram": "picture", "Chemical-Block": "formula", "Section-Header": "section_header", "Table": "table",
    "Text": "text", "Complex-Block": "text", "Code-Block": "text", "Form": "form",
    "Table-Of-Contents": "table", "Bibliography": "text", "Title": "title", "Blank-Page": "other",
}  # fmt: skip


class Surya2(Engine):
    id = "surya2"
    name = "Surya OCR 2"
    files = EngineFiles("datalab-to/surya-ocr-2-gguf", "surya-2.gguf", "surya-2-mmproj.gguf", size_mb=1470)
    license = "Free for personal use, research and startups under $5M (Datalab OpenRAIL-M)"
    commercial = False  # weights: not for companies over $5M revenue/funding
    accuracy_note = "The original model: 94.5 % on public Arabic pages"
    parallel = 8  # 8 slots: ~15 % faster than 4 on the 4090, same output; 16 is slower (eval/SPEED.md)
    ctx_per_slot = 20480  # biggest page (~8k image tokens) + up to 12k output must fit one slot
    server_args = ("--jinja", "--special", "--alias", "datalab-to/surya-ocr-2")

    def read_page(self, server: LlamaServer, image: Image.Image) -> list[Block]:
        sent = scale_to_fit(image.convert("RGB"))
        failed: list[list[Block]] = []
        for temperature, top_p in ATTEMPTS:
            extra = {"top_p": top_p} if top_p else None
            out = server.chat(
                sent,
                PROMPT,
                max_tokens=MAX_TOKENS,
                temperature=temperature,
                logprobs=self.confidence,
                extra=extra,
            )
            raw = _strip_end_marker(out.text)
            blocks = drop_repeats(parse_blocks(raw, image.size, out.token_logprobs))
            if not blocks and raw.strip():  # unparseable output: keep the text rather than lose the page
                blocks = [
                    Block(
                        "text",
                        (0, 0, *image.size),
                        raw.strip(),
                        mean_prob([lp for _, lp in out.token_logprobs]),
                    )
                ]
            if not is_looping(raw):
                return blocks
            failed.append(blocks)
        return max(failed, key=_distinct_chars)  # every attempt looped: keep the one that read the most


def is_looping(text: str) -> bool:
    """True when the output ends in the same piece of text repeated over and over (a decoding loop), also when
    the last 50 characters are a half-written copy (surya-ocr's retry test, `_should_retry`), or when whole blocks
    or table rows come back again and again (a loop too long for that test: misraj 3a5f0320 wrote the same four
    headings 48 times each)."""
    return _ends_in_repeat(text) or (len(text) > 50 and _ends_in_repeat(text[:-50])) or _repeated_units(text)


_BBOX_ATTR = re.compile(r'\sdata-bbox="[^"]*"')
_UNIT_SPLIT = re.compile(r"(?=<(?:div|tr|p|li)\b)|<br\s*/?>")  # blocks, rows, paragraphs; not single cells
_TAG = re.compile(r"<[^>]+>")


def _repeated_units(text: str, times: int = 12, min_chars: int = 15) -> bool:
    """A block, row or paragraph with real text (>= min_chars letters/digits) written `times` or more times. 12:
    a multi-table statement legitimately repeats its unit row 9 times (alinma_fs_p12); the loop had 48."""
    counts: dict[str, int] = {}
    for unit in _UNIT_SPLIT.split(_BBOX_ATTR.sub("", text)):
        words = _TAG.sub(" ", unit).split()
        if len("".join(words)) < min_chars:
            continue
        key = " ".join(words)
        counts[key] = counts.get(key, 0) + 1
        if counts[key] >= times:
            return True
    return False


def _plausible_chart(html: str) -> bool:
    """A chart read as a table, unless it looks invented: hundreds of rows, or one value filling most cells
    (KITAB 0025: a scatter plot with no printed numbers came back as 1,077 cells of '1.5')."""
    cells = [c.get_text(strip=True) for c in BeautifulSoup(html, "html.parser").find_all(["td", "th"])]
    filled = [c for c in cells if c]
    if not filled or html.lower().count("<tr") > 60:
        return False
    top = max(filled.count(c) for c in set(filled))
    return not (len(filled) >= 20 and top > len(filled) / 2)


def _ends_in_repeat(text: str, base_repeats: int = 4, window: int = 500, scaling: float = 3.0) -> bool:
    """surya-ocr's `detect_repeat_token` (Apache-2.0, from chandra): for each tail length 1..250 chars, count
    identical copies back to back; short pieces need more copies (a 1-char piece 16, a long one 4)."""
    for n in range(1, window // 2 + 1):
        tail = text[-n:]
        if len(tail) < n:
            break
        need = int(base_repeats * (1 + scaling / n))
        copies, pos = 0, len(text) - n
        while pos >= 0 and text[pos : pos + n] == tail:
            copies += 1
            pos -= n
            if copies > need:
                return True
    return False


def _distinct_chars(blocks: list[Block]) -> int:
    """How much a reading says, counting each distinct line once (a looped row of empty cells adds nothing)."""
    lines = {line.strip() for b in blocks for line in b.text.splitlines()}
    return sum(len(line) for line in lines)


def _strip_end_marker(text: str) -> str:
    stripped = text.rstrip()
    for marker in _END_MARKERS:
        if stripped.endswith(marker):
            return stripped[: -len(marker)].rstrip()
    return text


def _token_spans(raw: str, tokens: list[tuple[str, float]]) -> list[tuple[int, float]]:
    """(start offset in raw text, logprob) per token, by walking the token texts through the output."""
    spans, pos = [], 0
    for tok, lp in tokens:
        if not tok:
            continue
        found = raw.find(tok, pos)
        if found == -1 or found - pos > 8:  # token text not where expected (special token stripped etc.)
            found = pos
        spans.append((found, lp))
        pos = found + len(tok)
    return spans


def _top_level_div_starts(text: str) -> list[int]:
    """Offsets where each top-level <div> opens (nested divs don't count), in order."""
    starts, depth = [], 0
    for m in _DIV_TAG.finditer(text):
        closing, self_closing = m.group(1), m.group(2)
        if closing:
            depth = max(0, depth - 1)
        elif not self_closing:
            if depth == 0:
                starts.append(m.start())
            depth += 1
    return starts


def parse_blocks(raw: str, page_size: tuple[int, int], tokens: list[tuple[str, float]]) -> list[Block]:
    """Top-level <div data-label=... data-bbox="x0 y0 x1 y1"> blocks (0-1000 coordinates) -> Blocks."""
    text = re.sub(r"^```[a-zA-Z]*\n|\n```\s*$", "", raw.strip())
    starts = _top_level_div_starts(text) + [len(text)]
    spans = _token_spans(text, tokens)
    w, h = page_size
    blocks = []
    for i, div in enumerate(BeautifulSoup(text, "html.parser").find_all("div", recursive=False)):
        label, bbox = div.get("data-label"), div.get("data-bbox")
        if not label or not bbox:
            continue
        try:
            x0, y0, x1, y1 = (float(v) for v in bbox.replace(",", " ").split())
        except ValueError:
            continue
        for tag in div.find_all(attrs={"data-bbox": True}):
            del tag["data-bbox"]
        for tag in div.find_all(attrs={"data-label": True}):
            del tag["data-label"]
        lo, hi = (starts[i], starts[i + 1]) if i + 1 < len(starts) else (len(text), len(text))
        conf = mean_prob([lp for off, lp in spans if lo <= off < hi])
        kind = LABELS.get(str(label), "text")
        html = "".join(str(c) for c in div.contents).strip()
        if kind == "picture":
            # A chart read as data (OCRSA's tuned model writes a chart's printed values as a table inside its
            # Figure): keep it as a table card, to copy and save like any table. Anything else in a picture is
            # dropped: plain pictures (<img/>), descriptions of photos (not text on the page), invented tables.
            if "<table" in html.lower() and _plausible_chart(html):
                kind = "table"
            else:
                html = ""
        if kind != "picture" and not BeautifulSoup(html, "html.parser").get_text(strip=True):
            continue  # empty text block
        box = (x0 / 1000 * w, y0 / 1000 * h, x1 / 1000 * w, y1 / 1000 * h)
        blocks.append(Block(kind, box, html, conf))
    return blocks


class _EnvRepoFiles:
    """Descriptor yielding EngineFiles whose repo comes dynamically from an env var."""

    def __init__(self, env_var: str, model: str, mmproj: str, size_mb: int, default_repo: str = "") -> None:
        self.env_var = env_var
        self.model = model
        self.mmproj = mmproj
        self.size_mb = size_mb
        self.default_repo = default_repo

    def __get__(self, obj, objtype=None) -> EngineFiles:
        raw = os.environ.get(self.env_var)
        repo = self.default_repo if raw is None else raw.strip()
        return EngineFiles(repo, self.model, self.mmproj, size_mb=self.size_mb)


class SuryaTuned(Surya2):
    """Surya 2 fine-tuned by OCRSA (trial 5): LoRA on synthetic Saudi-style pages, statistics pages with
    charts, and real pages read by the original model. Public Arabic pages 94.6 % (original 94.5), and it
    writes a chart's printed values as a table (GASTAT chart page 62 -> 86). Same prompt and licence; only
    the weights differ. Downloads from `datasets/Faadred/OCRSA-Models/models/ocrsa/` (or `OCRSA_MODEL_REPO`)."""

    id = "surya2_ocrsa"
    name = "OCRSA · Charts"
    # Reads tables better than dots.mocr, and re-reading would lose its chart tables: public pages 94.8 alone,
    # 94.4 with table pages re-read by dots.mocr.
    route_tables = False
    files = _EnvRepoFiles(
        "OCRSA_MODEL_REPO",
        "surya-2.gguf",
        "surya-2-mmproj.gguf",
        size_mb=1470,
        default_repo="Faadred/OCRSA-Models",
    )
    accuracy_note = (
        "Fine-tuned on Saudi documents & charts: reads chart values as Excel tables (94.6% public Arabic)"
    )
