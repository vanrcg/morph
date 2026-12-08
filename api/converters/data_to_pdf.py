from __future__ import annotations

import csv
import io
import json
from typing import Any

from fpdf import FPDF
from fpdf.fonts import FontFace

from api.converters.base import (
    BaseConverter,
    ConversionError,
    register_dejavu_fonts,
    safe_latin1,
)

_WIDE_CSV_COL_THRESHOLD = 7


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

        if source_ext == "json":
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ConversionError("INVALID_INPUT", f"Invalid JSON: {exc}") from exc
            formatted = json.dumps(parsed, indent=2, ensure_ascii=False)
            pdf = FPDF()
            unicode_ok = register_dejavu_fonts(pdf, families=("mono",))
            mono = "dv-mono" if unicode_ok else "Courier"
            clean = (lambda s: s) if unicode_ok else safe_latin1
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()
            pdf.set_font(mono, size=9)
            pdf.multi_cell(0, 4.8, clean(formatted))
            return bytes(pdf.output())

        rows = list(csv.reader(io.StringIO(text)))
        if not rows:
            raise ConversionError("INVALID_INPUT", "CSV file contains no rows.")

        max_cols = max(len(r) for r in rows)
        orientation = "L" if max_cols >= _WIDE_CSV_COL_THRESHOLD else "P"
        pdf = FPDF(orientation=orientation, unit="mm", format="A4")
        unicode_ok = register_dejavu_fonts(pdf, families=("sans",))
        sans = "dv-sans" if unicode_ok else "Helvetica"
        clean = (lambda s: s) if unicode_ok else safe_latin1

        pdf.set_auto_page_break(auto=True, margin=14)
        pdf.add_page()

        font_size = 7.5 if max_cols >= 10 else (8.5 if max_cols >= _WIDE_CSV_COL_THRESHOLD else 9.0)
        pdf.set_font(sans, size=font_size)
        pdf.set_draw_color(205, 205, 200)

        header_style = FontFace(
            family=sans,
            emphasis="B",
            size_pt=font_size,
            color=(28, 25, 23),
            fill_color=(245, 245, 244),
        )

        with pdf.table(
            headings_style=header_style,
            first_row_as_headings=len(rows) > 1,
            repeat_headings=1,
            line_height=4.8,
            padding=(1.4, 1.8),
        ) as table:
            for row_data in rows:
                padded = row_data + [""] * (max_cols - len(row_data))
                row = table.row()
                for cell in padded:
                    row.cell(clean(cell))

        return bytes(pdf.output())
