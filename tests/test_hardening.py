from __future__ import annotations

import io
import time
import zipfile

from PIL import Image

from api.converters import registry


def test_high_res_image_to_pdf_latency() -> None:
    """Ensure a 2400x1600 image converts to PDF well inside Vercel Hobby timeout."""
    img = Image.new("RGB", (2400, 1600), color=(245, 158, 11))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    payload = buf.getvalue()

    t0 = time.perf_counter()
    pdf_bytes = registry.convert_one(payload, "jpg", "pdf")
    elapsed = time.perf_counter() - t0

    assert pdf_bytes.startswith(b"%PDF-")
    assert elapsed < 5.0, f"Conversion took too long: {elapsed:.2f}s"


def test_max_batch_10_files_zip_latency() -> None:
    """Ensure a max 10-file mixed batch converts and zips well under 5 seconds."""
    png_buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(245, 158, 11)).save(png_buf, format="PNG")
    jpg_buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(28, 25, 23)).save(jpg_buf, format="JPEG")

    items: list[tuple[str, bytes]] = []
    for i in range(5):
        items.append((f"img_{i}.png", png_buf.getvalue()))
    for i in range(5):
        items.append((f"photo_{i}.jpg", jpg_buf.getvalue()))

    t0 = time.perf_counter()
    zip_bytes = registry.convert_batch_zip(items, "pdf")
    elapsed = time.perf_counter() - t0

    assert elapsed < 5.0, f"10-file batch took too long: {elapsed:.2f}s"
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        assert len(zf.namelist()) == 10
        for name in zf.namelist():
            assert zf.read(name).startswith(b"%PDF-")
