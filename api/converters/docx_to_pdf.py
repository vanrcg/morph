from __future__ import annotations

import io
from typing import Any

from docx import Document
from fpdf import FPDF

from api.converters.base import BaseConverter, safe_latin1


class DocxToPdfConverter(BaseConverter):
    id = "docx-to-pdf"
    label = "DOCX to PDF"
    category = "document"
    source_exts = ("docx",)
    target_exts = ("pdf",)

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        doc = Document(io.BytesIO(input_bytes))
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        for para in doc.paragraphs:
            content = safe_latin1(para.text.strip())
            if not content:
                pdf.ln(3)
                continue
            style_name = (para.style.name if para.style else "") or ""
            if style_name.startswith("Heading 1"):
                pdf.set_font("Helvetica", "B", 16)
                pdf.multi_cell(0, 8, content)
                pdf.ln(2)
            elif style_name.startswith("Heading"):
                pdf.set_font("Helvetica", "B", 13)
                pdf.multi_cell(0, 7, content)
                pdf.ln(1.5)
            else:
                pdf.set_font("Helvetica", "", 11)
                pdf.multi_cell(0, 6, content)
                pdf.ln(1)

        for tbl in doc.tables:
            pdf.ln(2)
            pdf.set_font("Helvetica", "", 9)
            with pdf.table() as table:
                for doc_row in tbl.rows:
                    row = table.row()
                    for cell in doc_row.cells:
                        row.cell(safe_latin1(cell.text.strip()))
            pdf.ln(2)

        return bytes(pdf.output())
