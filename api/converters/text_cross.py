from __future__ import annotations

import html
import io
import re
from html.parser import HTMLParser
from typing import Any

import markdown
from docx import Document
from docx.shared import Inches

from api.converters.base import BaseConverter, wrap_html_document


class _HtmlToTextParser(HTMLParser):
    _SKIP_TAGS = frozenset({"script", "style", "head", "title"})
    _BLOCK_TAGS = frozenset(
        {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "pre", "blockquote"}
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if t == "li":
            self._parts.append("\n- ")
        elif t == "br":
            self._parts.append("\n")
        elif t in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if t in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self._parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self._parts)
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()]
        collapsed = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
        return collapsed.strip() + "\n"


class _HtmlToMarkdownParser(HTMLParser):
    _SKIP_TAGS = frozenset({"script", "style", "head", "title"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []
        self._link_href: str | None = None
        self._link_buf: list[str] | None = None

    def _emit(self, text: str) -> None:
        if self._link_buf is not None:
            self._link_buf.append(text)
        else:
            self._parts.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        attr_map = dict(attrs)
        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._emit(f"\n\n{'#' * int(t[1])} ")
        elif t == "p":
            self._emit("\n\n")
        elif t == "br":
            self._emit("  \n")
        elif t == "hr":
            self._emit("\n\n---\n\n")
        elif t in ("strong", "b"):
            self._emit("**")
        elif t in ("em", "i"):
            self._emit("*")
        elif t == "code":
            self._emit("`")
        elif t == "pre":
            self._emit("\n\n```\n")
        elif t == "li":
            self._emit("\n- ")
        elif t == "blockquote":
            self._emit("\n> ")
        elif t == "a":
            self._link_href = attr_map.get("href")
            self._link_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if t in ("h1", "h2", "h3", "h4", "h5", "h6", "p"):
            self._emit("\n\n")
        elif t in ("strong", "b"):
            self._emit("**")
        elif t in ("em", "i"):
            self._emit("*")
        elif t == "code":
            self._emit("`")
        elif t == "pre":
            self._emit("\n```\n\n")
        elif t == "a" and self._link_buf is not None:
            label = "".join(self._link_buf).strip()
            href = self._link_href
            self._link_buf = None
            self._link_href = None
            if href:
                self._parts.append(f"[{label or href}]({href})")
            else:
                self._parts.append(label)

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self._emit(data)

    def get_markdown(self) -> str:
        raw = "".join(self._parts)
        cleaned = re.sub(r"\n{3,}", "\n\n", raw).strip()
        return cleaned + "\n"


class _HtmlToDocxParser(HTMLParser):
    _SKIP_TAGS = frozenset({"script", "style", "head", "title"})

    def __init__(self, doc: Document) -> None:
        super().__init__(convert_charrefs=True)
        self._doc = doc
        self._skip_depth = 0
        self._bold = False
        self._italic = False
        self._underline = False
        self._code = False
        self._in_pre = False
        self._in_blockquote = False
        self._list_stack: list[str] = []
        self._para: Any = None
        # Table accumulation state
        self._in_table = False
        self._table_rows: list[list[tuple[str, bool]]] = []
        self._cur_row: list[tuple[str, bool]] = []
        self._cur_cell_buf: list[str] | None = None
        self._cur_cell_header = False

    def _ensure_para(self, style: str | None = None) -> Any:
        if self._para is None:
            self._para = self._doc.add_paragraph(style=style) if style else self._doc.add_paragraph()
            if self._in_blockquote:
                self._para.paragraph_format.left_indent = Inches(0.4)
        return self._para

    def _flush_table(self) -> None:
        if not self._table_rows:
            return
        col_count = max(len(r) for r in self._table_rows)
        if col_count == 0:
            self._table_rows.clear()
            return
        tbl = self._doc.add_table(rows=len(self._table_rows), cols=col_count)
        for r_idx, row_cells in enumerate(self._table_rows):
            for c_idx, (text, is_header) in enumerate(row_cells):
                cell = tbl.cell(r_idx, c_idx)
                p = cell.paragraphs[0]
                run = p.add_run(text.strip())
                if is_header:
                    run.bold = True
        self._table_rows.clear()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if t == "table":
            self._para = None
            self._in_table = True
            self._table_rows = []
            return
        if self._in_table:
            if t == "tr":
                self._cur_row = []
            elif t in ("th", "td"):
                self._cur_cell_buf = []
                self._cur_cell_header = t == "th"
            return

        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = min(int(t[1]), 6)
            self._para = self._doc.add_heading("", level=level)
        elif t == "p":
            self._para = self._doc.add_paragraph()
            if self._in_blockquote:
                self._para.paragraph_format.left_indent = Inches(0.4)
        elif t == "ul":
            self._list_stack.append("ul")
        elif t == "ol":
            self._list_stack.append("ol")
        elif t == "li":
            style = "List Number" if (self._list_stack and self._list_stack[-1] == "ol") else "List Bullet"
            self._para = self._doc.add_paragraph(style=style)
        elif t == "blockquote":
            self._in_blockquote = True
            self._para = None
        elif t == "pre":
            self._in_pre = True
            self._para = self._doc.add_paragraph()
            self._para.paragraph_format.left_indent = Inches(0.25)
        elif t == "code":
            self._code = True
        elif t == "br":
            p = self._ensure_para()
            p.add_run().add_break()
        elif t in ("strong", "b"):
            self._bold = True
        elif t in ("em", "i"):
            self._italic = True
        elif t == "u":
            self._underline = True

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if t == "table":
            self._flush_table()
            self._in_table = False
            return
        if self._in_table:
            if t in ("th", "td") and self._cur_cell_buf is not None:
                self._cur_row.append(("".join(self._cur_cell_buf), self._cur_cell_header))
                self._cur_cell_buf = None
            elif t == "tr" and self._cur_row:
                self._table_rows.append(self._cur_row)
                self._cur_row = []
            return

        if t in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "li"):
            self._para = None
        elif t in ("ul", "ol") and self._list_stack:
            self._list_stack.pop()
        elif t == "blockquote":
            self._in_blockquote = False
            self._para = None
        elif t == "pre":
            self._in_pre = False
            self._para = None
        elif t == "code":
            self._code = False
        elif t in ("strong", "b"):
            self._bold = False
        elif t in ("em", "i"):
            self._italic = False
        elif t == "u":
            self._underline = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth or not data:
            return
        if self._in_table:
            if self._cur_cell_buf is not None:
                self._cur_cell_buf.append(data)
            return
        if not data.strip() and self._para is None:
            return
        p = self._ensure_para()
        run = p.add_run(data)
        if self._bold:
            run.bold = True
        if self._italic or self._in_blockquote:
            run.italic = True
        if self._underline:
            run.underline = True
        if self._code or self._in_pre:
            run.font.name = "Courier New"


def _html_to_docx(html_text: str) -> bytes:
    doc = Document()
    parser = _HtmlToDocxParser(doc)
    parser.feed(html_text)
    parser.close()
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _txt_to_html_fragment(text: str) -> str:
    blocks = [b.strip() for b in re.split(r"\r?\n\s*\r?\n", text.strip()) if b.strip()]
    if not blocks:
        return "<p></p>"
    return "\n".join(
        "<p>" + html.escape(b).replace("\r\n", "<br>").replace("\n", "<br>") + "</p>"
        for b in blocks
    )


def _txt_to_docx(text: str) -> bytes:
    doc = Document()
    blocks = re.split(r"\r?\n\s*\r?\n", text.strip()) if text.strip() else [""]
    for block in blocks:
        doc.add_paragraph(block.strip())
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


class TextCrossConverter(BaseConverter):
    id = "text-cross"
    label = "Text & Markup Cross-Converter"
    category = "document"
    source_exts = ("md", "txt", "html")
    target_exts = ("md", "txt", "html", "docx")

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        text = input_bytes.decode("utf-8-sig")

        if source_ext == "md":
            html_body = markdown.markdown(text, extensions=["tables", "fenced_code"])
            if target_ext == "html":
                return wrap_html_document(html_body, title="Markdown Document")
            if target_ext == "txt":
                parser = _HtmlToTextParser()
                parser.feed(html_body)
                return parser.get_text().encode("utf-8")
            return _html_to_docx(html_body)

        if source_ext == "html":
            if target_ext == "txt":
                parser = _HtmlToTextParser()
                parser.feed(text)
                return parser.get_text().encode("utf-8")
            if target_ext == "md":
                md_parser = _HtmlToMarkdownParser()
                md_parser.feed(text)
                return md_parser.get_markdown().encode("utf-8")
            return _html_to_docx(text)

        # source_ext == "txt"
        if target_ext == "html":
            return wrap_html_document(_txt_to_html_fragment(text), title="Text Document")
        if target_ext == "md":
            return (text.rstrip() + "\n").encode("utf-8")
        return _txt_to_docx(text)
