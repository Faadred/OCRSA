"""What OCR produces: a document of pages, each page a list of blocks in reading order.

A block is one region of the page (title, paragraph, table, seal…) with its box in page pixels, its content as
HTML (tables stay tables), and how sure the model was. Saved as JSON next to the page images, so a document
opens again without re-reading it, and the user's edits are kept.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup

# Labels every engine is mapped to (engine-specific names live in the engines).
LABELS = (
    "title", "section_header", "text", "list", "table", "caption", "footnote",
    "page_header", "page_footer", "page_number", "formula", "picture", "seal", "form", "other",
)  # fmt: skip


@dataclass
class Block:
    label: str  # one of LABELS
    bbox: tuple[float, float, float, float]  # x0, y0, x1, y1 in page-image pixels
    html: str  # content; tables as <table>, paragraphs may contain <b>, <br> …
    confidence: float | None = None  # mean token probability, 0-1 (None if the engine can't tell)
    edited: bool = False  # the user changed the text

    @property
    def text(self) -> str:
        """Plain text: tags removed, <br> and table rows become line breaks, cells separated by tabs."""
        if "<" not in self.html:
            return self.html.strip()
        soup = BeautifulSoup(self.html, "html.parser")
        # Line breaks in the HTML source (models pretty-print "<tr>\n<td>") aren't text: collapse them first,
        # then add the real breaks (<br>, rows, paragraphs) below.
        for node in soup.find_all(string=True):
            node.replace_with(re.sub(r"\s+", " ", str(node)))
        for br in soup.find_all("br"):
            br.replace_with("\n")
        for cell in soup.find_all(["td", "th"]):
            cell.append("\t")
        for el in soup.find_all(["tr", "p", "li", "div", "h1", "h2", "h3", "h4", "h5"]):
            el.append("\n")
        lines = [
            "\t".join(c.strip() for c in line.split("\t")).strip("\t ")
            for line in soup.get_text().split("\n")
        ]
        return "\n".join(line for line in lines if line)

    @property
    def is_table(self) -> bool:
        return self.label == "table" or "<table" in self.html.lower()


@dataclass
class Page:
    index: int  # 0-based
    width: int  # page image size in pixels
    height: int
    image: str  # file name of the page image, relative to the document folder
    blocks: list[Block] = field(default_factory=list)
    status: str = "pending"  # pending | done | error
    error: str = ""
    seconds: float | None = None
    engine: str = ""

    @property
    def text(self) -> str:
        return "\n\n".join(b.text for b in self.blocks if b.label != "picture" and b.text)


@dataclass
class Document:
    source: str  # original file path
    name: str
    pages: list[Page] = field(default_factory=list)
    folder: str = ""  # where page images and document.json live

    # ---- persistence
    def save(self) -> Path:
        path = Path(self.folder) / "document.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)
        return path

    @classmethod
    def load(cls, folder: Path) -> Document:
        raw = json.loads((Path(folder) / "document.json").read_text(encoding="utf-8"))
        pages = []
        for p in raw.pop("pages"):
            blocks = [Block(**{**b, "bbox": tuple(b["bbox"])}) for b in p.pop("blocks")]
            pages.append(Page(**p, blocks=blocks))
        # The folder it was loaded from, not the one saved inside: the library may have been moved or copied.
        raw["folder"] = str(Path(folder))
        return cls(**raw, pages=pages)

    def page_image(self, page: Page) -> Path:
        return Path(self.folder) / page.image

    @property
    def done(self) -> bool:
        return bool(self.pages) and all(p.status == "done" for p in self.pages)
