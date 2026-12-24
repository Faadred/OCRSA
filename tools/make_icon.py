"""Generate multi-resolution Windows icon (packaging/OCRSA.ico) matching theme.make_app_icon()."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "packaging" / "OCRSA.ico"


def render_icon(size: int = 512) -> Image.Image:
    # Vertical-ish diagonal gradient (#14b8a6 -> #0d9488)
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = grad.load()
    c0 = (0x14, 0xB8, 0xA6)
    c1 = (0x0D, 0x94, 0x88)
    denom = max(1, (size - 1) * 2)
    for y in range(size):
        for x in range(size):
            t = (x + y) / denom
            px[x, y] = (
                round(c0[0] + (c1[0] - c0[0]) * t),
                round(c0[1] + (c1[1] - c0[1]) * t),
                round(c0[2] + (c1[2] - c0[2]) * t),
                255,
            )

    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    pad = round(size * 0.0625)
    radius = round(size * 0.235)
    md.rounded_rectangle([pad, pad, size - pad, size - pad], radius=radius, fill=255)

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)

    draw = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)
    stroke = round(size * 0.072)
    x0 = round(size * 0.297)
    lines = (
        (0.328, 0.703),
        (0.500, 0.609),
        (0.672, 0.484),
    )
    r = stroke / 2
    for yf, x1f in lines:
        y = round(size * yf)
        x1 = round(size * x1f)
        draw.line([(x0, y), (x1, y)], fill=white, width=stroke)
        draw.ellipse([x0 - r, y - r, x0 + r, y + r], fill=white)
        draw.ellipse([x1 - r, y - r, x1 + r, y + r], fill=white)

    dot_r = round(size * 0.070)
    cx = round(size * 0.680)
    cy = round(size * 0.664)
    draw.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=white)
    return img


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img = render_icon(512)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(OUT, format="ICO", sizes=sizes)
    print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
