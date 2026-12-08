from __future__ import annotations

import html
import io
import re
from dataclasses import dataclass
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from fpdf import FPDF
from fpdf.enums import Align, TableBordersLayout
from fpdf.fonts import FontFace
from PIL import Image

from api.converters.base import BaseConverter, register_dejavu_fonts, safe_latin1

_EMU_PER_MM = 36000.0
_TWIPS_PER_MM = 56.6929133858
_PT_TO_MM = 0.3527777778

_SERIF_HINTS = (
    "times",
    "georgia",
    "garamond",
    "cambria",
    "palatino",
    "book antiqua",
    "baskerville",
    "serif",
)
_MONO_HINTS = (
    "courier",
    "consolas",
    "menlo",
    "monaco",
    "fira code",
    "jetbrains",
    "lucida console",
    "mono",
)

_HEADING_FALLBACK_PT: dict[str, float] = {
    "Title": 22.0,
    "Subtitle": 14.0,
    "Heading 1": 18.0,
    "Heading 2": 15.0,
    "Heading 3": 13.0,
    "Heading 4": 12.0,
    "Heading 5": 11.0,
    "Heading 6": 10.5,
}

_BULLET_GLYPHS = ("•", "◦", "▪")

_HIGHLIGHT_TEXT_FALLBACK: dict[str, str] = {
    "yellow": "#854d0e",
    "green": "#166534",
    "cyan": "#155e75",
    "magenta": "#86198f",
    "blue": "#1e40af",
    "red": "#991b1b",
    "darkYellow": "#713f12",
}

_ALIGN_HTML = {
    WD_ALIGN_PARAGRAPH.LEFT: "left",
    WD_ALIGN_PARAGRAPH.CENTER: "center",
    WD_ALIGN_PARAGRAPH.RIGHT: "right",
    WD_ALIGN_PARAGRAPH.JUSTIFY: "justify",
}

_ALIGN_CELL = {
    WD_ALIGN_PARAGRAPH.LEFT: Align.L,
    WD_ALIGN_PARAGRAPH.CENTER: Align.C,
    WD_ALIGN_PARAGRAPH.RIGHT: Align.R,
    WD_ALIGN_PARAGRAPH.JUSTIFY: Align.J,
}


@dataclass
class _RunStyle:
    family: str = "dv-sans"
    size_pt: float = 11.0
    bold: bool = False
    italic: bool = False
    underline: bool = False
    strike: bool = False
    caps: bool = False
    color_hex: str | None = None
    superscript: bool = False
    subscript: bool = False


@dataclass
class _SectionSetup:
    width_mm: float = 210.0
    height_mm: float = 297.0
    margin_top: float = 25.4
    margin_right: float = 25.4
    margin_bottom: float = 25.4
    margin_left: float = 25.4
    header_text: str = ""
    header_align: str = "L"
    footer_text: str = ""
    footer_align: str = "L"
    different_first_page: bool = False
    first_header_text: str = ""
    first_header_align: str = "L"
    first_footer_text: str = ""
    first_footer_align: str = "L"


def _map_font_family(font_name: str | None, unicode_enabled: bool) -> str:
    lower = (font_name or "").strip().lower()
    if any(hint in lower for hint in _MONO_HINTS):
        return "dv-mono" if unicode_enabled else "Courier"
    if any(hint in lower for hint in _SERIF_HINTS):
        return "dv-serif" if unicode_enabled else "Times"
    return "dv-sans" if unicode_enabled else "Helvetica"


def _hex_to_rgb(hex_color: str | None) -> tuple[int, int, int] | None:
    if not hex_color:
        return None
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6 or cleaned.lower() == "auto":
        return None
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return None


def _to_roman(n: int) -> str:
    vals = [
        (1000, "m"),
        (900, "cm"),
        (500, "d"),
        (400, "cd"),
        (100, "c"),
        (90, "xc"),
        (50, "l"),
        (40, "xl"),
        (10, "x"),
        (9, "ix"),
        (5, "v"),
        (4, "iv"),
        (1, "i"),
    ]
    out: list[str] = []
    rem = max(1, n)
    for v, sym in vals:
        while rem >= v:
            out.append(sym)
            rem -= v
    return "".join(out)


def _to_alpha(n: int) -> str:
    rem = max(1, n)
    chars: list[str] = []
    while rem > 0:
        rem, mod = divmod(rem - 1, 26)
        chars.append(chr(ord("a") + mod))
    return "".join(reversed(chars))


class _NumberingResolver:
    """Resolve DOCX w:numPr (numId, ilvl) into bullet or numbered list prefixes."""

    def __init__(self, doc: Document) -> None:
        self._num_to_abs: dict[str, str] = {}
        self._abs_levels: dict[tuple[str, int], tuple[str, str]] = {}
        self._counters: dict[tuple[str, int], int] = {}

        try:
            numbering_part = doc.part.numbering_part
        except Exception:
            numbering_part = None

        if numbering_part is None:
            return

        root = numbering_part.element
        for num in root.findall(qn("w:num")):
            num_id = num.get(qn("w:numId"))
            abs_el = num.find(qn("w:abstractNumId"))
            if num_id and abs_el is not None:
                abs_id = abs_el.get(qn("w:val"))
                if abs_id:
                    self._num_to_abs[num_id] = abs_id

        for abs_num in root.findall(qn("w:abstractNum")):
            abs_id = abs_num.get(qn("w:abstractNumId"))
            if not abs_id:
                continue
            for lvl in abs_num.findall(qn("w:lvl")):
                ilvl_str = lvl.get(qn("w:ilvl"))
                if ilvl_str is None:
                    continue
                try:
                    ilvl = int(ilvl_str)
                except ValueError:
                    continue
                fmt_el = lvl.find(qn("w:numFmt"))
                txt_el = lvl.find(qn("w:lvlText"))
                num_fmt = fmt_el.get(qn("w:val")) if fmt_el is not None else "bullet"
                lvl_txt = txt_el.get(qn("w:val")) if txt_el is not None else "•"
                self._abs_levels[(abs_id, ilvl)] = (num_fmt or "bullet", lvl_txt or "•")

    def prefix_for(self, para: Paragraph, unicode_enabled: bool) -> tuple[str, int] | None:
        ppr = para._p.find(qn("w:pPr"))
        num_pr = ppr.find(qn("w:numPr")) if ppr is not None else None
        style_name = (para.style.name if para.style else "") or ""

        if num_pr is None:
            if "List Bullet" in style_name:
                bullet = "•" if unicode_enabled else "-"
                return f"{bullet} ", 0
            if "List Number" in style_name:
                key = ("__style_list_number__", 0)
                self._counters[key] = self._counters.get(key, 0) + 1
                return f"{self._counters[key]}. ", 0
            return None

        ilvl_el = num_pr.find(qn("w:ilvl"))
        num_id_el = num_pr.find(qn("w:numId"))
        num_id = num_id_el.get(qn("w:val")) if num_id_el is not None else None
        if not num_id or num_id == "0":
            return None

        try:
            ilvl = int(ilvl_el.get(qn("w:val"))) if ilvl_el is not None else 0
        except (TypeError, ValueError):
            ilvl = 0
        ilvl = max(0, min(ilvl, 8))

        abs_id = self._num_to_abs.get(num_id)
        num_fmt, _lvl_txt = self._abs_levels.get((abs_id or "", ilvl), ("bullet", "•"))

        if num_fmt == "bullet":
            glyph = _BULLET_GLYPHS[ilvl % len(_BULLET_GLYPHS)] if unicode_enabled else "-"
            return f"{glyph} ", ilvl

        for k in list(self._counters.keys()):
            if k[0] == num_id and k[1] > ilvl:
                del self._counters[k]

        key = (num_id, ilvl)
        count = self._counters.get(key, 0) + 1
        self._counters[key] = count

        if num_fmt == "lowerLetter":
            label = _to_alpha(count)
        elif num_fmt == "upperLetter":
            label = _to_alpha(count).upper()
        elif num_fmt == "lowerRoman":
            label = _to_roman(count)
        elif num_fmt == "upperRoman":
            label = _to_roman(count).upper()
        else:
            label = str(count)
        return f"{label}. ", ilvl


class _DocxPDF(FPDF):
    def __init__(self, setup: _SectionSetup) -> None:
        super().__init__(unit="mm", format=(setup.width_mm, setup.height_mm))
        self.setup = setup
        self.unicode_enabled = register_dejavu_fonts(self)
        self.alias_nb_pages()
        self.apply_section_margins(setup)

    def apply_section_margins(self, setup: _SectionSetup) -> None:
        self.setup = setup
        self.set_margins(setup.margin_left, setup.margin_top, setup.margin_right)
        self.set_auto_page_break(auto=True, margin=setup.margin_bottom)

    def clean_text(self, text: str) -> str:
        return text if self.unicode_enabled else safe_latin1(text)

    def _resolve_dynamic_fields(self, text: str) -> str:
        return text.replace("{{PAGE}}", str(self.page_no())).replace("{{NUMPAGES}}", "{nb}")

    def header(self) -> None:
        if self.setup.different_first_page and self.page_no() == 1:
            raw_text, align = self.setup.first_header_text, self.setup.first_header_align
        else:
            raw_text, align = self.setup.header_text, self.setup.header_align
        if not raw_text:
            return
        saved_x, saved_y = self.get_x(), self.get_y()
        y_pos = max(4.0, self.setup.margin_top - 10.0)
        self.set_y(y_pos)
        family = "dv-sans" if self.unicode_enabled else "Helvetica"
        self.set_font(family, "", 8.5)
        self.set_text_color(110, 110, 110)
        self.cell(
            0,
            5,
            self.clean_text(self._resolve_dynamic_fields(raw_text)),
            align=align,
        )
        self.set_text_color(0, 0, 0)
        self.set_xy(saved_x, max(saved_y, self.setup.margin_top))

    def footer(self) -> None:
        if self.setup.different_first_page and self.page_no() == 1:
            raw_text, align = self.setup.first_footer_text, self.setup.first_footer_align
        else:
            raw_text, align = self.setup.footer_text, self.setup.footer_align
        if not raw_text:
            return
        self.set_y(-max(10.0, self.setup.margin_bottom * 0.6))
        family = "dv-sans" if self.unicode_enabled else "Helvetica"
        self.set_font(family, "", 8.5)
        self.set_text_color(110, 110, 110)
        self.cell(
            0,
            5,
            self.clean_text(self._resolve_dynamic_fields(raw_text)),
            align=align,
        )
        self.set_text_color(0, 0, 0)


def _extract_para_text_with_fields(para: Paragraph) -> str:
    """Extract paragraph text replacing Word PAGE / NUMPAGES fields with tokens."""
    parts: list[str] = []
    in_field_instr = False
    field_instr_buf: list[str] = []
    skip_field_result = False

    for child in para._p:
        tag = child.tag
        if tag == qn("w:fldSimple"):
            instr = (child.get(qn("w:instr")) or "").upper()
            if "NUMPAGES" in instr:
                parts.append("{{NUMPAGES}}")
            elif "PAGE" in instr:
                parts.append("{{PAGE}}")
            else:
                parts.append("".join(t.text or "" for t in child.findall(f".//{qn('w:t')}")))
        elif tag == qn("w:r"):
            for sub in child:
                stag = sub.tag
                if stag == qn("w:fldChar"):
                    ftype = sub.get(qn("w:fldCharType"))
                    if ftype == "begin":
                        in_field_instr = True
                        field_instr_buf.clear()
                        skip_field_result = False
                    elif ftype == "separate":
                        in_field_instr = False
                        instr = "".join(field_instr_buf).upper()
                        if "NUMPAGES" in instr:
                            parts.append("{{NUMPAGES}}")
                            skip_field_result = True
                        elif "PAGE" in instr:
                            parts.append("{{PAGE}}")
                            skip_field_result = True
                    elif ftype == "end":
                        in_field_instr = False
                        skip_field_result = False
                elif stag == qn("w:instrText") and in_field_instr:
                    if sub.text:
                        field_instr_buf.append(sub.text)
                elif stag == qn("w:t") and not in_field_instr and not skip_field_result:
                    if sub.text:
                        parts.append(sub.text)
    return "".join(parts).strip()


def _extract_header_footer(part_obj: Any) -> tuple[str, str]:
    try:
        raw_paras = list(part_obj.paragraphs)
    except Exception:
        return "", "L"

    texts: list[str] = []
    first_align = "L"
    align_map = {
        WD_ALIGN_PARAGRAPH.CENTER: "C",
        WD_ALIGN_PARAGRAPH.RIGHT: "R",
    }
    for p in raw_paras:
        txt = _extract_para_text_with_fields(p)
        if txt:
            if not texts:
                first_align = align_map.get(p.alignment, "L")
            texts.append(txt)
    if not texts:
        return "", "L"
    return "  |  ".join(texts), first_align


def _extract_section_setup(sec: Any) -> _SectionSetup:
    setup = _SectionSetup()
    if sec is None:
        return setup
    if sec.page_width:
        setup.width_mm = max(80.0, min(600.0, sec.page_width / _EMU_PER_MM))
    if sec.page_height:
        setup.height_mm = max(80.0, min(850.0, sec.page_height / _EMU_PER_MM))
    if sec.top_margin is not None:
        setup.margin_top = max(8.0, min(60.0, sec.top_margin / _EMU_PER_MM))
    if sec.bottom_margin is not None:
        setup.margin_bottom = max(8.0, min(60.0, sec.bottom_margin / _EMU_PER_MM))
    if sec.left_margin is not None:
        setup.margin_left = max(8.0, min(60.0, sec.left_margin / _EMU_PER_MM))
    if sec.right_margin is not None:
        setup.margin_right = max(8.0, min(60.0, sec.right_margin / _EMU_PER_MM))

    if setup.width_mm - setup.margin_left - setup.margin_right < 40.0:
        setup.margin_left = 15.0
        setup.margin_right = 15.0

    setup.header_text, setup.header_align = _extract_header_footer(sec.header)
    setup.footer_text, setup.footer_align = _extract_header_footer(sec.footer)
    setup.different_first_page = bool(getattr(sec, "different_first_page_header_footer", False))
    if setup.different_first_page:
        setup.first_header_text, setup.first_header_align = _extract_header_footer(
            sec.first_page_header
        )
        setup.first_footer_text, setup.first_footer_align = _extract_header_footer(
            sec.first_page_footer
        )
    return setup


def _extract_doc_default_style(doc: Document, unicode_enabled: bool) -> _RunStyle:
    base = _RunStyle(family="dv-sans" if unicode_enabled else "Helvetica", size_pt=11.0)
    try:
        styles_el = doc.styles.element
        rpr_default = styles_el.find(
            f".//{qn('w:docDefaults')}/{qn('w:rPrDefault')}/{qn('w:rPr')}"
        )
        if rpr_default is not None:
            _apply_rpr_xml(base, rpr_default, unicode_enabled)
    except Exception:
        pass
    return base


def _apply_rpr_xml(style: _RunStyle, rpr: Any, unicode_enabled: bool) -> None:
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is not None:
        fname = rfonts.get(qn("w:ascii")) or rfonts.get(qn("w:hAnsi"))
        if fname:
            style.family = _map_font_family(fname, unicode_enabled)

    sz = rpr.find(qn("w:sz"))
    if sz is not None:
        val = sz.get(qn("w:val"))
        if val and val.isdigit():
            style.size_pt = max(6.0, min(72.0, int(val) / 2.0))

    b = rpr.find(qn("w:b"))
    if b is not None:
        val = b.get(qn("w:val"))
        style.bold = val not in ("0", "false", "False")

    i = rpr.find(qn("w:i"))
    if i is not None:
        val = i.get(qn("w:val"))
        style.italic = val not in ("0", "false", "False")

    u = rpr.find(qn("w:u"))
    if u is not None:
        val = u.get(qn("w:val"))
        style.underline = val not in ("none", "0", "false")

    strike = rpr.find(qn("w:strike"))
    if strike is not None:
        val = strike.get(qn("w:val"))
        style.strike = val not in ("0", "false", "False")

    caps = rpr.find(qn("w:caps"))
    if caps is not None:
        val = caps.get(qn("w:val"))
        style.caps = val not in ("0", "false", "False")

    color = rpr.find(qn("w:color"))
    if color is not None:
        val = color.get(qn("w:val"))
        if _hex_to_rgb(val) is not None:
            style.color_hex = f"#{val.lstrip('#')}"

    highlight = rpr.find(qn("w:highlight"))
    if highlight is not None and not style.color_hex:
        hval = highlight.get(qn("w:val"))
        if hval in _HIGHLIGHT_TEXT_FALLBACK:
            style.color_hex = _HIGHLIGHT_TEXT_FALLBACK[hval]

    vert = rpr.find(qn("w:vertAlign"))
    if vert is not None:
        val = vert.get(qn("w:val"))
        style.superscript = val == "superscript"
        style.subscript = val == "subscript"


def _resolve_paragraph_style(
    para: Paragraph,
    doc_default: _RunStyle,
    unicode_enabled: bool,
) -> _RunStyle:
    resolved = _RunStyle(
        family=doc_default.family,
        size_pt=doc_default.size_pt,
        bold=doc_default.bold,
        italic=doc_default.italic,
        underline=doc_default.underline,
        strike=doc_default.strike,
        caps=doc_default.caps,
        color_hex=doc_default.color_hex,
    )

    chain: list[Any] = []
    cur = para.style
    seen: set[int] = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        chain.append(cur)
        cur = getattr(cur, "base_style", None)

    for st in reversed(chain):
        el = getattr(st, "element", None)
        if el is None:
            continue
        rpr = el.find(qn("w:rPr"))
        if rpr is not None:
            _apply_rpr_xml(resolved, rpr, unicode_enabled)

    style_name = (para.style.name if para.style else "") or ""
    if style_name in _HEADING_FALLBACK_PT and resolved.size_pt == doc_default.size_pt:
        resolved.size_pt = _HEADING_FALLBACK_PT[style_name]
        if style_name.startswith("Heading") or style_name == "Title":
            resolved.bold = True

    return resolved


def _resolve_run_style(
    r_el: Any,
    para_style: _RunStyle,
    unicode_enabled: bool,
) -> _RunStyle:
    style = _RunStyle(
        family=para_style.family,
        size_pt=para_style.size_pt,
        bold=para_style.bold,
        italic=para_style.italic,
        underline=para_style.underline,
        strike=para_style.strike,
        caps=para_style.caps,
        color_hex=para_style.color_hex,
    )
    rpr = r_el.find(qn("w:rPr"))
    if rpr is not None:
        _apply_rpr_xml(style, rpr, unicode_enabled)
    return style


def _format_run_html(text: str, style: _RunStyle, href: str | None = None) -> str:
    if style.caps:
        text = text.upper()
    escaped = html.escape(text).replace("\t", "&nbsp;&nbsp;&nbsp;&nbsp;")
    if not escaped:
        return ""

    inner = escaped
    if style.bold:
        inner = f"<b>{inner}</b>"
    if style.italic:
        inner = f"<i>{inner}</i>"
    if style.underline:
        inner = f"<u>{inner}</u>"
    if style.strike:
        inner = f"<s>{inner}</s>"
    if style.superscript:
        inner = f"<sup>{inner}</sup>"
    elif style.subscript:
        inner = f"<sub>{inner}</sub>"

    attrs = [f'face="{style.family}"', f'size="{style.size_pt:.1f}"']
    color = style.color_hex or ("#1d4ed8" if href else None)
    if color:
        attrs.append(f'color="{color}"')
    inner = f'<font {" ".join(attrs)}>{inner}</font>'

    if href:
        safe_href = html.escape(href, quote=True)
        inner = f'<a href="{safe_href}">{inner}</a>'
    return inner


def _render_inline_image(pdf: _DocxPDF, drawing_el: Any, doc_part: Any) -> None:
    blip = drawing_el.find(f".//{qn('a:blip')}")
    if blip is None:
        return
    embed_id = blip.get(qn("r:embed"))
    if not embed_id or embed_id not in doc_part.related_parts:
        return

    img_bytes = doc_part.related_parts[embed_id].blob
    if not img_bytes:
        return

    extent = drawing_el.find(f".//{qn('wp:extent')}")
    width_mm: float | None = None
    height_mm: float | None = None
    if extent is not None:
        cx = extent.get("cx")
        cy = extent.get("cy")
        if cx and cx.isdigit():
            width_mm = int(cx) / _EMU_PER_MM
        if cy and cy.isdigit():
            height_mm = int(cy) / _EMU_PER_MM

    try:
        with Image.open(io.BytesIO(img_bytes)) as im:
            px_w, px_h = im.size
            if px_w <= 0 or px_h <= 0:
                return
            buf = io.BytesIO()
            fmt = (im.format or "").upper()
            if fmt in ("PNG", "JPEG"):
                buf.write(img_bytes)
            else:
                converted = im.convert("RGBA") if im.mode in ("P", "LA") else im.convert("RGB")
                converted.save(buf, format="PNG")
            buf.seek(0)
    except Exception:
        return

    max_w = max(10.0, pdf.w - pdf.l_margin - pdf.r_margin)
    max_h = max(20.0, pdf.h - pdf.t_margin - pdf.b_margin - 10.0)
    if width_mm is None:
        width_mm = min(max_w, px_w * 0.264583)
    if width_mm > max_w:
        scale = max_w / width_mm
        width_mm = max_w
        if height_mm is not None:
            height_mm *= scale
    if height_mm is not None and height_mm > max_h:
        scale = max_h / height_mm
        height_mm = max_h
        width_mm *= scale

    if pdf.get_y() + (height_mm or width_mm * (px_h / px_w)) > pdf.h - pdf.b_margin:
        pdf.add_page()

    pdf.image(buf, w=width_mm)
    pdf.ln(2.0)


def _extract_paragraph_segments(
    para: Paragraph,
    para_style: _RunStyle,
    pdf: _DocxPDF,
    doc_part: Any,
) -> list[tuple[str, Any]]:
    segments: list[tuple[str, Any]] = []

    def process_run(r_el: Any, href: str | None) -> None:
        r_style = _resolve_run_style(r_el, para_style, pdf.unicode_enabled)
        for child in r_el:
            tag = child.tag
            if tag == qn("w:t") and child.text:
                frag = _format_run_html(pdf.clean_text(child.text), r_style, href=href)
                if frag:
                    segments.append(("html", frag))
            elif tag == qn("w:tab"):
                segments.append(("html", "&nbsp;&nbsp;&nbsp;&nbsp;"))
            elif tag == qn("w:br"):
                if child.get(qn("w:type")) == "page":
                    segments.append(("page_break", None))
                else:
                    segments.append(("html", "<br>"))
            elif tag == qn("w:drawing"):
                segments.append(("image", child))

    for child in para._p:
        tag = child.tag
        if tag == qn("w:r"):
            process_run(child, href=None)
        elif tag == qn("w:hyperlink"):
            r_id = child.get(qn("r:id"))
            href: str | None = None
            if r_id and r_id in doc_part.rels:
                href = getattr(doc_part.rels[r_id], "_target", None) or getattr(
                    doc_part.rels[r_id], "target_ref", None
                )
            for sub in child.findall(qn("w:r")):
                process_run(sub, href=href)

    return segments


def _paragraph_alignment(para: Paragraph) -> WD_ALIGN_PARAGRAPH:
    if para.alignment is not None:
        return para.alignment
    cur = para.style
    seen: set[int] = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        pf = getattr(cur, "paragraph_format", None)
        if pf is not None and pf.alignment is not None:
            return pf.alignment
        cur = getattr(cur, "base_style", None)
    return WD_ALIGN_PARAGRAPH.LEFT


def _extract_paragraph_shading(para: Paragraph) -> tuple[int, int, int] | None:
    ppr = para._p.find(qn("w:pPr"))
    if ppr is None:
        return None
    shd = ppr.find(qn("w:shd"))
    if shd is None:
        return None
    return _hex_to_rgb(shd.get(qn("w:fill")))


def _extract_paragraph_borders(para: Paragraph) -> dict[str, tuple[tuple[int, int, int], float]]:
    """Return active paragraph borders: side -> (rgb, width_mm)."""
    ppr = para._p.find(qn("w:pPr"))
    if ppr is None:
        return {}
    pbdr = ppr.find(qn("w:pBdr"))
    if pbdr is None:
        return {}
    borders: dict[str, tuple[tuple[int, int, int], float]] = {}
    for side in ("top", "bottom", "left", "right"):
        el = pbdr.find(qn(f"w:{side}"))
        if el is None:
            continue
        val = (el.get(qn("w:val")) or "").lower()
        if not val or val in ("none", "nil"):
            continue
        rgb = _hex_to_rgb(el.get(qn("w:color"))) or (140, 140, 140)
        sz_raw = el.get(qn("w:sz"))
        # Word border sz is in eighths of a point
        width_mm = max(0.2, min(1.5, (int(sz_raw) / 8.0) * _PT_TO_MM)) if (sz_raw and sz_raw.isdigit()) else 0.3
        borders[side] = (rgb, width_mm)
    return borders


def _extract_line_height_multiplier(para: Paragraph) -> float | None:
    ppr = para._p.find(qn("w:pPr"))
    if ppr is None:
        return None
    spacing = ppr.find(qn("w:spacing"))
    if spacing is None:
        return None
    line_raw = spacing.get(qn("w:line"))
    rule = spacing.get(qn("w:lineRule")) or "auto"
    if not line_raw or not line_raw.isdigit():
        return None
    val = int(line_raw)
    if rule == "auto":
        return max(1.0, min(2.5, val / 240.0))
    return None


def _render_paragraph(
    pdf: _DocxPDF,
    para: Paragraph,
    doc_default: _RunStyle,
    numbering: _NumberingResolver,
    doc_part: Any,
) -> None:
    pf = para.paragraph_format
    if pf.page_break_before:
        pdf.add_page()

    para_style = _resolve_paragraph_style(para, doc_default, pdf.unicode_enabled)
    segments = _extract_paragraph_segments(para, para_style, pdf, doc_part)
    list_info = numbering.prefix_for(para, pdf.unicode_enabled)
    borders = _extract_paragraph_borders(para)
    shading = _extract_paragraph_shading(para)

    if not segments and list_info is None:
        if "bottom" in borders or "top" in borders:
            rgb, lw = borders.get("bottom") or borders["top"]
            y = pdf.get_y() + 1.5
            pdf.set_draw_color(*rgb)
            pdf.set_line_width(lw)
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.set_draw_color(0, 0, 0)
            pdf.set_line_width(0.2)
            pdf.ln(3.0)
        else:
            pdf.ln(max(2.5, para_style.size_pt * _PT_TO_MM * 0.7))
        return

    space_before = (pf.space_before / _EMU_PER_MM) if pf.space_before else 0.0
    space_after = (pf.space_after / _EMU_PER_MM) if pf.space_after else None
    if space_after is None:
        style_name = (para.style.name if para.style else "") or ""
        space_after = 2.8 if style_name.startswith("Heading") else 1.8

    left_indent = (pf.left_indent / _EMU_PER_MM) if pf.left_indent else 0.0
    right_indent = (pf.right_indent / _EMU_PER_MM) if pf.right_indent else 0.0
    first_line_indent = (pf.first_line_indent / _EMU_PER_MM) if pf.first_line_indent else 0.0
    if list_info is not None:
        _prefix, ilvl = list_info
        left_indent = max(left_indent, (ilvl + 1) * 6.0)

    max_indent = max(0.0, (pdf.w - pdf.l_margin - pdf.r_margin) * 0.45)
    left_indent = max(0.0, min(left_indent, max_indent))
    right_indent = max(0.0, min(right_indent, max_indent))

    align_html = _ALIGN_HTML.get(_paragraph_alignment(para), "left")
    lh_mult = _extract_line_height_multiplier(para)
    p_tag_open = (
        f'<p align="{align_html}" line-height="{lh_mult:.2f}">'
        if lh_mult
        else f'<p align="{align_html}">'
    )

    if space_before > 0:
        pdf.ln(min(space_before, 20.0))

    saved_l = pdf.l_margin
    saved_r = pdf.r_margin
    try:
        pdf.set_left_margin(saved_l + left_indent)
        pdf.set_right_margin(saved_r + right_indent)
        pdf.set_x(pdf.l_margin)

        # Render shaded callout paragraphs via a 1-cell borderless shaded table so fill sits behind text
        if shading is not None and not any(k != "html" for k, _ in segments):
            plain_text = pdf.clean_text(para.text.strip())
            if para_style.caps:
                plain_text = plain_text.upper()
            if list_info is not None:
                plain_text = f"{list_info[0]}{plain_text}"
            emphasis = ("B" if para_style.bold else "") + ("I" if para_style.italic else "")
            face = FontFace(
                family=para_style.family,
                emphasis=emphasis,
                size_pt=para_style.size_pt,
                color=_hex_to_rgb(para_style.color_hex),
                fill_color=shading,
            )
            pdf.set_font(para_style.family, emphasis, para_style.size_pt)
            with pdf.table(
                borders_layout=TableBordersLayout.NONE,
                first_row_as_headings=False,
                padding=(2.0, 3.0),
                line_height=para_style.size_pt * _PT_TO_MM * (lh_mult or 1.35),
            ) as box:
                row = box.row()
                row.cell(
                    plain_text,
                    style=face,
                    align=_ALIGN_CELL.get(_paragraph_alignment(para), Align.L),
                )
        else:
            start_page = pdf.page_no()
            start_y = pdf.get_y()
            if "top" in borders:
                rgb, lw = borders["top"]
                pdf.set_draw_color(*rgb)
                pdf.set_line_width(lw)
                pdf.line(pdf.l_margin, start_y, pdf.w - pdf.r_margin, start_y)
                pdf.set_draw_color(0, 0, 0)
                pdf.set_line_width(0.2)
                pdf.ln(1.0)

            html_buf: list[str] = []
            if first_line_indent > 1.5 and list_info is None:
                spaces = max(2, min(8, int(round(first_line_indent / 1.5))))
                html_buf.append("&nbsp;" * spaces)
            if list_info is not None:
                prefix_text, _ = list_info
                html_buf.append(_format_run_html(prefix_text, para_style))

            def flush_html() -> None:
                if not html_buf:
                    return
                pdf.set_font(para_style.family, "", para_style.size_pt)
                pdf.write_html(f"{p_tag_open}{''.join(html_buf)}</p>")
                html_buf.clear()

            for kind, payload in segments:
                if kind == "html":
                    html_buf.append(payload)
                elif kind == "page_break":
                    flush_html()
                    pdf.add_page()
                elif kind == "image":
                    flush_html()
                    _render_inline_image(pdf, payload, doc_part)

            flush_html()

            end_y = pdf.get_y()
            if "bottom" in borders:
                rgb, lw = borders["bottom"]
                pdf.set_draw_color(*rgb)
                pdf.set_line_width(lw)
                pdf.line(pdf.l_margin, end_y + 0.6, pdf.w - pdf.r_margin, end_y + 0.6)
                pdf.set_draw_color(0, 0, 0)
                pdf.set_line_width(0.2)
                pdf.ln(1.2)
            if "left" in borders and pdf.page_no() == start_page:
                rgb, lw = borders["left"]
                pdf.set_draw_color(*rgb)
                pdf.set_line_width(lw)
                pdf.line(pdf.l_margin - 1.5, start_y, pdf.l_margin - 1.5, end_y)
                pdf.set_draw_color(0, 0, 0)
                pdf.set_line_width(0.2)
    finally:
        pdf.set_left_margin(saved_l)
        pdf.set_right_margin(saved_r)
        pdf.set_x(saved_l)

    if space_after > 0:
        pdf.ln(min(space_after, 15.0))


def _cell_shading_rgb(tc_el: Any) -> tuple[int, int, int] | None:
    tc_pr = tc_el.find(qn("w:tcPr"))
    if tc_pr is None:
        return None
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        return None
    return _hex_to_rgb(shd.get(qn("w:fill")))


def _table_border_config(table: Table) -> tuple[TableBordersLayout, tuple[int, int, int]]:
    """Detect borderless, horizontal-only, or gridded tables from w:tblBorders."""
    tbl_pr = table._tbl.find(qn("w:tblPr"))
    tbl_borders = tbl_pr.find(qn("w:tblBorders")) if tbl_pr is not None else None
    if tbl_borders is None:
        return TableBordersLayout.ALL, (195, 195, 195)

    sides: dict[str, str] = {}
    border_rgb: tuple[int, int, int] = (195, 195, 195)
    for name in ("top", "bottom", "left", "right", "insideH", "insideV"):
        el = tbl_borders.find(qn(f"w:{name}"))
        if el is not None:
            val = (el.get(qn("w:val")) or "none").lower()
            sides[name] = val
            if val not in ("none", "nil"):
                rgb = _hex_to_rgb(el.get(qn("w:color")))
                if rgb is not None:
                    border_rgb = rgb

    if not sides:
        return TableBordersLayout.ALL, border_rgb

    active = {k for k, v in sides.items() if v not in ("none", "nil")}
    if not active:
        return TableBordersLayout.NONE, border_rgb
    if active.issubset({"top", "bottom", "insideH"}):
        return TableBordersLayout.HORIZONTAL_LINES, border_rgb
    return TableBordersLayout.ALL, border_rgb


def _table_col_widths(table: Table, usable_width: float, col_count: int) -> tuple[float, ...] | None:
    if col_count <= 0:
        return None
    tbl_grid = table._tbl.find(qn("w:tblGrid"))
    raw: list[float] = []
    if tbl_grid is not None:
        for gc in tbl_grid.findall(qn("w:gridCol")):
            w = gc.get(qn("w:w"))
            if w and w.isdigit():
                raw.append(int(w) / _TWIPS_PER_MM)
    if len(raw) != col_count or sum(raw) <= 0:
        return None
    total = sum(raw)
    scale = usable_width / total
    return tuple(max(8.0, w * scale) for w in raw)


def _format_cell_markdown(
    tc_el: Any,
    doc: Document,
    doc_default: _RunStyle,
    pdf: _DocxPDF,
) -> tuple[str, FontFace, Align]:
    fill_rgb = _cell_shading_rgb(tc_el)
    align = Align.L
    color_rgb: tuple[int, int, int] | None = None
    size_pt = min(doc_default.size_pt, 9.5)
    family = doc_default.family

    para_lines: list[str] = []
    p_els = tc_el.findall(qn("w:p"))
    for idx, p_el in enumerate(p_els):
        para = Paragraph(p_el, doc)
        p_style = _resolve_paragraph_style(para, doc_default, pdf.unicode_enabled)
        if idx == 0:
            align = _ALIGN_CELL.get(_paragraph_alignment(para), Align.L)
            family = p_style.family
            if p_style.color_hex:
                color_rgb = _hex_to_rgb(p_style.color_hex)

        run_parts: list[str] = []
        for r_el in p_el.findall(qn("w:r")):
            r_style = _resolve_run_style(r_el, p_style, pdf.unicode_enabled)
            if idx == 0 and color_rgb is None and r_style.color_hex:
                color_rgb = _hex_to_rgb(r_style.color_hex)
            if idx == 0 and r_style.size_pt:
                size_pt = min(r_style.size_pt, 11.0)
            txt = "".join(t.text or "" for t in r_el.findall(qn("w:t")))
            if not txt:
                continue
            if r_style.caps:
                txt = txt.upper()
            txt = pdf.clean_text(txt)
            # Escape fpdf2 markdown delimiters if literal
            safe = txt.replace("**", "* *").replace("__", "_ _").replace("--", "- -")
            if r_style.bold:
                safe = f"**{safe}**"
            if r_style.italic:
                safe = f"__{safe}__"
            if r_style.underline:
                safe = f"--{safe}--"
            run_parts.append(safe)

        line = "".join(run_parts).strip()
        if line:
            para_lines.append(line)

    text = "\n".join(para_lines)
    face = FontFace(
        family=family,
        emphasis="",
        size_pt=size_pt,
        color=color_rgb,
        fill_color=fill_rgb,
    )
    return text, face, align


def _parse_table_grid(table: Table) -> tuple[int, list[list[tuple[Any, int, int]]]]:
    """
    Walk raw w:tr / w:tc XML to resolve horizontal w:gridSpan (colspan)
    and vertical w:vMerge (rowspan), returning (col_count, rows_of_cell_specs).
    Each entry is (tc_el, colspan, rowspan) for non-continuation cells.
    """
    tr_els = table._tbl.findall(qn("w:tr"))
    if not tr_els:
        return 0, []

    # First pass: place each XML cell onto a logical (row, col) grid
    raw_rows: list[list[tuple[int, Any, int, str | None]]] = []
    max_cols = 0
    for tr in tr_els:
        row_items: list[tuple[int, Any, int, str | None]] = []
        col = 0
        for tc in tr.findall(qn("w:tc")):
            tc_pr = tc.find(qn("w:tcPr"))
            span_el = tc_pr.find(qn("w:gridSpan")) if tc_pr is not None else None
            span = int(span_el.get(qn("w:val"))) if (span_el is not None and (span_el.get(qn("w:val")) or "").isdigit()) else 1
            span = max(1, span)
            vm_el = tc_pr.find(qn("w:vMerge")) if tc_pr is not None else None
            if vm_el is None:
                vmerge: str | None = None
            else:
                vmerge = (vm_el.get(qn("w:val")) or "continue").lower()
            row_items.append((col, tc, span, vmerge))
            col += span
        max_cols = max(max_cols, col)
        raw_rows.append(row_items)

    # Compute rowspans for vMerge="restart" cells
    rowspan_map: dict[tuple[int, int], int] = {}
    skip_cells: set[tuple[int, int]] = set()
    active_merge: dict[int, tuple[int, int]] = {}  # col -> (start_row, col)

    for r_idx, row_items in enumerate(raw_rows):
        seen_cols: set[int] = set()
        for col, _tc, span, vmerge in row_items:
            seen_cols.add(col)
            if vmerge == "restart":
                active_merge[col] = (r_idx, col)
                rowspan_map[(r_idx, col)] = 1
            elif vmerge == "continue" and col in active_merge:
                origin = active_merge[col]
                rowspan_map[origin] = rowspan_map.get(origin, 1) + 1
                skip_cells.add((r_idx, col))
            else:
                active_merge.pop(col, None)
        for c in list(active_merge.keys()):
            if c not in seen_cols:
                active_merge.pop(c, None)

    parsed_rows: list[list[tuple[Any, int, int]]] = []
    for r_idx, row_items in enumerate(raw_rows):
        cells: list[tuple[Any, int, int]] = []
        for col, tc, span, _vmerge in row_items:
            if (r_idx, col) in skip_cells:
                continue
            rspan = rowspan_map.get((r_idx, col), 1)
            cells.append((tc, span, rspan))
        parsed_rows.append(cells)

    return max_cols, parsed_rows


def _render_table(
    pdf: _DocxPDF,
    table: Table,
    doc: Document,
    doc_default: _RunStyle,
) -> None:
    col_count, parsed_rows = _parse_table_grid(table)
    if col_count == 0 or not parsed_rows:
        return

    usable_w = max(40.0, pdf.w - pdf.l_margin - pdf.r_margin)
    col_widths = _table_col_widths(table, usable_w, col_count)
    borders_layout, border_rgb = _table_border_config(table)

    pdf.ln(1.5)
    pdf.set_font(doc_default.family, "", min(doc_default.size_pt, 9.5))
    pdf.set_draw_color(*border_rgb)

    first_tr = table._tbl.find(qn("w:tr"))
    first_tr_pr = first_tr.find(qn("w:trPr")) if first_tr is not None else None
    has_header_flag = first_tr_pr is not None and first_tr_pr.find(qn("w:tblHeader")) is not None

    with pdf.table(
        col_widths=col_widths,
        borders_layout=borders_layout,
        first_row_as_headings=has_header_flag,
        markdown=True,
        line_height=5.0,
        padding=(1.5, 2.0),
    ) as pdf_table:
        for row_idx, cell_specs in enumerate(parsed_rows):
            row = pdf_table.row()
            is_header = row_idx == 0 and has_header_flag
            for tc_el, colspan, rowspan in cell_specs:
                text, face, align = _format_cell_markdown(tc_el, doc, doc_default, pdf)
                if is_header and face.fill_color is None:
                    face = FontFace(
                        family=face.family,
                        emphasis="B",
                        size_pt=face.size_pt,
                        color=face.color,
                        fill_color=(242, 242, 240),
                    )
                row.cell(
                    text,
                    style=face,
                    align=align,
                    colspan=colspan,
                    rowspan=rowspan,
                )

    pdf.set_draw_color(0, 0, 0)
    pdf.ln(2.5)


class DocxToPdfConverter(BaseConverter):
    id = "docx-to-pdf"
    label = "DOCX to PDF"
    category = "document"
    source_exts = ("docx",)
    target_exts = ("pdf",)

    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict[str, Any] | None = None,
    ) -> bytes:
        doc = Document(io.BytesIO(input_bytes))
        sections = list(doc.sections)
        section_idx = 0
        initial_setup = _extract_section_setup(sections[0] if sections else None)

        pdf = _DocxPDF(initial_setup)
        pdf.add_page()

        doc_default = _extract_doc_default_style(doc, pdf.unicode_enabled)
        numbering = _NumberingResolver(doc)

        for child in doc.element.body:
            if child.tag == qn("w:p"):
                para = Paragraph(child, doc)
                _render_paragraph(pdf, para, doc_default, numbering, doc.part)

                # Detect mid-document section break (w:pPr/w:sectPr)
                ppr = child.find(qn("w:pPr"))
                if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
                    section_idx += 1
                    if section_idx < len(sections):
                        next_setup = _extract_section_setup(sections[section_idx])
                        pdf.apply_section_margins(next_setup)
                        pdf.add_page(format=(next_setup.width_mm, next_setup.height_mm))
            elif child.tag == qn("w:tbl"):
                table = Table(child, doc)
                _render_table(pdf, table, doc, doc_default)

        return bytes(pdf.output())
