from __future__ import annotations

import csv
import io
import json

import pytest
from docx import Document
from fpdf import FPDF
from PIL import Image

from api.converters import ConversionError, registry


def _make_text_pdf() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 8, "Page One Heading", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, "Hello from mOrph PDF.", new_x="LMARGIN", new_y="NEXT")
    pdf.add_page()
    pdf.cell(0, 8, "Page Two Content", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def _make_image_only_pdf() -> bytes:
    img = Image.new("RGB", (64, 64), color=(245, 158, 11))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    pdf = FPDF()
    pdf.add_page()
    pdf.image(io.BytesIO(buf.getvalue()), w=40)
    return bytes(pdf.output())


def _make_rich_docx() -> bytes:
    doc = Document()
    doc.add_heading("Project Spec", level=1)
    p = doc.add_paragraph()
    r = p.add_run("Bold lead")
    r.bold = True
    p.add_run(" and normal text.")
    doc.add_paragraph("Bullet item", style="List Bullet")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Col1"
    tbl.cell(0, 1).text = "Col2"
    tbl.cell(1, 0).text = "A"
    tbl.cell(1, 1).text = "B"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_csv_and_json_cross_conversions() -> None:
    csv_in = b"name,role\nvanrcg,builder\nmorph,engine\n"

    # CSV -> JSON
    as_json = json.loads(registry.convert_one(csv_in, "csv", "json").decode("utf-8"))
    assert as_json == [
        {"name": "vanrcg", "role": "builder"},
        {"name": "morph", "role": "engine"},
    ]

    # CSV -> MD / HTML / TXT
    as_md = registry.convert_one(csv_in, "csv", "md").decode("utf-8")
    assert "| name | role |" in as_md and "| vanrcg | builder |" in as_md

    as_html = registry.convert_one(csv_in, "csv", "html").decode("utf-8")
    assert "<!DOCTYPE html>" in as_html and "<table>" in as_html and "<td>vanrcg</td>" in as_html

    as_txt = registry.convert_one(csv_in, "csv", "txt").decode("utf-8")
    assert "vanrcg" in as_txt and "engine" in as_txt

    # Nested JSON -> CSV (dot-flattened + array JSON-stringified)
    nested_json = json.dumps(
        [{"user": {"name": "Alice", "age": 30}, "tags": ["a", "b"]}]
    ).encode("utf-8")
    flat_csv = registry.convert_one(nested_json, "json", "csv").decode("utf-8")
    rows = list(csv.reader(io.StringIO(flat_csv)))
    assert rows[0] == ["user.name", "user.age", "tags"]
    assert rows[1] == ["Alice", "30", '["a", "b"]']

    # Single root object JSON -> CSV wraps as 1 row
    single_obj = json.dumps({"service": "morph", "ttl": 300}).encode("utf-8")
    single_csv = registry.convert_one(single_obj, "json", "csv").decode("utf-8")
    assert "service,ttl" in single_csv and "morph,300" in single_csv

    # JSON -> MD / HTML / TXT
    assert "| service | ttl |" in registry.convert_one(single_obj, "json", "md").decode("utf-8")
    assert "<!DOCTYPE html>" in registry.convert_one(single_obj, "json", "html").decode("utf-8")
    assert '"service": "morph"' in registry.convert_one(single_obj, "json", "txt").decode("utf-8")

    # Bare primitive JSON -> CSV fails with 400 INVALID_INPUT
    with pytest.raises(ConversionError) as exc:
        registry.convert_one(b"42", "json", "csv")
    assert exc.value.code == "INVALID_INPUT"


def test_text_and_markup_cross_conversions() -> None:
    md_in = b"# Title\n\nHello **world**.\n\n- one\n- two\n"

    # MD -> HTML / TXT / DOCX
    md_html = registry.convert_one(md_in, "md", "html").decode("utf-8")
    assert "<!DOCTYPE html>" in md_html and "<h1>Title</h1>" in md_html and "<strong>world</strong>" in md_html

    md_txt = registry.convert_one(md_in, "md", "txt").decode("utf-8")
    assert "Title" in md_txt and "Hello world." in md_txt

    md_docx = registry.convert_one(md_in, "md", "docx")
    assert md_docx.startswith(b"PK\x03\x04")
    doc = Document(io.BytesIO(md_docx))
    assert any("Title" in p.text for p in doc.paragraphs)

    # HTML -> MD / TXT / DOCX
    html_in = b"<h1>Doc</h1><p>Visit <a href='https://vanrcg.tech'>site</a> and <b>bold</b>.</p>"
    html_md = registry.convert_one(html_in, "html", "md").decode("utf-8")
    assert "# Doc" in html_md and "[site](https://vanrcg.tech)" in html_md and "**bold**" in html_md

    html_txt = registry.convert_one(html_in, "html", "txt").decode("utf-8")
    assert "Doc" in html_txt and "Visit site" in html_txt

    html_docx = registry.convert_one(html_in, "html", "docx")
    assert html_docx.startswith(b"PK\x03\x04")

    # TXT -> HTML / MD / DOCX
    txt_in = b"First paragraph.\n\nSecond paragraph."
    txt_html = registry.convert_one(txt_in, "txt", "html").decode("utf-8")
    assert "<!DOCTYPE html>" in txt_html and "<p>First paragraph.</p>" in txt_html

    assert registry.convert_one(txt_in, "txt", "md").decode("utf-8").startswith("First paragraph.")
    assert registry.convert_one(txt_in, "txt", "docx").startswith(b"PK\x03\x04")


def test_docx_extract_to_txt_md_html() -> None:
    docx_in = _make_rich_docx()

    txt = registry.convert_one(docx_in, "docx", "txt").decode("utf-8")
    assert "Project Spec" in txt and "Col1\tCol2" in txt

    md = registry.convert_one(docx_in, "docx", "md").decode("utf-8")
    assert "# Project Spec" in md and "**Bold lead**" in md and "| Col1 | Col2 |" in md

    html_out = registry.convert_one(docx_in, "docx", "html").decode("utf-8")
    assert "<!DOCTYPE html>" in html_out and "<h1>Project Spec</h1>" in html_out and "<strong>Bold lead</strong>" in html_out and "<table>" in html_out


def test_pdf_extract_and_scanned_pdf_rejection() -> None:
    pdf_in = _make_text_pdf()

    txt = registry.convert_one(pdf_in, "pdf", "txt").decode("utf-8")
    assert "Page One Heading" in txt and "Page Two Content" in txt

    md = registry.convert_one(pdf_in, "pdf", "md").decode("utf-8")
    assert "Page One Heading" in md and "---" in md and "Page Two Content" in md

    html_out = registry.convert_one(pdf_in, "pdf", "html").decode("utf-8")
    assert "<!DOCTYPE html>" in html_out and "<hr>" in html_out and "Page One Heading" in html_out

    docx_out = registry.convert_one(pdf_in, "pdf", "docx")
    assert docx_out.startswith(b"PK\x03\x04")
    doc = Document(io.BytesIO(docx_out))
    joined = "\n".join(p.text for p in doc.paragraphs)
    assert "Page One Heading" in joined and "Page Two Content" in joined

    # Image-only / scanned PDF -> 400 INVALID_INPUT
    with pytest.raises(ConversionError) as exc:
        registry.convert_one(_make_image_only_pdf(), "pdf", "txt")
    assert exc.value.code == "INVALID_INPUT"
    assert "OCR" in exc.value.message


def test_unicode_pdf_and_wide_csv_landscape_and_md_docx_tables() -> None:
    from pypdf import PdfReader

    # MD -> PDF with Unicode & fenced code uses DejaVu fonts
    md_pdf = registry.convert_one(
        "## Café — “Smart Quotes”\n\n```python\nx = 1\n```\n".encode("utf-8"),
        "md",
        "pdf",
    )
    assert md_pdf.startswith(b"%PDF-")
    assert b"DejaVuSans" in md_pdf
    assert b"DejaVuSansMono" in md_pdf

    # Wide CSV (>= 7 cols) -> PDF auto-switches to landscape A4
    wide_csv = (
        "c1,c2,c3,c4,c5,c6,c7,c8\n"
        "a,b,c,d,e,f,g,h\n"
    ).encode("utf-8")
    csv_pdf = registry.convert_one(wide_csv, "csv", "pdf")
    reader = PdfReader(io.BytesIO(csv_pdf))
    box = reader.pages[0].mediabox
    assert float(box.width) > float(box.height)

    # MD -> DOCX preserves tables, ordered lists, code, and blockquotes
    rich_md = (
        "# Spec\n\n"
        "> Quoted note\n\n"
        "1. First step\n"
        "2. Second step\n\n"
        "| Key | Val |\n| --- | --- |\n| Engine | `morph` |\n"
    ).encode("utf-8")
    docx_bytes = registry.convert_one(rich_md, "md", "docx")
    doc = Document(io.BytesIO(docx_bytes))
    assert len(doc.tables) == 1
    assert doc.tables[0].cell(0, 0).text == "Key"
    assert doc.tables[0].cell(1, 1).text == "morph"
    assert any(p.style and "List Number" in p.style.name for p in doc.paragraphs)


def test_pdf_to_docx_rich_layout_fonts_colors_tables_and_images() -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(217, 119, 6)
    pdf.cell(0, 10, "Amber Heading", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 7, "Body text paragraph.", new_x="LMARGIN", new_y="NEXT")

    with pdf.table() as tbl:
        r0 = tbl.row()
        r0.cell("Metric")
        r0.cell("Value")
        r1 = tbl.row()
        r1.cell("Latency")
        r1.cell("120ms")

    img = Image.new("RGB", (80, 40), color=(245, 158, 11))
    ibuf = io.BytesIO()
    img.save(ibuf, format="PNG")
    pdf.ln(4)
    pdf.image(io.BytesIO(ibuf.getvalue()), w=40)

    docx_bytes = registry.convert_one(bytes(pdf.output()), "pdf", "docx")
    assert docx_bytes.startswith(b"PK\x03\x04")
    doc = Document(io.BytesIO(docx_bytes))

    # Bold + amber color preserved on heading run
    heading_runs = [r for p in doc.paragraphs for r in p.runs if "Amber Heading" in r.text]
    assert heading_runs
    assert heading_runs[0].bold is True
    assert heading_runs[0].font.color.rgb is not None
    assert str(heading_runs[0].font.color.rgb).upper() == "D97706"

    # Table and embedded image preserved
    assert len(doc.tables) >= 1
    assert len(doc.inline_shapes) >= 1
