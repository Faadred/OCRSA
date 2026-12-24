"""What every OCR engine provides."""

from __future__ import annotations

import math
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .. import PROJECT_DIR, data_dir
from ..document import Block
from ..server import LlamaServer


@dataclass(frozen=True)
class EngineFiles:
    repo: str  # Hugging Face repo with the GGUF files
    model: str
    mmproj: str
    size_mb: int  # download size, for the UI


class Engine(ABC):
    id: str
    name: str
    files: EngineFiles
    license: str  # one line, shown to the user
    accuracy_note: str  # one line from our eval, shown to the user
    parallel: int = 4
    ctx_per_slot: int = 12288
    server_args: tuple[str, ...] = ()
    render_dpi: int = 192  # PDF pages are drawn at this resolution
    route_tables: bool = (
        True  # re-read table pages with the table engine (Settings); off when this one is better
    )
    confidence: bool = True  # ask the model how sure it is of each token (per-block confidence, orange boxes)
    commercial: bool = (
        True  # licence allows a paid product; False = hidden when OCRSA_COMMERCIAL=1 (a build to sell)
    )
    auto_deskew: bool = False  # straighten tilted scans before reading

    # ---- files
    def model_dir(self) -> Path:
        """Downloaded models live in data/models/<id>; the dev setup's models/gguf/<id> also counts."""
        for d in (data_dir() / "models" / self.id, PROJECT_DIR / "models" / "gguf" / self.id):
            if (d / self.files.model).exists() and (d / self.files.mmproj).exists():
                return d
        return data_dir() / "models" / self.id

    @property
    def installed(self) -> bool:
        d = self.model_dir()
        return (d / self.files.model).exists() and (d / self.files.mmproj).exists()

    def effective_parallel(self, cfg=None, hw=None) -> int:
        from ..hardware import runtime_for

        return runtime_for(self, cfg=cfg, hw=hw).parallel

    def make_server(self, log: Path | None = None, cfg=None, hw=None) -> LlamaServer:
        from ..hardware import runtime_for

        d = self.model_dir()
        rt = runtime_for(self, cfg=cfg, hw=hw)
        return LlamaServer(
            d / self.files.model, d / self.files.mmproj,
            parallel=rt.parallel, ctx_per_slot=rt.ctx_per_slot,
            extra_args=list(rt.extra_args), log=log, gpu_layers=rt.gpu_layers,
        )  # fmt: skip

    # ---- reading
    def read(self, server: LlamaServer, image: Image.Image) -> list[Block]:
        """OCR one page as the app does: the image is prepared first (see `prepare`), boxes come back in the
        original image's pixels."""
        sent, scale = prepare(image, deskew=self.auto_deskew)
        blocks = self.read_page(server, sent)
        if scale != 1:
            for b in blocks:
                b.bbox = tuple(v / scale for v in b.bbox)
        return blocks

    @abstractmethod
    def read_page(self, server: LlamaServer, image: Image.Image) -> list[Block]:
        """OCR one page image; blocks in reading order with boxes in `image` pixels."""


MIN_WIDTH = 900  # px; narrower images are enlarged (eval: +1.3 points under 700 px, worse from 900 up)
TARGET_WIDTH = 1600


def is_dark(image: Image.Image) -> bool:
    """Light text on a dark background (dark-mode screenshots, slides): most of the image is dark."""
    g = image.convert("L")
    g.thumbnail((300, 300))
    hist = g.histogram()
    half, seen = (g.width * g.height) / 2, 0
    for level, n in enumerate(hist):  # median brightness
        seen += n
        if seen >= half:
            return level < 100
    return False


def prepare(image: Image.Image, deskew: bool = False) -> tuple[Image.Image, float]:
    """What the model is shown, and how much it was enlarged. Document models are trained on dark text on light
    paper at print resolution. Surya 2 read none of the numbers in a small dark-mode screenshot (811 px wide),
    and all of them once the image was inverted or enlarged 2x (dots.mocr read it either way)."""
    image = image.convert("RGB")
    if os.environ.get("OCRSA_PREPARE") == "0":  # eval switch: show the model the page exactly as it is
        return image, 1.0
    if deskew:
        from .preprocess import deskew_image

        image, _ = deskew_image(image)
    if is_dark(image):
        from PIL import ImageOps

        image = ImageOps.invert(image)
    scale = 1.0
    if 0 < image.width < MIN_WIDTH:
        scale = min(2.0, TARGET_WIDTH / image.width)
        image = image.resize(
            (round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS
        )
    return image, scale


_REPEAT = re.compile(r"(.{4,80}?)(?:\s*\1){4,}", re.DOTALL)


def drop_repeats(blocks: list[Block]) -> list[Block]:
    """Guard against decoding loops (a model writing the same thing until it runs out of tokens).

    - a phrase repeated 5+ times in a row inside a block is kept once;
    - a text block identical to one of the 3 before it is dropped (tables and short labels are kept).
    """
    out: list[Block] = []
    for b in blocks:
        if b.html and _REPEAT.search(b.html) and not b.is_table:
            b.html = _REPEAT.sub(r"\1", b.html)
        text = b.text.strip()
        if text and len(text) > 20 and not b.is_table and any(text == o.text.strip() for o in out[-3:]):
            continue
        out.append(b)
    return out


def mean_prob(logprobs: list[float]) -> float | None:
    return sum(math.exp(lp) for lp in logprobs) / len(logprobs) if logprobs else None


def scale_to_fit(
    img: Image.Image,
    max_size: tuple[int, int] = (3072, 2048),
    min_size: tuple[int, int] = (1792, 28),
    grid: int = 28,
) -> Image.Image:
    """Resize to a multiple of `grid` px on each side, within max/min pixel counts, keeping the aspect ratio.

    Same rule as surya-ocr's `scale_to_fit` (Apache-2.0, datalab-to/surya): the model was trained on images
    prepared this way, and box coordinates come back relative to this image.
    """
    w, h = img.size
    if w <= 0 or h <= 0:
        return img
    ar = w / h
    max_px, min_px = max_size[0] * max_size[1], min_size[0] * min_size[1]
    scale = 1.0
    if w * h > max_px:
        scale = (max_px / (w * h)) ** 0.5
    elif w * h < min_px:
        scale = (min_px / (w * h)) ** 0.5
    wb, hb = max(1, round(w * scale / grid)), max(1, round(h * scale / grid))
    while wb * hb * grid * grid > max_px and not (wb == 1 and hb == 1):
        if wb == 1:
            hb -= 1
        elif hb == 1 or abs((wb - 1) / hb - ar) < abs(wb / (hb - 1) - ar):
            wb -= 1
        else:
            hb -= 1
    size = (wb * grid, hb * grid)
    return img if size == img.size else img.resize(size, Image.Resampling.LANCZOS)
