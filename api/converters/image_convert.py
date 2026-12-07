from __future__ import annotations

import io
from typing import Any

from PIL import Image

from api.converters.base import BaseConverter

_PIL_FORMAT = {
    "png": "PNG",
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "webp": "WEBP",
}


class ImageConvertConverter(BaseConverter):
    id = "image-convert"
    label = "Image Format Converter"
    category = "image"
    source_exts = ("png", "jpg", "jpeg", "webp")
    target_exts = ("png", "jpg", "webp")

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        pil_fmt = _PIL_FORMAT[target_ext]
        quality = int((options or {}).get("quality", 90))

        with Image.open(io.BytesIO(input_bytes)) as img:
            out_img: Image.Image = img
            if pil_fmt == "JPEG" and img.mode in ("RGBA", "LA", "P"):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                out_img = bg
            elif pil_fmt == "JPEG" and img.mode != "RGB":
                out_img = img.convert("RGB")

            buf = io.BytesIO()
            save_kwargs: dict[str, Any] = {}
            if pil_fmt in ("JPEG", "WEBP"):
                save_kwargs["quality"] = max(1, min(100, quality))
            out_img.save(buf, format=pil_fmt, **save_kwargs)
            return buf.getvalue()
