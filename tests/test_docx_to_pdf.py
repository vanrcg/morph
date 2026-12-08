from __future__ import annotations

import io
import math
import re
import zlib

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

from api.converters import registry


def _decompress_pdf_streams(pdf_bytes: bytes) -> bytes:
    """Decompress FlateDecode streams so tests can assert rendered structure/colors/pages."""
    parts: list[bytes] = [pdf_bytes]
    idx = 0
    while True:
        start = pdf_bytes.find(b"stream", idx)
        if start == -1:
            break
        stream_start = start + 6
        if pdf_bytes[stream_start : stream_start + 2] == b"\r\n":
            stream_start += 2
        elif pdf_bytes[stream_start : stream_start + 1] == b"\n":
            stream_start += 1
        end = pdf_bytes.find(b"endstream", stream_start)
        if end == -1:
            break
        raw = pdf_bytes[stream_start:end].strip()
        try:
            parts.append(zlib.decompress(raw))
        except zlib.error:
            pass
        idx = end + 9
    return b"\n".join(parts)


def _has_rgb_color(decoded_pdf: bytes, r: int, g: int, b: int) -> bool:
    tr, tg, tb = r / 255.0, g / 255.0, b / 255.0
    for match in re.finditer(rb"([0-9.]+) ([0-9.]+) ([0-9.]+) (?:rg|RG)", decoded_pdf):
        cr, cg, cb = (float(match.group(i)) for i in (1, 2, 3))
        if (
            math.isclose(cr, tr, abs_tol=0.01)
            and math.isclose(cg, tg, abs_tol=0.01)
            and math.isclose(cb, tb, abs_tol=0.01)
        ):
            return True
    return False


def _save_docx(doc: Document) -> bytes:
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_docx_preserves_rich_inline_styles_and_unicode() -> None:
    doc = Document()
    doc.add_heading("mOrph — Specification", level=1)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("Amber Bold ")
    r1.bold = True
    r1.font.size = Pt(14)
    r1.font.color.rgb = RGBColor(0xD9, 0x77, 0x06)

    r2 = p.add_run("Serif Italic — “smart quotes” • café")
    r2.italic = True
    r2.underline = True
    r2.font.name = "Times New Roman"

    r3 = p.add_run(" mono_code()")
    r3.font.name = "Consolas"
    r3.font.strike = True

    pdf = registry.convert_one(_save_docx(doc), "docx", "pdf")
    assert pdf.startswith(b"%PDF-")
    # Embedded DejaVu TTF fonts should be present in the PDF output
    assert b"DejaVuSans" in pdf
    assert b"DejaVuSerif" in pdf
    assert b"DejaVuSansMono" in pdf
    # Verify custom amber RGB color (#D97706) is emitted in PDF stream
    decoded = _decompress_pdf_streams(pdf)
    assert _has_rgb_color(decoded, 0xD9, 0x77, 0x06)


def test_docx_preserves_interleaved_body_order_and_styled_tables() -> None:
    doc = Document()
    doc.add_paragraph("Before table")

    tbl = doc.add_table(rows=2, cols=2)
    cell00 = tbl.cell(0, 0)
    cell00.text = "Header A"
    cell00._tc.get_or_add_tcPr().append(
        parse_xml(f'<w:shd {nsdecls("w")} w:fill="FEF3C7"/>')
    )
    tbl.cell(0, 1).text = "Header B"
    tbl.cell(1, 0).text = "Val 1"
    tbl.cell(1, 1).text = "Val 2"

    doc.add_paragraph("After table")

    pdf = registry.convert_one(_save_docx(doc), "docx", "pdf")
    assert pdf.startswith(b"%PDF-")
    decoded = _decompress_pdf_streams(pdf)
    # Shaded cell RGB (#FEF3C7) must be rendered
    assert _has_rgb_color(decoded, 0xFE, 0xF3, 0xC7)


def test_docx_lists_page_breaks_headers_footers_and_inline_images() -> None:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.8)
    sec.left_margin = Inches(0.8)
    sec.header.paragraphs[0].text = "mOrph Confidential Header"
    sec.footer.paragraphs[0].text = "Page Footer"

    doc.add_paragraph("First bullet", style="List Bullet")
    doc.add_paragraph("Second bullet", style="List Bullet")
    doc.add_paragraph("Step one", style="List Number")
    doc.add_paragraph("Step two", style="List Number")

    # Embed a small inline PNG image
    img = Image.new("RGB", (64, 32), color=(245, 158, 11))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    img_buf.seek(0)
    doc.add_picture(img_buf, width=Inches(1.5))

    # Explicit page break
    p_page2 = doc.add_paragraph("Second page content")
    p_page2.paragraph_format.page_break_before = True

    pdf = registry.convert_one(_save_docx(doc), "docx", "pdf")
    assert pdf.startswith(b"%PDF-")
    # Two pages should be produced
    assert b"/Count 2" in pdf
    # Embedded image XObject should be present
    assert b"/Subtype /Image" in pdf
