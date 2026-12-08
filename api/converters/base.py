from __future__ import annotations

from abc import ABC, abstractmethod
import html as _html
from pathlib import Path
from typing import Any

_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

MAX_FILE_SIZE_MB = 25
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
MAX_BATCH_FILES = 10

_TEXT_EXTS = frozenset({"md", "txt", "html", "csv", "json"})


class ConversionError(ValueError):
    """Structured error raised by converters and the registry."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def normalize_ext(ext: str) -> str:
    return ext.strip().lower().lstrip(".")


def register_dejavu_fonts(
    pdf: Any,
    families: tuple[str, ...] = ("sans", "serif", "mono"),
) -> bool:
    """Register requested DejaVu Unicode TTF families (sans, serif, mono)."""
    family_map: dict[str, list[tuple[str, str, Path]]] = {
        "sans": [
            ("dv-sans", "", _FONTS_DIR / "DejaVuSans.ttf"),
            ("dv-sans", "B", _FONTS_DIR / "DejaVuSans-Bold.ttf"),
            ("dv-sans", "I", _FONTS_DIR / "DejaVuSans-Oblique.ttf"),
            ("dv-sans", "BI", _FONTS_DIR / "DejaVuSans-BoldOblique.ttf"),
        ],
        "serif": [
            ("dv-serif", "", _FONTS_DIR / "DejaVuSerif.ttf"),
            ("dv-serif", "B", _FONTS_DIR / "DejaVuSerif-Bold.ttf"),
            ("dv-serif", "I", _FONTS_DIR / "DejaVuSerif-Italic.ttf"),
            ("dv-serif", "BI", _FONTS_DIR / "DejaVuSerif-BoldItalic.ttf"),
        ],
        "mono": [
            ("dv-mono", "", _FONTS_DIR / "DejaVuSansMono.ttf"),
            ("dv-mono", "B", _FONTS_DIR / "DejaVuSansMono-Bold.ttf"),
            ("dv-mono", "I", _FONTS_DIR / "DejaVuSansMono.ttf"),
            ("dv-mono", "BI", _FONTS_DIR / "DejaVuSansMono-Bold.ttf"),
        ],
    }
    to_load = [entry for fam in families for entry in family_map.get(fam, ())]
    if not to_load or not all(path.is_file() for _, _, path in to_load):
        return False
    for family, style, path in to_load:
        pdf.add_font(family, style, str(path))
    return True


def wrap_html_document(body_html: str, title: str = "mOrph Document") -> bytes:
    """Wrap an HTML body fragment in a clean, standalone HTML5 document."""
    safe_title = _html.escape(title)
    doc = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"  <title>{safe_title}</title>\n"
        "  <style>\n"
        "    :root { color-scheme: light dark; }\n"
        "    body { font-family: system-ui, -apple-system, sans-serif; line-height: 1.6; max-width: 780px; margin: 2.5rem auto; padding: 0 1.25rem; color: #1c1917; background: #fafaf9; }\n"
        "    @media (prefers-color-scheme: dark) { body { color: #fafaf9; background: #0c0a09; } table, th, td { border-color: #262320; } th { background: #1a1816; } code, pre { background: #1a1816; } }\n"
        "    h1, h2, h3 { line-height: 1.25; font-weight: 500; }\n"
        "    table { border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: 0.92rem; }\n"
        "    th, td { border: 1px solid #d6d3d1; padding: 0.45rem 0.65rem; text-align: left; vertical-align: top; }\n"
        "    th { background: #f5f5f4; font-weight: 600; }\n"
        "    pre { overflow-x: auto; padding: 0.85rem 1rem; background: #f5f5f4; border-radius: 4px; }\n"
        "    code { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.9em; }\n"
        "    hr { border: 0; border-top: 1px solid #d6d3d1; margin: 1.75rem 0; }\n"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        f"{body_html}\n"
        "</body>\n"
        "</html>\n"
    )
    return doc.encode("utf-8")


def safe_latin1(text: str) -> str:
    """Normalize text for built-in fpdf2 core fonts without raising encoding errors."""
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "--",
        "\u2026": "...",
        "\u00a0": " ",
        "\u2022": "*",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def validate_magic_bytes(data: bytes, ext: str) -> None:
    """Verify file signature matches the declared extension."""
    if not data:
        raise ConversionError("INVALID_INPUT", "Input file is empty.")

    ext = normalize_ext(ext)
    if ext == "png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ConversionError("INVALID_INPUT", "Invalid PNG signature.")
    elif ext in ("jpg", "jpeg"):
        if not data.startswith(b"\xff\xd8\xff"):
            raise ConversionError("INVALID_INPUT", "Invalid JPEG signature.")
    elif ext == "webp":
        if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            raise ConversionError("INVALID_INPUT", "Invalid WEBP signature.")
    elif ext == "gif":
        if not (data.startswith(b"GIF87a") or data.startswith(b"GIF89a")):
            raise ConversionError("INVALID_INPUT", "Invalid GIF signature.")
    elif ext == "docx":
        if not data.startswith(b"PK\x03\x04"):
            raise ConversionError("INVALID_INPUT", "Invalid DOCX (ZIP) signature.")
    elif ext == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ConversionError("INVALID_INPUT", "Invalid PDF signature.")
    elif ext in _TEXT_EXTS:
        if b"\x00" in data:
            raise ConversionError("INVALID_INPUT", f"Binary data rejected for .{ext}.")
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ConversionError(
                "INVALID_INPUT", f"File is not valid UTF-8 text for .{ext}."
            ) from exc


class BaseConverter(ABC):
    id: str
    label: str
    category: str
    source_exts: tuple[str, ...]
    target_exts: tuple[str, ...]
    max_size_mb: int = MAX_FILE_SIZE_MB
    allow_same_ext: bool = False
    options_schema: dict[str, Any] = {}

    def validate_input(self, data: bytes, source_ext: str) -> None:
        max_bytes = self.max_size_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise ConversionError(
                "FILE_TOO_LARGE",
                f"File exceeds {self.max_size_mb} MB limit.",
            )
        validate_magic_bytes(data, source_ext)

    @abstractmethod
    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        raise NotImplementedError
