from __future__ import annotations

import re
from typing import Any

import markdown
from fpdf import FPDF

from api.converters.base import BaseConverter, register_dejavu_fonts, safe_latin1


def _style_code_blocks(html_body: str, mono_family: str) -> str:
    """Ensure <code>/<pre> blocks render in the registered monospace Unicode font."""
    styled = re.sub(
        r"<code([^>]*)>",
        rf'<font face="{mono_family}" size="9.5"><code\1>',
        html_body,
        flags=re.IGNORECASE,
    )
    styled = re.sub(r"</code>", "</code></font>", styled, flags=re.IGNORECASE)
    return styled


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
        needed = ("mono",) if source_ext == "txt" else ("sans", "mono")
        unicode_ok = register_dejavu_fonts(pdf, families=needed)
        sans = "dv-sans" if unicode_ok else "Helvetica"
        mono = "dv-mono" if unicode_ok else "Courier"
        clean = (lambda s: s) if unicode_ok else safe_latin1

        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        if source_ext == "txt":
            pdf.set_font(mono, size=10)
            pdf.multi_cell(0, 5.5, clean(text))
        elif source_ext == "md":
            html_body = markdown.markdown(text, extensions=["tables", "fenced_code"])
            pdf.set_font(sans, size=11)
            pdf.write_html(clean(_style_code_blocks(html_body, mono)))
        else:
            pdf.set_font(sans, size=11)
            pdf.write_html(clean(_style_code_blocks(text, mono)))

        return bytes(pdf.output())
