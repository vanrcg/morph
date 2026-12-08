from __future__ import annotations

import io
from typing import Any

from PIL import Image, ImageOps

from api.converters.base import BaseConverter

_PIL_FORMAT = {
    "png": "PNG",
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "webp": "WEBP",
    "gif": "GIF",
}

_PRESET_QUALITY = {
    "lossless": {"JPEG": 95, "WEBP": 100},
    "balanced": {"JPEG": 82, "WEBP": 80},
    "maximum": {"JPEG": 62, "WEBP": 60},
}

_SCALE_STEPS = (0.85, 0.70, 0.55, 0.40, 0.30)


def _parse_preset(options: dict[str, Any] | None) -> str:
    raw = str((options or {}).get("preset", "balanced")).strip().lower()
    return raw if raw in ("lossless", "balanced", "maximum") else "balanced"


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


def _prepare_for_format(img: Image.Image, pil_fmt: str) -> Image.Image:
    if pil_fmt == "JPEG":
        if img.mode in ("RGBA", "LA", "P"):
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            return bg
        if img.mode != "RGB":
            return img.convert("RGB")
        return img
    if pil_fmt == "GIF" and img.mode not in ("P", "L"):
        return img.convert("RGBA")
    return img


def _encode_image(
    img: Image.Image,
    pil_fmt: str,
    *,
    preset: str,
    quality_override: int | None = None,
    exif: bytes | None = None,
    icc_profile: bytes | None = None,
    quantize_colors: int | None = None,
) -> bytes:
    buf = io.BytesIO()
    out_img = _prepare_for_format(img, pil_fmt)
    save_kwargs: dict[str, Any] = {}

    if pil_fmt == "JPEG":
        q = quality_override if quality_override is not None else _PRESET_QUALITY[preset]["JPEG"]
        save_kwargs["quality"] = max(15, min(98, int(q)))
        save_kwargs["optimize"] = True
        save_kwargs["progressive"] = preset != "lossless"
        if preset == "lossless":
            if exif:
                save_kwargs["exif"] = exif
            if icc_profile:
                save_kwargs["icc_profile"] = icc_profile
    elif pil_fmt == "WEBP":
        q = quality_override if quality_override is not None else _PRESET_QUALITY[preset]["WEBP"]
        save_kwargs["lossless"] = preset == "lossless" and quality_override is None
        save_kwargs["quality"] = max(15, min(100, int(q)))
        save_kwargs["method"] = 6
        if preset == "lossless":
            if exif:
                save_kwargs["exif"] = exif
            if icc_profile:
                save_kwargs["icc_profile"] = icc_profile
    elif pil_fmt == "PNG":
        colors = quantize_colors
        if colors is None and preset == "maximum":
            colors = 256
        if colors is not None:
            if out_img.mode in ("RGBA", "LA"):
                out_img = out_img.convert("RGBA").quantize(
                    colors=colors,
                    method=Image.Quantize.FASTOCTREE,
                    dither=Image.Dither.FLOYDSTEINBERG,
                )
            else:
                out_img = out_img.convert("RGB").quantize(
                    colors=colors,
                    method=Image.Quantize.MEDIANCUT,
                    dither=Image.Dither.FLOYDSTEINBERG,
                )
        save_kwargs["optimize"] = True
        save_kwargs["compress_level"] = 9
        if preset == "lossless" and icc_profile:
            save_kwargs["icc_profile"] = icc_profile
    elif pil_fmt == "GIF":
        if getattr(img, "is_animated", False) and getattr(img, "n_frames", 1) > 1:
            frames: list[Image.Image] = []
            durations: list[int] = []
            colors = quantize_colors or (128 if preset == "maximum" else 256)
            for idx in range(img.n_frames):
                img.seek(idx)
                frame = img.convert("RGBA").quantize(
                    colors=colors,
                    method=Image.Quantize.FASTOCTREE,
                )
                frames.append(frame)
                durations.append(int(img.info.get("duration", 100)))
            frames[0].save(
                buf,
                format="GIF",
                save_all=True,
                append_images=frames[1:],
                duration=durations,
                loop=int(img.info.get("loop", 0)),
                optimize=True,
            )
            return buf.getvalue()
        colors = quantize_colors or (128 if preset == "maximum" else 256)
        out_img = out_img.convert("RGBA").quantize(
            colors=colors,
            method=Image.Quantize.FASTOCTREE,
        )
        save_kwargs["optimize"] = True

    out_img.save(buf, format=pil_fmt, **save_kwargs)
    return buf.getvalue()


def _fit_max_bytes(
    base_img: Image.Image,
    pil_fmt: str,
    initial_bytes: bytes,
    max_bytes: int,
    *,
    preset: str,
) -> bytes:
    best = initial_bytes
    if len(best) <= max_bytes:
        return best

    # Binary search quality for lossy formats first
    if pil_fmt in ("JPEG", "WEBP"):
        lo, hi = 20, _PRESET_QUALITY[preset][pil_fmt]
        for _ in range(6):
            if lo > hi:
                break
            mid = (lo + hi) // 2
            candidate = _encode_image(base_img, pil_fmt, preset="maximum", quality_override=mid)
            if len(candidate) <= max_bytes:
                best = candidate
                lo = mid + 1
            else:
                if len(candidate) < len(best):
                    best = candidate
                hi = mid - 1
        if len(best) <= max_bytes:
            return best
    elif pil_fmt == "PNG":
        for colors in (256, 128, 64):
            candidate = _encode_image(
                base_img, pil_fmt, preset="maximum", quantize_colors=colors
            )
            if len(candidate) < len(best):
                best = candidate
            if len(best) <= max_bytes:
                return best

    # Step down dimensions if quality/palette alone wasn't enough
    w, h = base_img.size
    for scale in _SCALE_STEPS:
        nw = max(16, int(w * scale))
        nh = max(16, int(h * scale))
        resized = base_img.resize((nw, nh), Image.Resampling.LANCZOS)
        q_override = 55 if pil_fmt in ("JPEG", "WEBP") else None
        q_colors = 128 if pil_fmt in ("PNG", "GIF") else None
        candidate = _encode_image(
            resized,
            pil_fmt,
            preset="maximum",
            quality_override=q_override,
            quantize_colors=q_colors,
        )
        if len(candidate) < len(best):
            best = candidate
        if len(best) <= max_bytes:
            return best

    return best


class ImageConvertConverter(BaseConverter):
    id = "image-convert"
    label = "Image Converter & Optimizer"
    category = "image"
    source_exts = ("png", "jpg", "jpeg", "webp", "gif")
    target_exts = ("png", "jpg", "webp", "gif")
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
        pil_fmt = _PIL_FORMAT[target_ext]
        preset = _parse_preset(options)
        max_bytes = _parse_max_bytes(options)
        explicit_quality = (options or {}).get("quality")
        quality_override = int(explicit_quality) if explicit_quality is not None else None

        with Image.open(io.BytesIO(input_bytes)) as raw_img:
            exif = raw_img.info.get("exif")
            icc_profile = raw_img.info.get("icc_profile")
            is_animated_gif = (
                pil_fmt == "GIF"
                and getattr(raw_img, "is_animated", False)
                and getattr(raw_img, "n_frames", 1) > 1
            )

            if is_animated_gif:
                work_img = raw_img
            elif preset != "lossless":
                # Apply EXIF orientation before stripping metadata
                work_img = ImageOps.exif_transpose(raw_img)
            else:
                work_img = raw_img

            out = _encode_image(
                work_img,
                pil_fmt,
                preset=preset,
                quality_override=quality_override,
                exif=exif if preset == "lossless" else None,
                icc_profile=icc_profile if preset == "lossless" else None,
            )

            if max_bytes is not None and len(out) > max_bytes and not is_animated_gif:
                out = _fit_max_bytes(work_img, pil_fmt, out, max_bytes, preset=preset)

        same_format = (source_ext == target_ext) or (
            source_ext in ("jpg", "jpeg") and target_ext in ("jpg", "jpeg")
        )
        if same_format and max_bytes is None and len(out) >= len(input_bytes):
            return input_bytes
        return out
