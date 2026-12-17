"""Read an exported DOCX or PDF back and compare it with its layout (decision 9, EX-2).

Used by the unit, API, walkthrough and sample-file checks, so every level compares
the same way. Only files this code made are opened (SECURITY-13).
"""

from __future__ import annotations

import re
from io import BytesIO

import pdfplumber
from docx import Document

from app.models import DocLine
from app.services.export_render import BULLET


def squash(text: str) -> str:
    """All whitespace removed: how a wrapped or page-broken PDF line compares (EX-2).
    A soft hyphen (U+00AD) is invisible unless a line breaks at it, as in Word, so it
    is removed too. (A break that falls AT a soft hyphen is not covered by this helper.)"""
    return re.sub(r"\s+|\u00ad", "", text)


def printed(line: DocLine) -> str:
    """The text a line prints, with the renderer's bullet."""
    return f"{BULLET} {line.text}" if line.kind == "bullet" else line.text


def docx_paragraphs(data: bytes) -> list[str]:
    """Paragraph texts, the bullet prefix ("•" + tab) removed."""
    texts = [p.text for p in Document(BytesIO(data)).paragraphs]
    return [t[2:] if t.startswith(f"{BULLET}\t") else t for t in texts]


def pdf_text(data: bytes) -> str:
    with pdfplumber.open(BytesIO(data)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def pdf_pages(data: bytes) -> int:
    with pdfplumber.open(BytesIO(data)) as pdf:
        return len(pdf.pages)


def first_missing_line(lines: list[DocLine], text: str) -> str | None:
    """Walk the lines in order through the squashed text; name the first not found
    after the previous one. A diagnostic: equality is the actual check."""
    haystack, cursor = squash(text), 0
    for line in lines:
        needle = squash(printed(line))
        at = haystack.find(needle, cursor)
        if at < 0:
            return line.text
        cursor = at + len(needle)
    return None


def assert_pdf_matches(data: bytes, lines: list[DocLine]) -> None:
    text = pdf_text(data)
    missing = first_missing_line(lines, text)
    assert missing is None, f"first line not found in order: {missing!r}"
    assert squash(text) == squash("".join(printed(line) for line in lines))


def assert_docx_matches(data: bytes, lines: list[DocLine]) -> None:
    assert docx_paragraphs(data) == [line.text for line in lines]
