from __future__ import annotations

from typing import Any

import markdown
from fpdf import FPDF

from api.converters.base import BaseConverter, safe_latin1


class TextToPdfConverter(BaseConverter):
    id = "text-to-pdf"
    label = "Text & Markup to PDF"
    category = "document"
    source_exts = ("md", "txt", "html")
    target_exts = ("pdf",)

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        text = input_bytes.decode("utf-8-sig")
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        if source_ext == "txt":
            pdf.set_font("Courier", size=10)
            pdf.multi_cell(0, 5.5, safe_latin1(text))
        elif source_ext == "md":
            html = markdown.markdown(text, extensions=["tables", "fenced_code"])
            pdf.set_font("Helvetica", size=11)
            pdf.write_html(safe_latin1(html))
        else:
            pdf.set_font("Helvetica", size=11)
            pdf.write_html(safe_latin1(text))

        return bytes(pdf.output())
