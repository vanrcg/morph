from __future__ import annotations

import io
from typing import Any

from PIL import Image
from pypdf import PdfReader, PdfWriter

from api.converters.base import BaseConverter, ConversionError

_PDF_PRESET_CONFIG: dict[str, tuple[bool, int | None, int | None]] = {
    # preset -> (strip_metadata, image_quality, max_image_dim)
    "lossless": (False, None, None),
    "balanced": (True, 78, 1800),
    "maximum": (True, 55, 1200),
}

_MAX_SIZE_FALLBACK_PASSES: tuple[tuple[int, int], ...] = (
    (60, 1400),
    (45, 1000),
    (30, 800),
)


def _parse_preset(options: dict[str, Any] | None) -> str:
    raw = str((options or {}).get("preset", "balanced")).strip().lower()
    return raw if raw in _PDF_PRESET_CONFIG else "balanced"


def _parse_max_bytes(options: dict[str, Any] | None) -> int | None:
    raw = (options or {}).get("maxSizeKb")
    if raw is None or raw == "":
        return None
    try:
        kb = float(raw)
    except (TypeError, ValueError):
        return None
    if kb <= 0:
        return None
    return max(1024, int(kb * 1024))


def _compress_pdf_pass(
    input_bytes: bytes,
    *,
    strip_metadata: bool,
    image_quality: int | None,
    max_image_dim: int | None,
) -> bytes:
    try:
        reader = PdfReader(io.BytesIO(input_bytes))
    except Exception as exc:
        raise ConversionError("INVALID_INPUT", f"Unable to read PDF: {exc}") from exc

    if reader.is_encrypted:
        raise ConversionError(
            "INVALID_INPUT", "Password-protected PDFs cannot be compressed."
        )

    writer = PdfWriter(clone_from=reader)
    if strip_metadata:
        writer.metadata = None
        if "/Metadata" in writer.root_object:
            del writer.root_object["/Metadata"]

    for page in writer.pages:
        if image_quality is not None:
            try:
                for img_file in page.images:
                    try:
                        pil_img = img_file.image
                        if pil_img is None:
                            continue
                        w, h = pil_img.size
                        if max_image_dim and max(w, h) > max_image_dim:
                            scale = max_image_dim / max(w, h)
                            pil_img = pil_img.resize(
                                (max(1, int(w * scale)), max(1, int(h * scale))),
                                Image.Resampling.LANCZOS,
                            )
                        if pil_img.mode in ("RGB", "L"):
                            img_file.replace(pil_img, quality=image_quality)
                        elif pil_img.mode == "RGBA":
                            img_file.replace(pil_img, quality=image_quality)
                    except Exception:
                        continue
            except Exception:
                pass

        try:
            page.compress_content_streams(level=9)
        except Exception:
            pass

    try:
        writer.compress_identical_objects(remove_identicals=True, remove_orphans=True)
    except Exception:
        pass

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


class PdfCompressConverter(BaseConverter):
    id = "pdf-compress"
    label = "PDF Optimizer"
    category = "document"
    source_exts = ("pdf",)
    target_exts = ("pdf",)
    allow_same_ext = True
    options_schema = {
        "preset": ["lossless", "balanced", "maximum"],
        "maxSizeKb": "number?",
    }

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        preset = _parse_preset(options)
        max_bytes = _parse_max_bytes(options)
        strip_meta, img_q, max_dim = _PDF_PRESET_CONFIG[preset]

        best = _compress_pdf_pass(
            input_bytes,
            strip_metadata=strip_meta,
            image_quality=img_q,
            max_image_dim=max_dim,
        )

        if max_bytes is not None and len(best) > max_bytes:
            for pass_q, pass_dim in _MAX_SIZE_FALLBACK_PASSES:
                candidate = _compress_pdf_pass(
                    input_bytes,
                    strip_metadata=True,
                    image_quality=pass_q,
                    max_image_dim=pass_dim,
                )
                if len(candidate) < len(best):
                    best = candidate
                if len(best) <= max_bytes:
                    break

        # Never-grow guarantee
        if len(best) >= len(input_bytes):
            return input_bytes
        return best
