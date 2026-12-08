from __future__ import annotations

import importlib
import inspect
import io
import os
import pkgutil
import zipfile
from typing import Any

import api.converters as converters_pkg
from api.converters.base import (
    MAX_BATCH_FILES,
    MAX_FILE_SIZE_MB,
    BaseConverter,
    ConversionError,
    normalize_ext,
)

_SKIP_MODULES = frozenset({"base", "registry"})


class ConverterRegistry:
    """Auto-discovers BaseConverter subclasses in api/converters/*.py."""

    def __init__(self) -> None:
        self._pairs: dict[tuple[str, str], BaseConverter] = {}
        self._converters: list[BaseConverter] = []
        self._discover()

    def _discover(self) -> None:
        for mod_info in pkgutil.iter_modules(converters_pkg.__path__):
            if mod_info.name in _SKIP_MODULES or mod_info.name.startswith("_"):
                continue
            module = importlib.import_module(f"api.converters.{mod_info.name}")
            for _, obj in inspect.getmembers(module, inspect.isclass):
                if (
                    issubclass(obj, BaseConverter)
                    and obj is not BaseConverter
                    and obj.__module__ == module.__name__
                ):
                    self.register(obj())

    def register(self, converter: BaseConverter) -> None:
        self._converters.append(converter)
        for src in converter.source_exts:
            src_n = normalize_ext(src)
            for tgt in converter.target_exts:
                tgt_n = normalize_ext(tgt)
                if src_n == tgt_n and not converter.allow_same_ext:
                    continue
                self._pairs[(src_n, tgt_n)] = converter

    def get(self, source_ext: str, target_ext: str) -> BaseConverter:
        src = normalize_ext(source_ext)
        tgt = normalize_ext(target_ext)
        converter = self._pairs.get((src, tgt))
        if converter is None:
            raise ConversionError(
                "UNSUPPORTED_PAIR",
                f"Conversion '.{src}' -> '.{tgt}' is not supported.",
            )
        return converter

    def convert_one(
        self,
        data: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        src = normalize_ext(source_ext)
        tgt = normalize_ext(target_ext)
        converter = self.get(src, tgt)
        converter.validate_input(data, src)
        try:
            return converter.convert(data, src, tgt, options=options)
        except ConversionError:
            raise
        except Exception as exc:
            raise ConversionError(
                "CONVERSION_FAILED",
                f"Failed to convert '.{src}' to '.{tgt}': {exc}",
            ) from exc

    def convert_batch_zip(
        self,
        items: list[tuple[str, bytes]],
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        if not items:
            raise ConversionError("INVALID_INPUT", "Batch must contain at least 1 file.")
        if len(items) > MAX_BATCH_FILES:
            raise ConversionError(
                "INVALID_INPUT",
                f"Batch exceeds maximum of {MAX_BATCH_FILES} files.",
            )

        tgt = normalize_ext(target_ext)
        buf = io.BytesIO()
        seen_names: dict[str, int] = {}

        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for filename, data in items:
                stem, ext = os.path.splitext(os.path.basename(filename))
                if not ext:
                    raise ConversionError(
                        "INVALID_INPUT", f"File '{filename}' has no extension."
                    )
                converted = self.convert_one(data, ext, tgt, options=options)
                out_name = f"{stem}.{tgt}"
                count = seen_names.get(out_name, 0)
                seen_names[out_name] = count + 1
                if count > 0:
                    out_name = f"{stem}_{count}.{tgt}"
                zf.writestr(out_name, converted)

        return buf.getvalue()

    def describe_formats(self) -> dict[str, Any]:
        sources: dict[str, list[str]] = {}
        for src, tgt in sorted(self._pairs.keys()):
            sources.setdefault(src, []).append(tgt)

        return {
            "limits": {
                "maxFileSizeMb": MAX_FILE_SIZE_MB,
                "maxBatchFiles": MAX_BATCH_FILES,
            },
            "sources": sources,
            "converters": [
                {
                    "id": c.id,
                    "label": c.label,
                    "category": c.category,
                    "sourceExts": list(c.source_exts),
                    "targetExts": list(c.target_exts),
                    "maxSizeMb": c.max_size_mb,
                    "optionsSchema": c.options_schema,
                }
                for c in sorted(self._converters, key=lambda x: x.id)
            ],
        }


registry = ConverterRegistry()
