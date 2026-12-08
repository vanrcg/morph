from __future__ import annotations

import html
import io
from typing import Any

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from api.converters.base import BaseConverter, wrap_html_document


def _heading_level(para: Paragraph) -> int:
    name = (para.style.name if para.style else "") or ""
    if name == "Title":
        return 1
    if name.startswith("Heading "):
        try:
            return max(1, min(6, int(name.split()[-1])))
        except ValueError:
            return 2
    return 0


def _is_list_para(para: Paragraph) -> bool:
    ppr = para._p.find(qn("w:pPr"))
    if ppr is not None and ppr.find(qn("w:numPr")) is not None:
        return True
    name = (para.style.name if para.style else "") or ""
    return "List" in name


def _runs_to_markdown(para: Paragraph) -> str:
    parts: list[str] = []
    for run in para.runs:
        t = run.text
        if not t:
            continue
        if run.bold and run.italic:
            parts.append(f"***{t}***")
        elif run.bold:
            parts.append(f"**{t}**")
        elif run.italic:
            parts.append(f"*{t}*")
        else:
            parts.append(t)
    return "".join(parts).strip() or para.text.strip()


def _runs_to_html(para: Paragraph) -> str:
    parts: list[str] = []
    for run in para.runs:
        t = run.text
        if not t:
            continue
        frag = html.escape(t)
        if run.bold:
            frag = f"<strong>{frag}</strong>"
        if run.italic:
            frag = f"<em>{frag}</em>"
        if run.underline:
            frag = f"<u>{frag}</u>"
        parts.append(frag)
    return "".join(parts).strip() or html.escape(para.text.strip())


def _table_to_rows(table: Table) -> list[list[str]]:
    return [[cell.text.strip() for cell in row.cells] for row in table.rows]


class DocxExtractConverter(BaseConverter):
    id = "docx-extract"
    label = "DOCX to Text / Markdown / HTML"
    category = "document"
    source_exts = ("docx",)
    target_exts = ("txt", "md", "html")

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        doc = Document(io.BytesIO(input_bytes))

        if target_ext == "txt":
            lines: list[str] = []
            for child in doc.element.body:
                if child.tag == qn("w:p"):
                    para = Paragraph(child, doc)
                    text = para.text.strip()
                    if text:
                        prefix = "- " if _is_list_para(para) else ""
                        lines.append(f"{prefix}{text}")
                elif child.tag == qn("w:tbl"):
                    for row in _table_to_rows(Table(child, doc)):
                        lines.append("\t".join(row))
            return ("\n\n".join(lines) + "\n").encode("utf-8")

        if target_ext == "md":
            blocks: list[str] = []
            for child in doc.element.body:
                if child.tag == qn("w:p"):
                    para = Paragraph(child, doc)
                    content = _runs_to_markdown(para)
                    if not content:
                        continue
                    lvl = _heading_level(para)
                    if lvl:
                        blocks.append(f"{'#' * lvl} {content}")
                    elif _is_list_para(para):
                        blocks.append(f"- {content}")
                    else:
                        blocks.append(content)
                elif child.tag == qn("w:tbl"):
                    rows = _table_to_rows(Table(child, doc))
                    if not rows:
                        continue
                    headers = rows[0]
                    esc = lambda s: s.replace("|", "\\|").replace("\n", " ")  # noqa: E731
                    md_tbl = [
                        "| " + " | ".join(esc(c) for c in headers) + " |",
                        "| " + " | ".join("---" for _ in headers) + " |",
                    ]
                    for r in rows[1:]:
                        padded = r + [""] * (len(headers) - len(r))
                        md_tbl.append("| " + " | ".join(esc(c) for c in padded[: len(headers)]) + " |")
                    blocks.append("\n".join(md_tbl))
            return ("\n\n".join(blocks) + "\n").encode("utf-8")

        # target_ext == "html"
        html_blocks: list[str] = []
        in_list = False
        for child in doc.element.body:
            if child.tag == qn("w:p"):
                para = Paragraph(child, doc)
                content = _runs_to_html(para)
                if not content:
                    continue
                is_li = _is_list_para(para)
                if is_li and not in_list:
                    html_blocks.append("<ul>")
                    in_list = True
                elif not is_li and in_list:
                    html_blocks.append("</ul>")
                    in_list = False

                lvl = _heading_level(para)
                if lvl:
                    html_blocks.append(f"<h{lvl}>{content}</h{lvl}>")
                elif is_li:
                    html_blocks.append(f"<li>{content}</li>")
                else:
                    html_blocks.append(f"<p>{content}</p>")
            elif child.tag == qn("w:tbl"):
                if in_list:
                    html_blocks.append("</ul>")
                    in_list = False
                rows = _table_to_rows(Table(child, doc))
                if not rows:
                    continue
                head_html = "".join(f"<th>{html.escape(c)}</th>" for c in rows[0])
                body_html = "".join(
                    "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>"
                    for r in rows[1:]
                )
                html_blocks.append(
                    f"<table><thead><tr>{head_html}</tr></thead><tbody>{body_html}</tbody></table>"
                )
        if in_list:
            html_blocks.append("</ul>")
        return wrap_html_document("\n".join(html_blocks), title="DOCX Document")
