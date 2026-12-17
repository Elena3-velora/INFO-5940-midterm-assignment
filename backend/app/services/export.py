"""Export: rules B1-B6 and F1-F8 (Unit 6 business-rules.md). No LLM call (decision 1).

The whole path runs synchronously with nothing awaited, so no edit can interleave
with an export (F7), and it changes nothing in the session (EX-11). Files are built
in memory only (F1, NFR-102).
"""

from __future__ import annotations

import re
import unicodedata
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO

from app.errors import ExportBlockedError, InvalidInputError
from app.log import LogEvent, log_event
from app.models import DocLine, ExportContent, ExportContents, ExportFormat
from app.services.export_layout import letter_lines, resume_lines
from app.services.export_render import render_docx, render_pdf
from app.services.shared import build_final_resume_content
from app.store import SessionState

#: B2: the screen disables the option; this is the server's backstop (D-8).
NO_LETTER_MESSAGE = "There is no cover letter to export. Choose the resume only."

#: F3/F4.
RESUME_LABEL = "Resume"
LETTER_LABEL = "Cover_Letter"
BUNDLE_LABEL = "Application"
MAX_STEM_CHARS = 60

MEDIA_TYPES: dict[str, str] = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
    "zip": "application/zip",
}

_RENDERERS: dict[ExportFormat, Callable[[list[DocLine], str], bytes]] = {
    "docx": render_docx,
    "pdf": render_pdf,
}

_NOT_ALLOWED = re.compile(r"[^A-Za-z0-9-]+")

#: Letters NFKD leaves whole (they have no combining accent to strip). Without this,
#: "Øystein" lost its first letter (Step 6 finding).
_FOLD = str.maketrans({
    "Ø": "O", "ø": "o", "Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "Ð": "D", "ð": "d",
    "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe", "ß": "ss", "Þ": "Th", "þ": "th",
    "ı": "i", "Ħ": "H", "ħ": "h",
})  # fmt: skip


@dataclass(frozen=True)
class ExportFile:
    """One response body. Never stored, never on disk."""

    filename: str
    media_type: str
    data: bytes


def _includes_letter(contents: ExportContents) -> bool:
    return contents != "resume"


def _includes_resume(contents: ExportContents) -> bool:
    return contents != "cover_letter"


def assemble_export_content(session: SessionState, contents: ExportContents) -> ExportContent:
    """B2-B4, in that order. Raises 422 (no letter) or 409 EXPORT_BLOCKED (reasons)."""
    with_letter = _includes_letter(contents)
    if with_letter and session.cover_letter is None:
        raise InvalidInputError(NO_LETTER_MESSAGE)
    reasons = session.export_block_reasons()
    if with_letter:
        reasons += session.letter_export_block_reasons()
    if reasons:
        log_event(LogEvent.export_blocked, session_id=session.session_id, count=len(reasons))
        raise ExportBlockedError(reasons)
    return ExportContent(
        contact=session.contact,
        items=build_final_resume_content(session) if _includes_resume(contents) else [],
        cover_letter=session.cover_letter if with_letter else None,
    )


def file_stem(name: str) -> str:
    """F2: accents folded to ASCII, every other run of disallowed characters -> one "_",
    trimmed, at most 60 characters. May be empty (F4 then applies)."""
    folded = "".join(
        ch
        for ch in unicodedata.normalize("NFKD", name.translate(_FOLD))
        if not unicodedata.combining(ch)
    )
    stem = _NOT_ALLOWED.sub("_", folded).strip("_")
    return stem[:MAX_STEM_CHARS].strip("_")


def file_name(stem: str, label: str, extension: str) -> str:
    """F3, with F4's fallback when the stem is empty."""
    return f"{stem}_{label}.{extension}" if stem else f"{label}.{extension}"


def package_zip(files: dict[str, bytes]) -> bytes:
    """F5: one deflated .zip, built in memory, entries in the order given."""
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def export_files(session: SessionState, contents: ExportContents, fmt: ExportFormat) -> ExportFile:
    """The whole export: checks, layout, character checks, render, zip (rules §1-§3)."""
    content = assemble_export_content(session, contents)
    documents: list[tuple[str, str, list[DocLine]]] = []
    if _includes_resume(contents):
        documents.append((RESUME_LABEL, "Resume", resume_lines(content.contact, content.items)))
    if content.cover_letter is not None:
        documents.append(
            (LETTER_LABEL, "Cover Letter", letter_lines(content.contact, content.cover_letter))
        )

    stem = file_stem(content.contact.name)
    render = _RENDERERS[fmt]
    # Every document is rendered (each runs its character check) before anything is
    # returned, so a refusal never leaves a partial result (D-6).
    rendered = {
        file_name(stem, label, fmt): render(lines, title) for label, title, lines in documents
    }

    if len(rendered) == 1:
        [(name, data)] = rendered.items()
        result = ExportFile(name, MEDIA_TYPES[fmt], data)
    else:
        result = ExportFile(
            file_name(stem, BUNDLE_LABEL, "zip"), MEDIA_TYPES["zip"], package_zip(rendered)
        )
    log_event(
        LogEvent.export_built,
        session_id=session.session_id,
        counts={
            "pdf": int(fmt == "pdf"),
            "resume": int(_includes_resume(contents)),
            "letter": int(content.cover_letter is not None),
            "lines": sum(len(lines) for _, _, lines in documents),
            "bytes": len(result.data),
        },
    )
    return result
