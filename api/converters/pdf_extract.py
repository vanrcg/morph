from __future__ import annotations

import html
import io
from typing import Any

from docx import Document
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
        pages = _extract_pdf_pages(input_bytes)
        non_empty = [p for p in pages if p]

        if target_ext == "txt":
            return ("\n\n".join(non_empty) + "\n").encode("utf-8")

        if target_ext == "md":
            return ("\n\n---\n\n".join(non_empty) + "\n").encode("utf-8")

        if target_ext == "html":
            sections: list[str] = []
            for page_txt in non_empty:
                paras = [
                    "<p>" + html.escape(line).replace("\n", "<br>") + "</p>"
                    for line in page_txt.split("\n\n")
                    if line.strip()
                ]
                sections.append("\n".join(paras))
            return wrap_html_document("\n<hr>\n".join(sections), title="PDF Extract")

        # target_ext == "docx"
        doc = Document()
        for idx, page_txt in enumerate(non_empty):
            if idx > 0:
                doc.add_page_break()
            for para_txt in page_txt.splitlines():
                cleaned = para_txt.strip()
                if cleaned:
                    doc.add_paragraph(cleaned)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()
