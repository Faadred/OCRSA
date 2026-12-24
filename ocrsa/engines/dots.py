"""dots.mocr (rednote-hilab), document-parsing mode: one request per page returns layout JSON with text.

Fully open (MIT). Our eval (212 public Arabic pages): 93.1 %, best at numbers (93.6 % found), but ~3x more
output than Surya because every block carries its box.
"""

from __future__ import annotations

import html
import json
import re

from PIL import Image

from ..document import Block
from ..server import LlamaServer
from .base import Engine, EngineFiles, drop_repeats, mean_prob, scale_to_fit

# Verbatim from rednote-hilab/dots.mocr dots_mocr/utils/prompts.py ("prompt_layout_all_en").
PROMPT = """Please output the layout information from the PDF image, including each layout element's bbox, its category, and the corresponding text content within the bbox.

1. Bbox format: [x1, y1, x2, y2]

2. Layout Categories: The possible categories are ['Caption', 'Footnote', 'Formula', 'List-item', 'Page-footer', 'Page-header', 'Picture', 'Section-header', 'Table', 'Text', 'Title'].

3. Text Extraction & Formatting Rules:
    - Picture: For the 'Picture' category, the text field should be omitted.
    - Formula: Format its text as LaTeX.
    - Table: Format its text as HTML.
    - All Others (Text, Title, etc.): Format their text as Markdown.

4. Constraints:
    - The output text must be the original text from the image, with no translation.
    - All layout elements must be sorted according to human reading order.

5. Final Output: The entire output must be a single JSON object.
"""

LABELS = {
    "Caption": "caption", "Footnote": "footnote", "Formula": "formula", "List-item": "list",
    "Page-footer": "page_footer", "Page-header": "page_header", "Picture": "picture",
    "Section-header": "section_header", "Table": "table", "Text": "text", "Title": "title",
}  # fmt: skip


class DotsMocr(Engine):
    id = "dots_mocr"
    name = "dots.mocr"
    files = EngineFiles(
        "prithivMLmods/dots.mocr-GGUF", "dots.mocr.Q8_0.gguf", "dots.mocr.mmproj-f16.gguf", 4420
    )
    license = "Fully open (MIT): free for any use, including commercial"
    accuracy_note = "93.1 % on public Arabic pages; best at numbers"
    parallel = 4
    ctx_per_slot = 16384

    def read_page(self, server: LlamaServer, image: Image.Image) -> list[Block]:
        # Pre-size to a 28-px grid ourselves so the returned pixel boxes refer to an image we know.
        sent = scale_to_fit(image.convert("RGB"), max_size=(2048, 1568))
        out = server.chat(sent, PROMPT, max_tokens=8192, temperature=0.0, logprobs=self.confidence)
        conf = mean_prob([lp for _, lp in out.token_logprobs])
        sx, sy = image.width / sent.width, image.height / sent.height
        blocks = []
        for item in parse_items(out.text):
            kind = LABELS.get(str(item.get("category")), "text")
            try:
                x0, y0, x1, y1 = (float(v) for v in item.get("bbox", [0, 0, 0, 0]))
            except (TypeError, ValueError):
                x0 = y0 = x1 = y1 = 0.0
            text = str(item.get("text") or "").strip()
            if kind != "picture" and not text:
                continue
            body = (
                ""
                if kind == "picture"
                else (text if kind == "table" or "<table" in text else markdown_to_html(text))
            )
            blocks.append(Block(kind, (x0 * sx, y0 * sy, x1 * sx, y1 * sy), body, conf))
        return drop_repeats(blocks)


def parse_items(raw: str) -> list[dict]:
    """The JSON list of elements; if it was cut off, recover the complete elements one by one."""
    raw = re.sub(r"^```(?:json)?\s*|\s*```\s*$", "", raw.strip())
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [data])
        return [d for d in data if isinstance(d, dict)]
    except json.JSONDecodeError:
        items = []
        for m in re.finditer(r"\{[^{}]*\}", raw):
            try:
                items.append(json.loads(m.group(0)))
            except json.JSONDecodeError:
                continue
        return items


def markdown_to_html(text: str) -> str:
    """The little Markdown dots writes (headings, bold, line breaks) -> HTML."""
    text = re.sub(r"^\s{0,3}#{1,6}\s+", "", text)
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    return escaped.replace("\n", "<br/>")
