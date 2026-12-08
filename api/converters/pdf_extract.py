from __future__ import annotations

import html
import io
from typing import Any

import fitz
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from PIL import Image
from pypdf import PdfReader

from api.converters.base import BaseConverter, ConversionError, wrap_html_document


def _extract_pdf_pages(input_bytes: bytes) -> list[str]:
    try:
        reader = PdfReader(io.BytesIO(input_bytes))
    except Exception as exc:
        raise ConversionError("INVALID_INPUT", f"Unable to read PDF: {exc}") from exc

    if reader.is_encrypted:
        raise ConversionError(
            "INVALID_INPUT", "Password-protected PDFs cannot be extracted."
        )

    pages: list[str] = []
    for page in reader.pages:
        txt = (page.extract_text() or "").strip()
        pages.append(txt)

    if not any(pages):
        raise ConversionError(
            "INVALID_INPUT",
            "PDF contains no extractable text (scanned/image-only PDFs require OCR).",
        )
    return pages


def _rect_intersects_any(bbox: tuple[float, float, float, float], rects: list[fitz.Rect]) -> bool:
    r = fitz.Rect(bbox)
    for tr in rects:
        inter = r & tr
        if not inter.is_empty and (inter.get_area() / max(1.0, r.get_area())) > 0.5:
            return True
    return False


def _infer_alignment(
    bbox: tuple[float, float, float, float],
    page_w: float,
    margin_pt: float,
) -> WD_ALIGN_PARAGRAPH:
    x0, _y0, x1, _y1 = bbox
    usable_w = max(1.0, page_w - 2 * margin_pt)
    block_w = x1 - x0
    if block_w >= usable_w * 0.85:
        return WD_ALIGN_PARAGRAPH.LEFT
    left_gap = max(0.0, x0 - margin_pt)
    right_gap = max(0.0, (page_w - margin_pt) - x1)
    if left_gap > 20.0 and right_gap > 20.0 and abs(left_gap - right_gap) < usable_w * 0.12:
        return WD_ALIGN_PARAGRAPH.CENTER
    if left_gap > usable_w * 0.35 and right_gap < 25.0:
        return WD_ALIGN_PARAGRAPH.RIGHT
    return WD_ALIGN_PARAGRAPH.LEFT


def _int_color_to_rgb(color_int: int) -> RGBColor | None:
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    # Skip default pure black so Word uses theme automatic text color
    if r == 0 and g == 0 and b == 0:
        return None
    return RGBColor(r, g, b)


def _pdf_to_docx_rich(input_bytes: bytes) -> bytes:
    """Reconstruct DOCX from PDF preserving layout, fonts, colors, tables, and images."""
    try:
        pdf_doc = fitz.open(stream=input_bytes, filetype="pdf")
    except Exception as exc:
        raise ConversionError("INVALID_INPUT", f"Unable to read PDF: {exc}") from exc

    try:
        if pdf_doc.is_encrypted:
            raise ConversionError(
                "INVALID_INPUT", "Password-protected PDFs cannot be extracted."
            )

        has_any_text = any((page.get_text("text") or "").strip() for page in pdf_doc)
        if not has_any_text:
            raise ConversionError(
                "INVALID_INPUT",
                "PDF contains no extractable text (scanned/image-only PDFs require OCR).",
            )

        doc = Document()
        first_rect = pdf_doc[0].rect if len(pdf_doc) > 0 else fitz.Rect(0, 0, 595, 842)
        sec = doc.sections[0]
        sec.page_width = Pt(first_rect.width)
        sec.page_height = Pt(first_rect.height)
        margin_in = 0.75
        sec.top_margin = Inches(margin_in)
        sec.bottom_margin = Inches(margin_in)
        sec.left_margin = Inches(margin_in)
        sec.right_margin = Inches(margin_in)
        max_img_width_in = max(1.0, (first_rect.width / 72.0) - 2 * margin_in)

        for page_idx, page in enumerate(pdf_doc):
            if page_idx > 0:
                doc.add_page_break()

            page_w = page.rect.width
            margin_pt = margin_in * 72.0

            # 1. Detect tables via PyMuPDF
            table_rects: list[fitz.Rect] = []
            elements: list[tuple[float, float, str, Any]] = []
            try:
                found = page.find_tables()
                for tbl in found.tables:
                    rows_data = tbl.extract()
                    if not rows_data or not any(any(cell for cell in row) for row in rows_data):
                        continue
                    rect = fitz.Rect(tbl.bbox)
                    table_rects.append(rect)
                    elements.append((rect.y0, rect.x0, "table", rows_data))
            except Exception:
                pass

            # 2. Extract text & image blocks outside detected table boxes
            page_dict = page.get_text("dict")
            for block in page_dict.get("blocks", []):
                bbox = block.get("bbox")
                if not bbox:
                    continue
                btype = block.get("type")
                if btype == 0:  # text
                    if _rect_intersects_any(bbox, table_rects):
                        continue
                    elements.append((bbox[1], bbox[0], "text", block))
                elif btype == 1:  # embedded image
                    img_bytes = block.get("image")
                    if img_bytes:
                        elements.append((bbox[1], bbox[0], "image", (bbox, img_bytes)))

            elements.sort(key=lambda item: (round(item[0], 1), round(item[1], 1)))

            for _y0, _x0, kind, payload in elements:
                if kind == "table":
                    col_count = max(len(r) for r in payload)
                    if col_count <= 0:
                        continue
                    w_tbl = doc.add_table(rows=len(payload), cols=col_count)
                    for r_i, row_cells in enumerate(payload):
                        for c_i in range(col_count):
                            val = (row_cells[c_i] if c_i < len(row_cells) else "") or ""
                            cell = w_tbl.cell(r_i, c_i)
                            p = cell.paragraphs[0]
                            run = p.add_run(val.strip())
                            run.font.size = Pt(9.5)
                            if r_i == 0:
                                run.bold = True

                elif kind == "image":
                    bbox, img_bytes = payload
                    try:
                        with Image.open(io.BytesIO(img_bytes)) as im:
                            buf = io.BytesIO()
                            if (im.format or "").upper() in ("PNG", "JPEG"):
                                buf.write(img_bytes)
                            else:
                                im.convert("RGB").save(buf, format="PNG")
                            buf.seek(0)
                        w_in = max(0.3, min(max_img_width_in, (bbox[2] - bbox[0]) / 72.0))
                        doc.add_picture(buf, width=Inches(w_in))
                    except Exception:
                        continue

                elif kind == "text":
                    lines = payload.get("lines", [])
                    if not lines:
                        continue
                    p = doc.add_paragraph()
                    p.alignment = _infer_alignment(payload["bbox"], page_w, margin_pt)
                    p.paragraph_format.space_after = Pt(4)
                    has_content = False

                    for l_idx, line in enumerate(lines):
                        spans = line.get("spans", [])
                        if l_idx > 0 and has_content:
                            p.add_run(" ")
                        for span in spans:
                            txt = span.get("text", "")
                            if not txt:
                                continue
                            has_content = True
                            run = p.add_run(txt)
                            sz = float(span.get("size", 11.0))
                            run.font.size = Pt(max(6.0, min(48.0, sz)))

                            flags = int(span.get("flags", 0))
                            font_name = str(span.get("font", "")).lower()
                            if (flags & 16) or "bold" in font_name:
                                run.bold = True
                            if (flags & 2) or "italic" in font_name or "oblique" in font_name:
                                run.italic = True
                            if (flags & 8) or "mono" in font_name or "courier" in font_name:
                                run.font.name = "Courier New"

                            rgb = _int_color_to_rgb(int(span.get("color", 0)))
                            if rgb is not None:
                                run.font.color.rgb = rgb

        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()
    finally:
        pdf_doc.close()


class PdfExtractConverter(BaseConverter):
    id = "pdf-extract"
    label = "PDF to Text / Markdown / HTML / DOCX"
    category = "document"
    source_exts = ("pdf",)
    target_exts = ("txt", "md", "html", "docx")

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        if target_ext == "docx":
            return _pdf_to_docx_rich(input_bytes)

        pages = _extract_pdf_pages(input_bytes)
        non_empty = [p for p in pages if p]

        if target_ext == "txt":
            return ("\n\n".join(non_empty) + "\n").encode("utf-8")

        if target_ext == "md":
            return ("\n\n---\n\n".join(non_empty) + "\n").encode("utf-8")

        # target_ext == "html"
        sections: list[str] = []
        for page_txt in non_empty:
            paras = [
                "<p>" + html.escape(line).replace("\n", "<br>") + "</p>"
                for line in page_txt.split("\n\n")
                if line.strip()
            ]
            sections.append("\n".join(paras))
        return wrap_html_document("\n<hr>\n".join(sections), title="PDF Extract")
