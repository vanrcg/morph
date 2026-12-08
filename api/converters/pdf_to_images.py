from __future__ import annotations

import io
import zipfile
from typing import Any

import fitz
from PIL import Image

from api.converters.base import BaseConverter, ConversionError

_MAX_PDF_PAGES = 50
_ALLOWED_DPI = {150, 200, 300}

_PIL_FORMAT = {
    "png": "PNG",
    "jpg": "JPEG",
    "webp": "WEBP",
}

_PRESET_QUALITY = {
    "lossless": {"JPEG": 95, "WEBP": 100},
    "balanced": {"JPEG": 85, "WEBP": 82},
    "maximum": {"JPEG": 65, "WEBP": 65},
}


def _parse_dpi(options: dict[str, Any] | None) -> int:
    raw = (options or {}).get("dpi", 150)
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return 150
    return val if val in _ALLOWED_DPI else 150


def _parse_preset(options: dict[str, Any] | None) -> str:
    raw = str((options or {}).get("preset", "balanced")).strip().lower()
    return raw if raw in _PRESET_QUALITY else "balanced"


def _encode_pixmap(pix: fitz.Pixmap, target_ext: str, preset: str) -> bytes:
    mode = "RGBA" if pix.alpha else "RGB"
    img = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
    pil_fmt = _PIL_FORMAT[target_ext]

    if pil_fmt == "JPEG" and img.mode != "RGB":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "RGBA":
            bg.paste(img, mask=img.split()[-1])
        else:
            bg = img.convert("RGB")
        img = bg

    buf = io.BytesIO()
    if pil_fmt == "PNG":
        if preset == "maximum":
            img = img.quantize(
                colors=256,
                method=Image.Quantize.FASTOCTREE if img.mode == "RGBA" else Image.Quantize.MEDIANCUT,
            )
        img.save(buf, format="PNG", optimize=True, compress_level=9)
    elif pil_fmt == "JPEG":
        img.save(
            buf,
            format="JPEG",
            quality=_PRESET_QUALITY[preset]["JPEG"],
            optimize=True,
            progressive=preset != "lossless",
        )
    else:
        img.save(
            buf,
            format="WEBP",
            lossless=preset == "lossless",
            quality=_PRESET_QUALITY[preset]["WEBP"],
            method=6,
        )
    return buf.getvalue()


class PdfToImagesConverter(BaseConverter):
    id = "pdf-to-images"
    label = "PDF to Images"
    category = "image"
    source_exts = ("pdf",)
    target_exts = ("png", "jpg", "webp")
    options_schema = {
        "dpi": [150, 200, 300],
        "preset": ["lossless", "balanced", "maximum"],
    }

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        dpi = _parse_dpi(options)
        preset = _parse_preset(options)

        try:
            pdf_doc = fitz.open(stream=input_bytes, filetype="pdf")
        except Exception as exc:
            raise ConversionError("INVALID_INPUT", f"Unable to read PDF: {exc}") from exc

        try:
            if pdf_doc.is_encrypted:
                raise ConversionError(
                    "INVALID_INPUT", "Password-protected PDFs cannot be rendered."
                )
            page_count = len(pdf_doc)
            if page_count == 0:
                raise ConversionError("INVALID_INPUT", "PDF contains no pages.")
            if page_count > _MAX_PDF_PAGES:
                raise ConversionError(
                    "INVALID_INPUT",
                    f"PDF has {page_count} pages (maximum {_MAX_PDF_PAGES} pages for image rendering).",
                )

            scale = dpi / 72.0
            mat = fitz.Matrix(scale, scale)

            if page_count == 1:
                pix = pdf_doc[0].get_pixmap(matrix=mat, alpha=False)
                return _encode_pixmap(pix, target_ext, preset)

            zip_buf = io.BytesIO()
            with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
                for idx, page in enumerate(pdf_doc, start=1):
                    pix = page.get_pixmap(matrix=mat, alpha=False)
                    img_bytes = _encode_pixmap(pix, target_ext, preset)
                    zf.writestr(f"page_{idx}.{target_ext}", img_bytes)
            return zip_buf.getvalue()
        finally:
            pdf_doc.close()
