"""Export rendering: character checks (rules C1, C2) and the DOCX and PDF renderers.

Everything returns bytes built in memory (rule F1, NFR-102). The only file access
is reading the bundled font.
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import TTFFont

from app.errors import InvalidInputError
from app.fonts import BOLD_FONT, REGULAR_FONT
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
