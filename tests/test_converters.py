from __future__ import annotations

import io
import zipfile

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

from api.converters import ConversionError, registry
from api.converters.base import MAX_FILE_SIZE_BYTES
from api.index import app

client = TestClient(app)


def _make_image(
    fmt: str,
    mode: str = "RGBA",
    size: tuple[int, int] = (32, 32),
) -> bytes:
    color = (245, 158, 11, 200) if mode == "RGBA" else (245, 158, 11)
    img = Image.new(mode, size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_pdf(pages: int = 1) -> bytes:
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page(width=400, height=600)
        page.insert_text((50, 80), f"mOrph Page {i + 1}", fontsize=18)
    return doc.tobytes()


def test_formats_endpoint_discovers_media_and_pdf_converters() -> None:
    res = client.get("/api/py/formats")
    assert res.status_code == 200
    body = res.json()

    assert body["limits"] == {"maxFileSizeMb": 25, "maxBatchFiles": 10}
    ids = {c["id"] for c in body["converters"]}
    assert ids == {
        "image-convert",
        "image-to-pdf",
        "pdf-compress",
        "pdf-to-images",
    }
    assert "pdf" in body["sources"]["png"]
    assert "webp" in body["sources"]["png"]
    assert "png" in body["sources"]["pdf"]
    assert "pdf" in body["sources"]["pdf"]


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


def test_image_to_pdf_layout_options() -> None:
    wide_img = _make_image("PNG", mode="RGB", size=(400, 200))

    # A4 portrait forced
    p_bytes = registry.convert_one(
        wide_img,
        "png",
        "pdf",
        options={"pageSize": "a4", "orientation": "portrait", "margin": "small"},
    )
    p_box = PdfReader(io.BytesIO(p_bytes)).pages[0].mediabox
    assert float(p_box.height) > float(p_box.width)

    # A4 landscape (auto-detected from wide image)
    l_bytes = registry.convert_one(
        wide_img,
        "png",
        "pdf",
        options={"pageSize": "a4", "orientation": "auto", "margin": "normal"},
    )
    l_box = PdfReader(io.BytesIO(l_bytes)).pages[0].mediabox
    assert float(l_box.width) > float(l_box.height)

    # Letter landscape forced
    lt_bytes = registry.convert_one(
        wide_img,
        "png",
        "pdf",
        options={"pageSize": "letter", "orientation": "landscape", "margin": "none"},
    )
    lt_box = PdfReader(io.BytesIO(lt_bytes)).pages[0].mediabox
    assert float(lt_box.width) > float(lt_box.height)


def test_image_format_conversions() -> None:
    png = _make_image("PNG", mode="RGBA")

    webp = registry.convert_one(png, "png", "webp")
    assert webp[:4] == b"RIFF" and webp[8:12] == b"WEBP"

    jpg = registry.convert_one(webp, "webp", "jpg")
    assert jpg.startswith(b"\xff\xd8\xff")

    png_back = registry.convert_one(jpg, "jpg", "png")
    assert png_back.startswith(b"\x89PNG\r\n\x1a\n")


def test_pdf_to_images_single_and_multipage_zip() -> None:
    single_pdf = _make_pdf(pages=1)
    png_150 = registry.convert_one(single_pdf, "pdf", "png", options={"dpi": 150})
    png_300 = registry.convert_one(single_pdf, "pdf", "png", options={"dpi": 300})
    assert png_150.startswith(b"\x89PNG\r\n\x1a\n")
    assert png_300.startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(io.BytesIO(png_150)) as im150, Image.open(io.BytesIO(png_300)) as im300:
        assert im300.width > im150.width

    jpg_out = registry.convert_one(single_pdf, "pdf", "jpg", options={"preset": "balanced"})
    assert jpg_out.startswith(b"\xff\xd8\xff")

    webp_out = registry.convert_one(single_pdf, "pdf", "webp", options={"preset": "lossless"})
    assert webp_out[:4] == b"RIFF" and webp_out[8:12] == b"WEBP"

    multi_pdf = _make_pdf(pages=3)
    zip_out = registry.convert_one(multi_pdf, "pdf", "png", options={"dpi": 150})
    assert zip_out.startswith(b"PK\x03\x04")
    with zipfile.ZipFile(io.BytesIO(zip_out)) as zf:
        assert sorted(zf.namelist()) == ["page_1.png", "page_2.png", "page_3.png"]
        for name in zf.namelist():
            assert zf.read(name).startswith(b"\x89PNG\r\n\x1a\n")


def test_batch_zip_and_name_deduplication() -> None:
    items = [
        ("photo.png", _make_image("PNG", mode="RGB")),
        ("photo.jpg", _make_image("JPEG", mode="RGB")),
    ]
    zip_bytes = registry.convert_batch_zip(items, "pdf")
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = sorted(zf.namelist())
        assert names == ["photo.pdf", "photo_1.pdf"]
        for name in names:
            assert zf.read(name).startswith(b"%PDF-")


def test_error_paths() -> None:
    with pytest.raises(ConversionError) as exc_pair:
        registry.convert_one(b"hello", "txt", "webp")
    assert exc_pair.value.code == "UNSUPPORTED_PAIR"

    with pytest.raises(ConversionError) as exc_spoof:
        registry.convert_one(b"not a png", "png", "pdf")
    assert exc_spoof.value.code == "INVALID_INPUT"

    with pytest.raises(ConversionError) as exc_pdf:
        registry.convert_one(b"not a pdf", "pdf", "png")
    assert exc_pdf.value.code == "INVALID_INPUT"

    with pytest.raises(ConversionError) as exc_size:
        registry.convert_one(b"\x89PNG\r\n\x1a\n" + b"a" * MAX_FILE_SIZE_BYTES, "png", "pdf")
    assert exc_size.value.code == "FILE_TOO_LARGE"

    with pytest.raises(ConversionError) as exc_batch:
        registry.convert_batch_zip([("a.png", _make_image("PNG"))] * 11, "pdf")
    assert exc_batch.value.code == "INVALID_INPUT"
