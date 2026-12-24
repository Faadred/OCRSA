"""Tests for image preprocessing: skew estimation, deskewing, and page rotation."""

from pathlib import Path

from PIL import Image, ImageDraw

from ocrsa.document import Block, Document, Page
from ocrsa.preprocess import deskew_image, deskew_page, estimate_skew_angle, rotate_page


def _lined_page(angle: float = 0.0, size=(800, 1000)) -> Image.Image:
    im = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(im)
    for y in range(120, 880, 48):
        d.rectangle((100, y, 700, y + 14), fill="black")
    if angle != 0.0:
        im = im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor="white")
    return im


def test_estimate_skew_blank_and_straight():
    assert estimate_skew_angle(Image.new("RGB", (500, 500), "white")) == 0.0
    assert estimate_skew_angle(_lined_page(0.0)) == 0.0


def test_estimate_and_deskew_tilted_page():
    tilted = _lined_page(4.0)
    angle = estimate_skew_angle(tilted)
    assert 2.5 <= angle <= 5.5
    fixed, applied = deskew_image(tilted)
    assert applied == angle
    assert abs(estimate_skew_angle(fixed)) <= 1.0


def test_rotate_and_deskew_saved_page(tmp_path: Path):
    doc_dir = tmp_path / "doc"
    doc_dir.mkdir()
    _lined_page(0.0, size=(600, 800)).save(doc_dir / "page-0001.png")
    page = Page(
        0,
        600,
        800,
        "page-0001.png",
        blocks=[Block("text", (0, 0, 100, 50), "نص")],
        status="done",
    )
    doc = Document(source="scan.pdf", name="scan.pdf", pages=[page], folder=str(doc_dir))
    doc.save()

    rotate_page(doc, 0, clockwise=True)
    assert doc.pages[0].width == 800 and doc.pages[0].height == 600
    assert doc.pages[0].status == "pending" and doc.pages[0].blocks == []
    assert (doc_dir / "thumb-0001.jpg").exists()

    # Overwrite with tilted image and deskew in place
    _lined_page(3.5, size=(800, 1000)).save(doc_dir / "page-0001.png")
    applied = deskew_page(doc, 0)
    assert applied != 0.0
    assert doc.pages[0].status == "pending"
    reloaded = Document.load(doc_dir)
    assert reloaded.pages[0].width >= 800
