from __future__ import annotations

import csv
import io
import json
from typing import Any

from fpdf import FPDF

from api.converters.base import BaseConverter, ConversionError, safe_latin1


class DataToPdfConverter(BaseConverter):
    id = "data-to-pdf"
    label = "Structured Data to PDF"
    category = "data"
    source_exts = ("csv", "json")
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

        if source_ext == "json":
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ConversionError("INVALID_INPUT", f"Invalid JSON: {exc}") from exc
            formatted = json.dumps(parsed, indent=2, ensure_ascii=False)
            pdf.set_font("Courier", size=9)
            pdf.multi_cell(0, 4.8, safe_latin1(formatted))
            return bytes(pdf.output())

        rows = list(csv.reader(io.StringIO(text)))
        if not rows:
            raise ConversionError("INVALID_INPUT", "CSV file contains no rows.")

        max_cols = max(len(r) for r in rows)
        pdf.set_font("Helvetica", size=9)
        with pdf.table() as table:
            for row_data in rows:
                padded = row_data + [""] * (max_cols - len(row_data))
                row = table.row()
                for cell in padded:
                    row.cell(safe_latin1(cell))

        return bytes(pdf.output())
