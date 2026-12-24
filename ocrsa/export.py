"""Save a read document as Markdown, plain text, JSON, Word, Excel (tables) or HTML.

    save(doc, "out/report.docx")          # format from the extension
    save_all(doc, "out", ["md", "xlsx"])  # several at once, named after the document

Arabic stays right-to-left everywhere: Word paragraphs and tables are set to RTL, Excel sheets open
right-to-left, HTML has dir="rtl". Mixed Arabic/English lines keep their order (the reading order the model
gave), Word decides direction per paragraph from its first strong letter.
"""

from __future__ import annotations

import contextlib
import html as html_lib
import json
import re
from dataclasses import asdict
from pathlib import Path

from bs4 import BeautifulSoup

from .document import Block, Document
from .tables import html_to_grids, to_number

FORMATS = {
    "md": "Markdown",
    "txt": "Plain text",
    "json": "JSON (blocks, boxes, confidence)",
    "docx": "Word",
    "xlsx": "Excel (tables)",
    "html": "HTML",
    "pdf": "Searchable PDF (page images + hidden text)",
}
PAGE_DPI = 192  # pages are rendered at this resolution (loader / engines.render_dpi)
_ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")
_LATIN = re.compile(r"[A-Za-z]")


def is_rtl(text: str) -> bool:
    """Right-to-left when the first strong letter is Arabic."""
    for ch in text:
        if _ARABIC.match(ch):
            return True
        if _LATIN.match(ch):
            return False
    return True  # digits/punctuation only: follow the document (Arabic)


def save(doc: Document, path: Path | str) -> Path:
    path = Path(path)
    fmt = path.suffix.lower().lstrip(".")
    writer = {"md": to_markdown, "txt": to_text, "json": to_json, "html": to_html}.get(fmt)
    path.parent.mkdir(parents=True, exist_ok=True)
    if writer:
        path.write_text(writer(doc), encoding="utf-8")
    elif fmt == "docx":
        to_docx(doc, path)
    elif fmt == "xlsx":
        to_xlsx(doc, path)
    elif fmt == "pdf":
        to_searchable_pdf(doc, path)
    else:
        raise ValueError(f"Unknown format {fmt!r}; choose from {', '.join(FORMATS)}")
    return path


def save_all(doc: Document, folder: Path | str, formats: list[str]) -> list[Path]:
    stem = Path(doc.name).stem
    return [save(doc, Path(folder) / f"{stem}.{fmt}") for fmt in formats]


def _content_blocks(doc: Document):
    for page in doc.pages:
        yield page, [b for b in page.blocks if b.label != "picture"]


# ---------------------------------------------------------------- text formats


def block_markdown(b: Block) -> str:
    if b.is_table:
        grids = html_to_grids(b.html)
        return "\n\n".join(_grid_markdown(g.matrix()) for g in grids) if grids else b.text
    text = b.text
    if b.label == "title":
        return "# " + text.replace("\n", " ")
    if b.label == "section_header":
        return "## " + text.replace("\n", " ")
    return text  # page headers stay visible: Arabic letterheads often carry the real document title


def _grid_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    cell = lambda s: s.replace("|", "\\|").replace("\n", "<br>")
    out = ["| " + " | ".join(cell(c) for c in rows[0]) + " |", "|" + "---|" * len(rows[0])]
    out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows[1:]]
    return "\n".join(out)


def to_markdown(doc: Document) -> str:
    parts = []
    for page, blocks in _content_blocks(doc):
        if len(doc.pages) > 1:
            parts.append(f"<!-- page {page.index + 1} -->")
        parts += [block_markdown(b) for b in blocks]
    return "\n\n".join(p for p in parts if p.strip()) + "\n"


def to_text(doc: Document) -> str:
    pages = ["\n\n".join(b.text for b in blocks if b.text) for _, blocks in _content_blocks(doc)]
    return "\n\n\f".join(pages) + "\n"  # form feed between pages


def to_json(doc: Document) -> str:
    data = asdict(doc)
    for p_out, page in zip(data["pages"], doc.pages):
        for b_out, b in zip(p_out["blocks"], page.blocks):
            b_out["text"] = b.text
    return json.dumps(data, ensure_ascii=False, indent=1)


def to_html(doc: Document) -> str:
    body = []
    for page, blocks in _content_blocks(doc):
        body.append(f'<section class="page" data-page="{page.index + 1}">')
        for b in blocks:
            d = "rtl" if is_rtl(b.text) else "ltr"
            tag = {"title": "h1", "section_header": "h2"}.get(b.label, "div")
            body.append(f'<{tag} class="{b.label}" dir="{d}">{b.html}</{tag}>')
        body.append("</section>")
    return (
        '<!doctype html>\n<html lang="ar" dir="rtl"><head><meta charset="utf-8">'
        f"<title>{html_lib.escape(doc.name)}</title><style>"
        "body{font-family:'Segoe UI',Tahoma,sans-serif;max-width:900px;margin:2rem auto;line-height:1.7}"
        "table{border-collapse:collapse;margin:1rem 0}td,th{border:1px solid #999;padding:.3rem .6rem}"
        ".page{border-bottom:1px dashed #bbb;padding-bottom:1rem;margin-bottom:1rem}"
        ".page_header,.page_footer,.page_number{color:#777;font-size:.85em}"
        "</style></head><body>\n" + "\n".join(body) + "\n</body></html>\n"
    )


# ---------------------------------------------------------------- Word


def to_docx(doc: Document, path: Path) -> None:
    from docx import Document as Docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt

    out = Docx()
    style = out.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(11)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    fonts.set(qn("w:cs"), "Arial")  # complex-script (Arabic) font

    def set_rtl_paragraph(p, rtl: bool) -> None:
        ppr = p._p.get_or_add_pPr()
        if rtl:
            ppr.append(OxmlElement("w:bidi"))
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for run in p.runs:
            r = run._r.get_or_add_rPr()
            if rtl:
                r.append(OxmlElement("w:rtl"))

    def add_runs(p, block_html: str) -> None:
        """Paragraph text with bold/italic kept and <br> as line breaks."""
        soup = BeautifulSoup(block_html, "html.parser")
        for node in soup.descendants:
            if getattr(node, "name", None) == "br":
                p.add_run().add_break()
            elif isinstance(node, str) and node.strip():
                parents = {pa.name for pa in node.parents}
                run = p.add_run(re.sub(r"\s+", " ", str(node)))
                run.bold = bool(parents & {"b", "strong", "h1", "h2", "h3"})
                run.italic = bool(parents & {"i", "em"})

    for n, (page, blocks) in enumerate(_content_blocks(doc)):
        if n:
            out.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        for b in blocks:
            rtl = is_rtl(b.text)
            if b.is_table and (grids := html_to_grids(b.html)):
                for g in grids:
                    _docx_table(out, g, rtl, OxmlElement, qn)
                continue
            if b.label in ("title", "section_header"):
                p = out.add_heading(level=1 if b.label == "title" else 2)
                p.add_run(b.text.replace("\n", " "))
            else:
                p = out.add_paragraph()
                add_runs(p, b.html if "<" in b.html else html_lib.escape(b.html))
                if b.label in ("page_header", "page_footer", "page_number", "footnote"):
                    for run in p.runs:
                        run.font.size = Pt(8)
            set_rtl_paragraph(p, rtl)
    out.save(str(path))


def _docx_table(out, grid, rtl: bool, OxmlElement, qn) -> None:
    table = out.add_table(rows=grid.rows, cols=grid.cols)
    table.style = "Table Grid"
    if rtl:  # first column on the right; Word wants bidiVisual right after tblStyle (schema order)
        tpr = table._tbl.tblPr
        anchor = tpr.find(qn("w:tblStyle"))
        tpr.insert(list(tpr).index(anchor) + 1 if anchor is not None else 0, OxmlElement("w:bidiVisual"))
    for c in grid.cells:
        cell = table.cell(c.row, c.col)
        if c.rowspan > 1 or c.colspan > 1:
            end = table.cell(min(c.row + c.rowspan, grid.rows) - 1, min(c.col + c.colspan, grid.cols) - 1)
            cell = cell.merge(end)
        cell.text = c.text
        for p in cell.paragraphs:
            if rtl:
                p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
            for run in p.runs:
                run.bold = c.header
    out.add_paragraph()


# ---------------------------------------------------------------- searchable PDF


def to_searchable_pdf(doc: Document, path: Path) -> None:
    """Each page image as a PDF page, with the read text laid invisibly over each block.

    The text is placed as HTML (PyMuPDF Story: proper Arabic shaping and right-to-left order), shrunk to fit
    its block, and drawn fully transparent: the page looks exactly like the scan, but search, select and copy
    give the corrected Arabic text, in reading order.
    """
    import pymupdf

    out = pymupdf.open()
    # A real Arabic font matters: MuPDF's built-in fallback maps some shaped letters (ل) to wrong characters,
    # which is exactly how Arabic PDFs end up with broken text layers. Tested: Arial, Tahoma, Times map every
    # letter and lam-alef ligature back correctly; Segoe UI and Calibri garble lam-alef (لا -> junk).
    import os

    font_path: Path | None = None
    env_font = os.environ.get("OCRSA_PDF_FONT", "").strip()
    if env_font and Path(env_font).is_file():
        font_path = Path(env_font)
    if font_path is None:
        font_dirs = [
            Path("C:/Windows/Fonts"),
            Path("/usr/share/fonts/truetype/noto"),
            Path("/usr/share/fonts/truetype/dejavu"),
            Path("/usr/share/fonts/truetype/liberation"),
            Path("/System/Library/Fonts/Supplemental"),
            Path("/Library/Fonts"),
        ]
        candidates = (
            "arial.ttf",
            "tahoma.ttf",
            "times.ttf",
            "NotoNaskhArabic-Regular.ttf",
            "DejaVuSans.ttf",
            "LiberationSans-Regular.ttf",
        )
        for d in font_dirs:
            if not d.is_dir():
                continue
            for name in candidates:
                p = d / name
                if p.is_file():
                    font_path = p
                    break
            if font_path is not None:
                break
    archive = pymupdf.Archive(str(font_path.parent)) if font_path else None
    face = f"@font-face {{font-family: ar; src: url({font_path.name});}} " if font_path else ""
    css = face + "* {font-family: %s; margin: 0; padding: 0;} table {border-collapse: collapse;}" % (
        "ar" if font_path else "sans-serif"
    )
    for page in doc.pages:
        img = Path(doc.folder) / page.image
        scale = 72 / PAGE_DPI
        w, h = page.width * scale, page.height * scale
        pdf_page = out.new_page(width=w, height=h)
        pdf_page.insert_image(pdf_page.rect, stream=_jpeg(img))
        for b in page.blocks:
            if b.label == "picture" or not b.text:
                continue
            x0, y0, x1, y1 = (v * scale for v in b.bbox)
            rect = pymupdf.Rect(x0, y0, max(x1, x0 + 4), max(y1, y0 + 4)) & pdf_page.rect
            if rect.is_empty:
                continue
            body = b.html if "<" in b.html else html_lib.escape(b.html)
            d = "rtl" if is_rtl(b.text) else "ltr"
            try:
                pdf_page.insert_htmlbox(rect, f'<div dir="{d}" style="font-size:9pt">{body}</div>', css=css,
                                        archive=archive, scale_low=0, opacity=0)  # fmt: skip
            except (RuntimeError, ValueError):  # one odd block must not lose the page
                continue
    with contextlib.suppress(Exception):  # subsetting is an optimisation only
        out.subset_fonts()  # keep only the letters used (needs fontTools); a full Arial per block is ~1 MB
    out.save(str(path), garbage=4, deflate=True)  # garbage=4 also merges identical font streams
    out.close()


def _jpeg(path: Path, quality: int = 82) -> bytes:
    """Page image as JPEG (a 192-DPI page: ~0.4 MB instead of ~2 MB as PNG)."""
    import io

    from PIL import Image

    buf = io.BytesIO()
    with Image.open(path) as im:
        im.convert("RGB").save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------- Excel


def to_xlsx(doc: Document, path: Path) -> None:
    """One sheet per table ("p1 t1" = page 1, table 1), numbers as numbers, merged cells merged.
    A document without tables gets one sheet with its text, one block per row."""
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)
    for page, blocks in _content_blocks(doc):
        t = 0
        for b in blocks:
            if not b.is_table:
                continue
            for g in html_to_grids(b.html):
                t += 1
                ws = wb.create_sheet(f"p{page.index + 1} t{t}"[:31])
                _grid_sheet(ws, g, is_rtl(b.text))
    if not wb.sheetnames:
        ws = wb.create_sheet("text")
        ws.sheet_view.rightToLeft = True
        ws.append(["page", "type", "text"])
        for page, blocks in _content_blocks(doc):
            for b in blocks:
                ws.append([page.index + 1, b.label, b.text])
        ws.column_dimensions["C"].width = 100
    wb.save(str(path))


def _grid_sheet(ws, g, rtl: bool) -> None:
    """One table on one sheet: numbers as numbers, merged cells merged, columns sized to their text."""
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    ws.sheet_view.rightToLeft = rtl
    for c in g.cells:
        value = to_number(c.text)
        cell = ws.cell(row=c.row + 1, column=c.col + 1, value=value if value is not None else c.text)
        if c.header:
            cell.font = Font(bold=True)
        if isinstance(value, float) and "%" in c.text:
            cell.number_format = "0.0%"
        elif value is not None and "," in c.text:
            cell.number_format = "#,##0;(#,##0)"
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if c.rowspan > 1 or c.colspan > 1:
            ws.merge_cells(start_row=c.row + 1, start_column=c.col + 1,
                           end_row=c.row + c.rowspan, end_column=c.col + c.colspan)  # fmt: skip
    for idx, col in enumerate(ws.columns, start=1):
        width = max((max(map(len, str(cell.value or "").split(NL))) for cell in col), default=8)
        ws.column_dimensions[get_column_letter(idx)].width = min(60, max(8, width + 2))


# ---------------------------------------------------------------------------------------------- one table
TABLE_FORMATS = {"xlsx": "Excel", "csv": "CSV", "json": "JSON"}
NL, TAB = "\n", "\t"


def table_tsv(grids) -> str:
    """Tab-separated text for the clipboard: pasted into Excel or Google Sheets it fills one cell per cell.
    Line breaks inside a cell become spaces (a pasted line break would start a new row)."""
    out = []
    for g in grids:
        out += [TAB.join(cell.replace(NL, " ").replace(TAB, " ") for cell in row) for row in g.matrix()]
        out.append("")
    return NL.join(out).strip(NL) + NL


def table_records(g) -> dict:
    """A table as JSON-ready data: {"columns": [...], "rows": [{column: text}, ...]} when it has a header
    (several header rows are joined with " / "), else {"rows": [[...], ...]}. Text is kept as read."""
    m = g.matrix()
    header_rows = 0
    while (
        header_rows < g.rows
        and all(c.header for c in g.cells if c.row == header_rows)
        and any(c.row == header_rows for c in g.cells)
    ):
        header_rows += 1
    if header_rows == 0 or header_rows == g.rows:
        return {"rows": m}
    columns, seen = [], {}
    for k in range(g.cols):
        parts = []
        for r in range(header_rows):
            if m[r][k] and m[r][k] not in parts:
                parts.append(m[r][k].replace(NL, " "))
        name = " / ".join(parts) or f"column {k + 1}"
        seen[name] = seen.get(name, 0) + 1
        columns.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    rows = [
        dict(zip(columns, row, strict=False)) for row in m[header_rows:] if any(cell.strip() for cell in row)
    ]
    return {"columns": columns, "rows": rows}


def save_tables(grids, path: Path | str, rtl: bool = True) -> Path:
    """Save one block's table(s) as .xlsx (a sheet each), .csv (UTF-8 for Excel; tables one after another)
    or .json, by the file extension."""
    import csv
    import io

    path = Path(path)
    fmt = path.suffix.lower().lstrip(".")
    if fmt == "xlsx":
        from openpyxl import Workbook

        wb = Workbook()
        wb.remove(wb.active)
        for i, g in enumerate(grids, start=1):
            _grid_sheet(wb.create_sheet(f"table {i}"), g, rtl)
        wb.save(str(path))
    elif fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        for i, g in enumerate(grids):
            if i:
                w.writerow([])
            w.writerows(g.matrix())
        # Bytes, not text mode: csv already ends rows with CRLF. The BOM makes Excel read the Arabic right.
        path.write_bytes(buf.getvalue().encode("utf-8-sig"))
    elif fmt == "json":
        data = [table_records(g) for g in grids]
        path.write_text(json.dumps(data[0] if len(data) == 1 else data, ensure_ascii=False, indent=1),
                        encoding="utf-8")  # fmt: skip
    else:
        raise ValueError(f"Unknown table format: {path.suffix}")
    return path
