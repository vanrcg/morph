from __future__ import annotations

import io
import zipfile

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image

from api.converters import ConversionError, registry
from api.converters.base import MAX_FILE_SIZE_BYTES
from api.index import app

client = TestClient(app)


def _make_image(fmt: str, mode: str = "RGBA") -> bytes:
    color = (245, 158, 11, 200) if mode == "RGBA" else (245, 158, 11)
    img = Image.new(mode, (32, 32), color=color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_docx() -> bytes:
    doc = Document()
    doc.add_heading("Morph Report", level=1)
    doc.add_paragraph("Modular conversion test — smart quotes \u201chello\u201d.")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Key"
    tbl.cell(0, 1).text = "Value"
    tbl.cell(1, 0).text = "Engine"
    tbl.cell(1, 1).text = "morph"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_formats_endpoint_discovers_all_mvp_converters() -> None:
    res = client.get("/api/py/formats")
    assert res.status_code == 200
    body = res.json()

    assert body["limits"] == {"maxFileSizeMb": 25, "maxBatchFiles": 10}
    ids = {c["id"] for c in body["converters"]}
    assert ids == {
        "data-cross",
        "data-to-pdf",
        "docx-extract",
        "docx-to-pdf",
        "image-convert",
        "image-to-pdf",
        "pdf-compress",
        "pdf-extract",
        "text-cross",
        "text-to-pdf",
    }
    assert "pdf" in body["sources"]["png"]
    assert "webp" in body["sources"]["png"]
    assert "pdf" in body["sources"]["docx"]
    assert "pdf" in body["sources"]["csv"]


@pytest.mark.parametrize(
    ("ext", "pil_fmt", "mode"),
    [
        ("png", "PNG", "RGBA"),
        ("jpg", "JPEG", "RGB"),
        ("webp", "WEBP", "RGBA"),
        ("gif", "GIF", "P"),
    ],
)
def test_image_to_pdf(ext: str, pil_fmt: str, mode: str) -> None:
    src = _make_image(pil_fmt, mode=mode)
    out = registry.convert_one(src, ext, "pdf")
    assert out.startswith(b"%PDF-")


def test_image_format_conversions() -> None:
    png = _make_image("PNG", mode="RGBA")

    webp = registry.convert_one(png, "png", "webp")
    assert webp[:4] == b"RIFF" and webp[8:12] == b"WEBP"

    jpg = registry.convert_one(webp, "webp", "jpg")
    assert jpg.startswith(b"\xff\xd8\xff")

    png_back = registry.convert_one(jpg, "jpg", "png")
    assert png_back.startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize(
    ("ext", "payload"),
    [
        ("txt", b"Plain text line 1\nLine 2 \xe2\x80\x94 utf8"),
        ("md", b"# Heading\n\n- item **one**\n- item `two`\n"),
        ("html", b"<h1>Title</h1><p>Hello <b>morph</b></p>"),
    ],
)
def test_text_and_markup_to_pdf(ext: str, payload: bytes) -> None:
    out = registry.convert_one(payload, ext, "pdf")
    assert out.startswith(b"%PDF-")


def test_data_to_pdf() -> None:
    csv_out = registry.convert_one(b"name,role\nvanrcg,builder\nmorph,engine\n", "csv", "pdf")
    assert csv_out.startswith(b"%PDF-")

    json_out = registry.convert_one(b'{"service":"morph","ttl_sec":300}', "json", "pdf")
    assert json_out.startswith(b"%PDF-")


def test_docx_to_pdf() -> None:
    out = registry.convert_one(_make_docx(), "docx", "pdf")
    assert out.startswith(b"%PDF-")


def test_batch_zip_and_name_deduplication() -> None:
    items = [
        ("note.md", b"# One"),
        ("note.txt", b"Two"),
    ]
    zip_bytes = registry.convert_batch_zip(items, "pdf")
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = sorted(zf.namelist())
        assert names == ["note.pdf", "note_1.pdf"]
        for name in names:
            assert zf.read(name).startswith(b"%PDF-")


def test_error_paths() -> None:
    with pytest.raises(ConversionError) as exc_pair:
        registry.convert_one(b"hello", "txt", "webp")
    assert exc_pair.value.code == "UNSUPPORTED_PAIR"

    with pytest.raises(ConversionError) as exc_spoof:
        registry.convert_one(b"not a png", "png", "pdf")
    assert exc_spoof.value.code == "INVALID_INPUT"

    with pytest.raises(ConversionError) as exc_json:
        registry.convert_one(b"{bad json", "json", "pdf")
    assert exc_json.value.code == "INVALID_INPUT"

    with pytest.raises(ConversionError) as exc_size:
        registry.convert_one(b"a" * (MAX_FILE_SIZE_BYTES + 1), "txt", "pdf")
    assert exc_size.value.code == "FILE_TOO_LARGE"

    with pytest.raises(ConversionError) as exc_batch:
        registry.convert_batch_zip([("a.txt", b"x")] * 11, "pdf")
    assert exc_batch.value.code == "INVALID_INPUT"
