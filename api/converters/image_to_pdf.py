from __future__ import annotations

import io
from typing import Any

import img2pdf
from PIL import Image

from api.converters.base import BaseConverter


class ImageToPdfConverter(BaseConverter):
    id = "image-to-pdf"
    label = "Images to PDF"
    category = "image"
    source_exts = ("png", "jpg", "jpeg", "webp", "gif")
    target_exts = ("pdf",)

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        with Image.open(io.BytesIO(input_bytes)) as img:
            if img.mode in ("RGBA", "LA", "P"):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                rgb = bg
            elif img.mode != "RGB":
                rgb = img.convert("RGB")
            else:
                rgb = img.copy()

            buf = io.BytesIO()
            rgb.save(buf, format="PNG")
            pdf_bytes = img2pdf.convert(buf.getvalue())
            if pdf_bytes is None:
                raise RuntimeError("img2pdf returned empty output.")
            return pdf_bytes
