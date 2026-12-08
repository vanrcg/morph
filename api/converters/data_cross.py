from __future__ import annotations

import csv
import html
import io
import json
from typing import Any

from api.converters.base import BaseConverter, ConversionError, wrap_html_document


def _flatten_dict(obj: dict[str, Any], prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in obj.items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            if v:
                out.update(_flatten_dict(v, prefix=key))
            else:
                out[key] = ""
        elif isinstance(v, list):
            out[key] = json.dumps(v, ensure_ascii=False)
        elif v is None:
            out[key] = ""
        else:
            out[key] = str(v)
    return out


def _json_to_table(parsed: Any) -> tuple[list[str], list[list[str]]]:
    if isinstance(parsed, dict):
        items: list[Any] = [parsed]
    elif isinstance(parsed, list):
        if not parsed:
            raise ConversionError("INVALID_INPUT", "JSON array is empty.")
        items = parsed
    else:
        raise ConversionError(
            "INVALID_INPUT",
            "JSON must be an object or an array of objects/values to convert to tabular format.",
        )

    flat_rows: list[dict[str, str]] = []
    headers: list[str] = []
    seen: set[str] = set()

    for entry in items:
        if isinstance(entry, dict):
            row = _flatten_dict(entry)
        elif isinstance(entry, list):
            row = {f"col_{i + 1}": json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else ("" if v is None else str(v)) for i, v in enumerate(entry)}
        else:
            row = {"value": "" if entry is None else str(entry)}
        flat_rows.append(row)
        for col in row:
            if col not in seen:
                seen.add(col)
                headers.append(col)

    rows = [[r.get(h, "") for h in headers] for r in flat_rows]
    return headers, rows


def _csv_to_table(text: str) -> tuple[list[str], list[list[str]]]:
    raw_rows = list(csv.reader(io.StringIO(text)))
    if not raw_rows:
        raise ConversionError("INVALID_INPUT", "CSV file contains no rows.")
    max_cols = max(len(r) for r in raw_rows)
    padded = [r + [""] * (max_cols - len(r)) for r in raw_rows]
    return padded[0], padded[1:]


def _table_to_csv(headers: list[str], rows: list[list[str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def _table_to_markdown(headers: list[str], rows: list[list[str]]) -> bytes:
    def esc(cell: str) -> str:
        return cell.replace("|", "\\|").replace("\r\n", " ").replace("\n", " ")

    lines = [
        "| " + " | ".join(esc(h) for h in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(esc(c) for c in r) + " |")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _table_to_html(headers: list[str], rows: list[list[str]]) -> bytes:
    head_cells = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>"
        for r in rows
    )
    table_html = f"<table><thead><tr>{head_cells}</tr></thead><tbody>{body_rows}</tbody></table>"
    return wrap_html_document(table_html, title="Structured Data")


def _table_to_txt(headers: list[str], rows: list[list[str]]) -> bytes:
    all_rows = [headers, *rows]
    widths = [max(len(r[i]) for r in all_rows) for i in range(len(headers))]
    lines = [
        "  ".join(headers[i].ljust(widths[i]) for i in range(len(headers))).rstrip(),
        "  ".join("-" * max(1, widths[i]) for i in range(len(headers))).rstrip(),
    ]
    for r in rows:
        lines.append("  ".join(r[i].ljust(widths[i]) for i in range(len(headers))).rstrip())
    return ("\n".join(lines) + "\n").encode("utf-8")


class DataCrossConverter(BaseConverter):
    id = "data-cross"
    label = "Structured Data Cross-Converter"
    category = "data"
    source_exts = ("csv", "json")
    target_exts = ("csv", "json", "md", "html", "txt")

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        text = input_bytes.decode("utf-8-sig")

        if source_ext == "csv":
            headers, rows = _csv_to_table(text)
            if target_ext == "json":
                records = [
                    {headers[i]: row[i] for i in range(len(headers))}
                    for row in rows
                ]
                return (json.dumps(records, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            if target_ext == "md":
                return _table_to_markdown(headers, rows)
            if target_ext == "html":
                return _table_to_html(headers, rows)
            return _table_to_txt(headers, rows)

        # source_ext == "json"
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConversionError("INVALID_INPUT", f"Invalid JSON: {exc}") from exc

        if target_ext == "txt":
            return (json.dumps(parsed, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

        headers, rows = _json_to_table(parsed)
        if target_ext == "csv":
            return _table_to_csv(headers, rows)
        if target_ext == "md":
            return _table_to_markdown(headers, rows)
        return _table_to_html(headers, rows)
