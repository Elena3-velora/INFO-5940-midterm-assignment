"""Export rendering: character checks (rules C1, C2) and the DOCX and PDF renderers.

Everything returns bytes built in memory (rule F1, NFR-102). The only file access
is reading the bundled font.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.text.run import Run
from fpdf import FPDF
from fpdf.fonts import TTFFont

from app.errors import InvalidInputError
from app.fonts import BOLD_FONT, FONT_FAMILY, REGULAR_FONT
from app.models import DocLine, ExportFormat, LineKind

#: Kinds printed in the bold face (rules L1, L2; domain-entities §1).
BOLD_KINDS: frozenset[LineKind] = frozenset({"name", "section", "entry"})

#: The renderers' bullet. It is in both faces (Step 0's test).
BULLET = "•"

#: C2: characters XML 1.0 cannot hold. python-docx raises ValueError for them (F5).
_XML_INVALID: frozenset[int] = frozenset(
    [*range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0xFFFE, 0xFFFF, *range(0xD800, 0xE000)]
)

#: How many distinct characters a message names before "and N more".
MAX_NAMED = 3
#: Where the quoted line is cut.
QUOTE_CHARS = 30


@lru_cache(maxsize=2)
def _codepoints(path: Path) -> frozenset[int]:
    """The face's character map, read through fpdf2's own loader -- the same object
    that will draw the PDF, so the check and the renderer cannot disagree."""
    pdf = FPDF()
    pdf.add_font("probe", "", str(path))
    font = pdf.fonts["probe"]
    assert isinstance(font, TTFFont)  # add_font with a file always gives a TTFFont
    return frozenset(font.cmap)


def _face(kind: LineKind) -> Path:
    return BOLD_FONT if kind in BOLD_KINDS else REGULAR_FONT


def _cannot_write(ch: str, kind: LineKind, fmt: ExportFormat) -> bool:
    if fmt == "docx":
        return ord(ch) in _XML_INVALID
    # C1: every character must be in the face used. (The design exempts the ordinary
    # space; it is in the font's map, so no exemption is needed -- Step 3 finding.)
    return ord(ch) not in _codepoints(_face(kind))


def _findings(lines: Iterable[DocLine], fmt: ExportFormat) -> tuple[list[str], DocLine | None]:
    """Distinct unwritable characters in order of first appearance, and the first line
    holding the first of them."""
    found: list[str] = []
    first_line: DocLine | None = None
    for line in lines:
        for ch in line.text:
            if ch not in found and _cannot_write(ch, line.kind, fmt):
                found.append(ch)
                if first_line is None:
                    first_line = line
    return found, first_line


def unshowable_characters(lines: Iterable[DocLine], fmt: ExportFormat) -> list[str]:
    """C1 for PDF, C2 for DOCX: distinct characters, in order of first appearance."""
    return _findings(lines, fmt)[0]


def _name(ch: str) -> str:
    code = f"U+{ord(ch):04X}"
    return f'"{ch}" ({code})' if ch.isprintable() and not ch.isspace() else code


def _quote(line: DocLine) -> str:
    text = "".join(ch for ch in line.text if ch.isprintable())
    return text if len(text) <= QUOTE_CHARS else text[:QUOTE_CHARS] + "…"


def _named_list(chars: list[str]) -> str:
    shown = [_name(ch) for ch in chars[:MAX_NAMED]]
    text = ", ".join(shown)
    if len(chars) > MAX_NAMED:
        text += f" and {len(chars) - MAX_NAMED} more"
    return text


def character_message(lines: list[DocLine], fmt: ExportFormat) -> str | None:
    """The 422 text for C1 or C2, or None when every character can be written."""
    chars, line = _findings(lines, fmt)
    if not chars or line is None:
        return None
    where = _quote(line)
    if fmt == "pdf":
        return (
            f'The PDF font cannot show {_named_list(chars)} in "{where}". '
            "Please export as DOCX instead."
        )
    codes = [f"U+{ord(ch):04X}" for ch in chars[:MAX_NAMED]]
    listed = ", ".join(codes) + (
        f" and {len(chars) - MAX_NAMED} more" if len(chars) > MAX_NAMED else ""
    )
    step = "the cover letter step" if line.kind == "paragraph" else "the resume review step"
    if len(chars) == 1:
        return (
            f'There is a hidden control character ({listed}) in "{where}". '
            f"Please remove it on {step}."
        )
    return (
        f'There are hidden control characters ({listed}) in "{where}". '
        f"Please remove them on {step}."
    )


def check_characters(lines: list[DocLine], fmt: ExportFormat) -> None:
    """Raise 422 naming the characters (C1/C2). Never replaces or drops one (FR-809)."""
    message = character_message(lines, fmt)
    if message is not None:
        raise InvalidInputError(message)


# --- Shared style table (rules L6; domain-entities §1; D-2) -----------------------------


@dataclass(frozen=True)
class LineStyle:
    size: float  # points
    bold: bool = False
    space_before: float = 0.0  # points
    space_after: float = 0.0
    hanging: bool = False  # bullet: "•" then the text, hanging indent


STYLES: dict[LineKind, LineStyle] = {
    "name": LineStyle(size=16, bold=True, space_after=2),
    "contact": LineStyle(size=10, space_after=10),
    "section": LineStyle(size=12, bold=True, space_before=10, space_after=2),
    "entry": LineStyle(size=10.5, bold=True, space_before=4),
    "bullet": LineStyle(size=10.5, hanging=True),
    "line": LineStyle(size=10.5),
    "paragraph": LineStyle(size=10.5, space_before=8),
}

#: A plain line straight after a letter paragraph (the closing) gets the same gap.
AFTER_PARAGRAPH_GAP = 8.0

PAGE_WIDTH_IN = 8.5
PAGE_HEIGHT_IN = 11.0
MARGIN_IN = 0.75
#: Bullet text starts here; the "•" sits at the margin.
BULLET_INDENT_IN = 0.22


def space_before(line: DocLine, previous: DocLine | None) -> float:
    gap = STYLES[line.kind].space_before
    if previous is not None and previous.kind == "paragraph" and line.kind == "line":
        gap = max(gap, AFTER_PARAGRAPH_GAP)
    return 0.0 if previous is None else gap


# --- DOCX (python-docx; rules L6-L8) ----------------------------------------------------


def _set_run_font(run: Run, style: LineStyle) -> None:
    """Every run names the one font for every script, with no theme font left to win."""
    run.font.name = FONT_FAMILY
    run.font.size = Pt(style.size)
    run.font.bold = style.bold
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:  # pragma: no cover - font.name above always creates it
        fonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.insert(0, fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attr), FONT_FAMILY)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        fonts.attrib.pop(qn(attr), None)


def render_docx(lines: list[DocLine], title: str) -> bytes:
    """One document, in memory. Runs C2 first, so python-docx never sees a character
    XML cannot hold (F5)."""
    check_characters(lines, "docx")
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(PAGE_WIDTH_IN), Inches(PAGE_HEIGHT_IN)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Inches(MARGIN_IN))

    normal = document.styles["Normal"]
    normal.font.name = FONT_FAMILY
    normal.font.size = Pt(10.5)

    previous: DocLine | None = None
    for line in lines:
        style = STYLES[line.kind]
        paragraph = document.add_paragraph(style="Normal")
        fmt = paragraph.paragraph_format
        fmt.space_before = Pt(space_before(line, previous))
        fmt.space_after = Pt(style.space_after)
        fmt.line_spacing = 1.0
        if style.hanging:
            fmt.left_indent = Inches(BULLET_INDENT_IN)
            fmt.first_line_indent = Inches(-BULLET_INDENT_IN)
            fmt.tab_stops.add_tab_stop(Inches(BULLET_INDENT_IN))
            text = f"{BULLET}\t{line.text}"
        else:
            text = line.text
        _set_run_font(paragraph.add_run(text), style)
        previous = line

    # L8 (F6): python-docx's template says author "python-docx".
    props = document.core_properties
    props.title = title
    props.author = ""
    props.comments = ""
    props.last_modified_by = ""
    props.keywords = ""
    props.subject = ""

    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


# --- PDF (fpdf2; rules L6, L8) ----------------------------------------------------------

PT_PER_IN = 72.0
#: Line height as a multiple of the font size.
LEADING = 1.25


def render_pdf(lines: list[DocLine], title: str) -> bytes:
    """One document, in memory. Runs C1 itself before drawing: fpdf2 alone drops a
    character its font lacks and only logs it (F3), so nothing is drawn until every
    character is known to be in the face that will draw it. No fallback fonts."""
    check_characters(lines, "pdf")
    margin = MARGIN_IN * PT_PER_IN
    pdf = FPDF(unit="pt", format="letter")
    pdf.set_margins(margin, margin, margin)
    pdf.set_auto_page_break(auto=True, margin=margin)
    pdf.add_font(FONT_FAMILY, "", str(REGULAR_FONT))
    pdf.add_font(FONT_FAMILY, "B", str(BOLD_FONT))
    pdf.set_title(title)
    pdf.set_text_color(0, 0, 0)
    pdf.add_page()

    indent = BULLET_INDENT_IN * PT_PER_IN
    previous: DocLine | None = None
    for line in lines:
        style = STYLES[line.kind]
        height = style.size * LEADING
        pdf.set_font(FONT_FAMILY, "B" if style.bold else "", style.size)
        gap = space_before(line, previous)
        if gap and pdf.get_y() > pdf.t_margin:  # no gap at the top of a page
            pdf.ln(gap)
        if style.hanging:
            # Keep the bullet with the first line of its text.
            if pdf.will_page_break(height):
                pdf.add_page()
            pdf.set_x(pdf.l_margin)
            pdf.cell(indent, height, BULLET)
            pdf.multi_cell(0, height, line.text, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.multi_cell(0, height, line.text, new_x="LMARGIN", new_y="NEXT")
        if style.space_after:
            pdf.ln(style.space_after)
        previous = line
    return bytes(pdf.output())
