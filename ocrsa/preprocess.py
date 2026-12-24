"""Image preprocessing for scanned PDFs and phone photos: auto-deskew and manual 90-degree page rotation.

Uses Pillow and NumPy only (no OpenCV dependency).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from .document import Document, Page
from .engines.base import is_dark
from .loader import thumbnail_path


def estimate_skew_angle(image: Image.Image, max_angle: float = 8.0) -> float:
    """Estimate document skew angle in degrees using horizontal projection profile variance.

    Positive angle means the text tilts counter-clockwise relative to horizontal (rotating by `-angle`
    straightens it). Returns 0.0 for blank pages or negligible skew (< 0.4 degrees).
    """
    gray = image.convert("L")
    if gray.width > 600:
        scale = 600.0 / gray.width
        gray = gray.resize((600, max(1, round(gray.height * scale))), Image.Resampling.BILINEAR)
    arr = np.asarray(gray)
    paper = int(np.median(arr))
    if paper < 128:  # dark mode: invert so ink is darker than paper
        arr = 255 - arr
        paper = 255 - paper
    ink = (arr < max(40, paper - 50)).astype(np.uint8)
    frac = float(ink.mean())
    if frac < 0.002 or frac > 0.6:
        return 0.0

    probe = Image.fromarray(ink * 255, mode="L")

    def _score(angle: float) -> float:
        rot = probe.rotate(-angle, resample=Image.Resampling.BILINEAR, expand=False, fillcolor=0)
        row_sums = np.asarray(rot, dtype=np.float32).sum(axis=1)
        return float(np.var(row_sums))

    coarse = [float(a) for a in range(-int(max_angle), int(max_angle) + 1)]
    best_angle = max(coarse, key=_score)

    fine = [round(best_angle + step * 0.25, 2) for step in range(-4, 5)]
    fine = [a for a in fine if -max_angle <= a <= max_angle]
    best_angle = max(fine, key=_score)
    return 0.0 if abs(best_angle) < 0.4 else round(best_angle, 2)


def deskew_image(image: Image.Image, max_angle: float = 8.0) -> tuple[Image.Image, float]:
    """Return `(straightened_image, detected_angle)`. Leaves the image untouched when skew < 0.4 deg."""
    rgb = image.convert("RGB")
    angle = estimate_skew_angle(rgb, max_angle=max_angle)
    if angle == 0.0:
        return rgb, 0.0
    fill = (0, 0, 0) if is_dark(rgb) else (255, 255, 255)
    rotated = rgb.rotate(-angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=fill)
    return rotated, angle


def _refresh_thumbnail(folder: Path, page: Page) -> None:
    thumb = folder / page.image.replace("page-", "thumb-").replace(".png", ".jpg")
    thumb.unlink(missing_ok=True)
    thumbnail_path(folder, page)


def _save_modified_page(doc: Document, page: Page, img: Image.Image) -> None:
    folder = Path(doc.folder)
    img.convert("RGB").save(folder / page.image)
    page.width, page.height = img.width, img.height
    page.blocks = []
    page.status = "pending"
    page.error = ""
    page.seconds = None
    page.engine = ""
    _refresh_thumbnail(folder, page)
    doc.save()


def rotate_page(doc: Document, page_index: int, clockwise: bool = True) -> Page:
    """Rotate a saved page image 90 degrees CW or CCW, clear its OCR blocks, regenerate thumbnail, and save."""
    page = doc.pages[page_index]
    with Image.open(doc.page_image(page)) as im:
        op = Image.Transpose.ROTATE_270 if clockwise else Image.Transpose.ROTATE_90
        rotated = im.convert("RGB").transpose(op)
    _save_modified_page(doc, page, rotated)
    return page


def deskew_page(doc: Document, page_index: int, max_angle: float = 8.0) -> float:
    """Deskew a saved page image in place if skew >= 0.4 deg. Returns the detected angle."""
    page = doc.pages[page_index]
    with Image.open(doc.page_image(page)) as im:
        straightened, angle = deskew_image(im, max_angle=max_angle)
    if angle != 0.0:
        _save_modified_page(doc, page, straightened)
    return angle
