"""ATHR-OCR-v1 0.8B (saai-sa, CC BY-NC 4.0): Qwen3.5 0.8B Arabic + bilingual document OCR model.

Fine-tuned from OvisOCR3 for Arabic print, photographed pages, tables (HTML), formulas (LaTeX), manuscripts,
and handwriting while keeping strong English/multilingual parsing. ~0.6-0.9 GB weights + ~0.2 GB vision
projector, so it runs comfortably on normal laptops, small GPUs, and CPU.

Licence: CC BY-NC 4.0 (free for non-commercial / personal / research use). Hidden when OCRSA_COMMERCIAL=1.
"""

from __future__ import annotations

import re

from PIL import Image

from ..document import Block
from ..server import LlamaServer
from .base import Engine, EngineFiles
from .nuqta import clean, estimate_boxes, looped, markdown_blocks, plain, prepare, trim_loops

# From saai-sa/ATHR-OCR-v1 prompts/document_markdown.txt
DOCUMENT_MARKDOWN_PROMPT = (
    "Extract all readable content from the image in natural human reading order and output the result as a "
    "single Markdown document. For charts or images, represent them using an HTML image tag: "
    '<img src="images/bbox_{left}_{top}_{right}_{bottom}.jpg" />, where left, top, right, bottom are '
    "bounding box coordinates scaled to [0, 1000). Format formulas as LaTeX. Format tables as HTML: "
    "<table>...</table>. Transcribe all other text as standard Markdown. Preserve the original text without "
    "translation or paraphrasing."
)

MAX_NEW_TOKENS = 8192
_IMG_TAG = re.compile(
    r'<img\b[^>]*?src\s*=\s*["\'][^"\']*?bbox_(\d+)_(\d+)_(\d+)_(\d+)\.[a-zA-Z0-9]+["\'][^>]*?/?>',
    re.IGNORECASE,
)


class Athr08B(Engine):
    id = "athr08b"
    name = "ATHR-OCR-v1 0.8B"
    files = EngineFiles(
        "mradermacher/ATHR-OCR-v1-GGUF",
        "ATHR-OCR-v1.Q8_0.gguf",
        "ATHR-OCR-v1.mmproj-f16.gguf",
        1017,
    )
    license = "Open research (CC BY-NC 4.0): free for non-commercial use"
    commercial = False
    accuracy_note = "0.8B Arabic + bilingual OCR, strong tables & handwriting; runs on laptops (~2-4 GB)"
    render_dpi = 200
    parallel = 4
    ctx_per_slot = 8192
    server_args = ("--image-max-tokens", "4096", "--reasoning", "off")
    route_tables = False

    def read_page(self, server: LlamaServer, image: Image.Image) -> list[Block]:
        image = image.convert("RGB")
        text, tokens = self._ask(server, prepare(image))
        if looped(text):
            text, tokens = self._ask(server, plain(image))
        return parse_athr_output(trim_loops(text), text, image, tokens)

    def _ask(self, server: LlamaServer, image: Image.Image) -> tuple[str, list[tuple[str, float]]]:
        out = server.chat(
            image,
            DOCUMENT_MARKDOWN_PROMPT,
            max_tokens=MAX_NEW_TOKENS,
            temperature=0.0,
            logprobs=self.confidence,
            extra={"chat_template_kwargs": {"enable_thinking": False}},
        )
        return clean(out.text), out.token_logprobs


class Athr08BLite(Athr08B):
    """Q4_K_M quantization of ATHR-OCR-v1 0.8B: smallest Arabic + bilingual option for normal laptops & CPU."""

    id = "athr08b_q4"
    name = "ATHR-OCR-v1 0.8B (Q4)"
    files = EngineFiles(
        "mradermacher/ATHR-OCR-v1-GGUF",
        "ATHR-OCR-v1.Q4_K_M.gguf",
        "ATHR-OCR-v1.mmproj-Q8_0.gguf",
        652,
    )
    accuracy_note = "Ultra-light 0.8B (Q4) Arabic + bilingual OCR (~652 MB); runs on normal laptops & CPU"


def parse_athr_output(
    text: str, raw: str, image: Image.Image, tokens: list[tuple[str, float]] | None = None
) -> list[Block]:
    """Parse ATHR Markdown output, turning `<img src="images/bbox_l_t_r_b.jpg" />` tags into real-bbox picture
    blocks and estimating boxes only for text/table blocks that lack coordinates."""
    w, h = image.size
    blocks: list[Block] = []
    pos = 0
    for m in _IMG_TAG.finditer(text):
        before = text[pos : m.start()].strip()
        if before:
            blocks.extend(markdown_blocks(before, raw, tokens))
        l, t, r, b = (int(m.group(i)) for i in range(1, 5))
        l, r = max(0, min(l, 1000)), max(0, min(r, 1000))
        t, b = max(0, min(t, 1000)), max(0, min(b, 1000))
        if r > l and b > t:
            box = (l / 1000.0 * w, t / 1000.0 * h, r / 1000.0 * w, b / 1000.0 * h)
            blocks.append(Block("picture", box, ""))
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        blocks.extend(markdown_blocks(tail, raw, tokens))

    # Estimate boxes ONLY for blocks without coordinates (preserve real picture bboxes).
    need_boxes = [b for b in blocks if b.bbox == (0.0, 0.0, 0.0, 0.0)]
    if need_boxes:
        estimate_boxes(image, need_boxes)
    return blocks
