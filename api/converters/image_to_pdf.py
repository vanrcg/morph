from __future__ import annotations

import io
from typing import Any

import img2pdf
from PIL import Image, ImageOps

from api.converters.base import BaseConverter

_PAGE_SIZES_MM: dict[str, tuple[float, float]] = {
    "a4": (210.0, 297.0),
    "letter": (215.9, 279.4),
}

_MARGINS_MM: dict[str, float] = {
    "none": 0.0,
    "small": 10.0,
    "normal": 20.0,
}


class ImageToPdfConverter(BaseConverter):
    id = "image-to-pdf"
    label = "Images to PDF"
    category = "image"
    source_exts = ("png", "jpg", "jpeg", "webp", "gif")
    target_exts = ("pdf",)
    options_schema = {
        "pageSize": ["fit", "a4", "letter"],
        "orientation": ["auto", "portrait", "landscape"],
        "margin": ["none", "small", "normal"],
    }

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        opts = options or {}
        page_size = str(opts.get("pageSize", "fit")).strip().lower()
        orientation = str(opts.get("orientation", "auto")).strip().lower()
        margin = str(opts.get("margin", "none")).strip().lower()

        with Image.open(io.BytesIO(input_bytes)) as raw_img:
            img = ImageOps.exif_transpose(raw_img)
            if img.mode in ("RGBA", "LA", "P"):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                rgb = bg
            elif img.mode != "RGB":
                rgb = img.convert("RGB")
            else:
                rgb = img.copy()

            img_w, img_h = rgb.size
            buf = io.BytesIO()
            rgb.save(buf, format="PNG")
            png_bytes = buf.getvalue()

        layout_fun = None
        if page_size in _PAGE_SIZES_MM:
            w_mm, h_mm = _PAGE_SIZES_MM[page_size]
            if orientation == "landscape" or (orientation == "auto" and img_w > img_h):
                w_mm, h_mm = h_mm, w_mm
            border_mm = _MARGINS_MM.get(margin, 0.0)
            pagesize = (img2pdf.mm_to_pt(w_mm), img2pdf.mm_to_pt(h_mm))
            border = (img2pdf.mm_to_pt(border_mm), img2pdf.mm_to_pt(border_mm))
            layout_fun = img2pdf.get_layout_fun(pagesize=pagesize, border=border)

        pdf_bytes = (
            img2pdf.convert(png_bytes, layout_fun=layout_fun)
            if layout_fun is not None
            else img2pdf.convert(png_bytes)
        )
        if pdf_bytes is None:
            raise RuntimeError("img2pdf returned empty output.")
        return pdf_bytes
