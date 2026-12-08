from __future__ import annotations

import io
import random

from fpdf import FPDF
from PIL import Image
from pypdf import PdfReader

from api.converters import registry


def _make_noisy_image(width: int, height: int, fmt: str, **save_kwargs: object) -> bytes:
    rng = random.Random(42)
    raw = bytes(rng.getrandbits(8) for _ in range(width * height * 3))
    img = Image.frombytes("RGB", (width, height), raw)
    buf = io.BytesIO()
    img.save(buf, format=fmt, **save_kwargs)
    return buf.getvalue()


def _make_pdf_with_embedded_image() -> bytes:
    img_bytes = _make_noisy_image(400, 300, "PNG")
    pdf = FPDF()
    pdf.set_compression(False)
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    for i in range(40):
        pdf.cell(
            0,
            6,
            f"Line {i}: repeated uncompressed content stream payload.",
            new_x="LMARGIN",
            new_y="NEXT",
        )
    pdf.image(io.BytesIO(img_bytes), w=120)
    pdf.set_title("Test Metadata Title")
    pdf.set_author("Morph Test Author")
    return bytes(pdf.output())


def test_jpeg_compression_presets_and_exif_policy() -> None:
    exif = Image.Exif()
    exif[0x010F] = "MorphCamera"  # Make tag
    src = _make_noisy_image(240, 180, "JPEG", quality=98, exif=exif.tobytes())

    lossless = registry.convert_one(src, "jpg", "jpg", options={"preset": "lossless"})
    balanced = registry.convert_one(src, "jpg", "jpg", options={"preset": "balanced"})
    maximum = registry.convert_one(src, "jpg", "jpg", options={"preset": "maximum"})

    assert lossless.startswith(b"\xff\xd8\xff")
    assert balanced.startswith(b"\xff\xd8\xff")
    assert maximum.startswith(b"\xff\xd8\xff")

    assert len(maximum) < len(balanced) < len(src)

    # Lossless preserves EXIF; balanced strips EXIF
    with Image.open(io.BytesIO(lossless)) as im_l:
        assert im_l.getexif().get(0x010F) == "MorphCamera"
    with Image.open(io.BytesIO(balanced)) as im_b:
        assert im_b.getexif().get(0x010F) is None


def test_png_and_webp_and_gif_same_format_optimization() -> None:
    png_src = _make_noisy_image(180, 140, "PNG", compress_level=0)
    png_out = registry.convert_one(png_src, "png", "png", options={"preset": "maximum"})
    assert png_out.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(png_out) < len(png_src)

    webp_src = _make_noisy_image(180, 140, "WEBP", lossless=True)
    webp_out = registry.convert_one(webp_src, "webp", "webp", options={"preset": "balanced"})
    assert webp_out[:4] == b"RIFF" and webp_out[8:12] == b"WEBP"
    assert len(webp_out) < len(webp_src)

    gif_src = _make_noisy_image(120, 90, "GIF")
    gif_out = registry.convert_one(gif_src, "gif", "gif", options={"preset": "maximum"})
    assert gif_out.startswith((b"GIF87a", b"GIF89a"))
    assert len(gif_out) <= len(gif_src)


def test_image_max_size_kb_binary_search() -> None:
    src = _make_noisy_image(360, 270, "JPEG", quality=98)
    assert len(src) > 25 * 1024

    target_kb = 12
    out = registry.convert_one(
        src,
        "jpg",
        "jpg",
        options={"preset": "balanced", "maxSizeKb": target_kb},
    )
    assert out.startswith(b"\xff\xd8\xff")
    assert len(out) <= target_kb * 1024


def test_never_grow_guarantee_for_tiny_image() -> None:
    # Already ultra-tiny 1x1 PNG
    img = Image.new("RGB", (1, 1), color=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True, compress_level=9)
    tiny = buf.getvalue()

    out = registry.convert_one(tiny, "png", "png", options={"preset": "lossless"})
    assert len(out) <= len(tiny)


def test_pdf_compression_presets_and_metadata_stripping() -> None:
    src = _make_pdf_with_embedded_image()

    lossless = registry.convert_one(src, "pdf", "pdf", options={"preset": "lossless"})
    balanced = registry.convert_one(src, "pdf", "pdf", options={"preset": "balanced"})
    maximum = registry.convert_one(src, "pdf", "pdf", options={"preset": "maximum"})

    assert lossless.startswith(b"%PDF-")
    assert balanced.startswith(b"%PDF-")
    assert maximum.startswith(b"%PDF-")

    assert len(lossless) < len(src)
    assert len(balanced) <= len(lossless)
    assert len(maximum) <= len(balanced)

    # Balanced strips PDF metadata while lossless preserves it
    r_lossless = PdfReader(io.BytesIO(lossless))
    r_balanced = PdfReader(io.BytesIO(balanced))
    assert r_lossless.metadata and r_lossless.metadata.get("/Title") == "Test Metadata Title"
    assert not (r_balanced.metadata and r_balanced.metadata.get("/Title"))
