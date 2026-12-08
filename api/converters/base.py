from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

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
