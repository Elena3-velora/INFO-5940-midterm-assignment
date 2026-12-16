"""Resume intake, parsing, and correction (Unit 5 — Resume Pipeline).

Pipeline order is load-bearing for privacy:

    validate_upload -> extract_text -> extract_contact_block -> parse_resume

The first three are deterministic and all precede the single LLM call, so no
contact detail can reach a prompt (NFR-106) -- not because a prompt builder
remembers to exclude it, but because it has already been removed from the text
the prompt is built from.
"""

from __future__ import annotations

import io
import re

from app.errors import InvalidInputError
from app.log import LogEvent, log_event

#: FR-112. Bytes, not megabytes, so the comparison needs no conversion.
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 4
#: FR-113.
MAX_PASTED_CHARS = 20_000
#: FR-114. Below this there is nothing to parse, whichever route it arrived by.
MIN_TEXT_CHARS = 200

_PDF_SIGNATURE = b"%PDF"
#: DOCX is a ZIP. "PK\x03\x04" is a plain archive; the other two are the empty
#: and spanned forms, which a real .docx will not be but which identify the
#: format rather than something else entirely.
_ZIP_SIGNATURES = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")

Source = str  # "pdf" | "docx" | "text"


def _extension(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def validate_upload(filename: str, content: bytes) -> Source:
    """Validate an uploaded file and return its source kind (FR-111 to FR-113).

    First failure wins, so the user gets one clear reason rather than a list of
    everything wrong at once. Every message is user-facing and is rendered
    verbatim by the browser (NFR-804).

    Does NOT check the 200-character floor: that needs the extracted text, so it
    lives in `extract_text`.
    """
    extension = _extension(filename)
    if extension not in ("pdf", "docx"):
        # V1
        raise InvalidInputError("Please upload a PDF or DOCX file, or paste your resume text.")

    # V2 -- FR-111 requires BOTH extension and signature. An extension alone is
    # a claim by whoever named the file; the signature is the file's own account
    # of itself, and a mismatch is the case worth catching.
    if extension == "pdf" and not content.startswith(_PDF_SIGNATURE):
        raise InvalidInputError("That file isn't a valid PDF. Please re-save it and try again.")
    if extension == "docx" and not content.startswith(_ZIP_SIGNATURES):
        raise InvalidInputError("That file isn't a valid DOCX. Please re-save it and try again.")

    # V3
    if len(content) > MAX_UPLOAD_BYTES:
        raise InvalidInputError("That file is over 5 MB. Please upload a smaller file.")

    # V4
    if extension == "pdf":
        pages = _count_pdf_pages(content)
        if pages > MAX_PDF_PAGES:
            raise InvalidInputError(
                f"That PDF is {pages} pages. Please upload a resume of 4 pages or fewer."
            )

    return extension


def validate_pasted(text: str) -> None:
    """Validate pasted resume text (FR-113, FR-114)."""
    # V5
    if len(text) > MAX_PASTED_CHARS:
        raise InvalidInputError(
            f"That's {len(text)} characters, over the 20,000 limit. Please shorten it."
        )
    # V6b -- the paste route's own message. Telling someone who has just pasted
    # 40 characters to "paste your resume text instead" is advice they have
    # already taken (FR-114, amended 2026-12-16).
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise InvalidInputError(
            "That's too short to be a resume. Please paste your full resume text."
        )


def _count_pdf_pages(content: bytes) -> int:
    import pdfplumber

    # BytesIO throughout: nothing is written to disk or a temp file (FR-115).
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return len(pdf.pages)


def extract_text(content: bytes, source: Source) -> str:
    """Deterministic text extraction. No LLM (FR-120, Q1 = A).

    Raises on the V6a scanned-PDF case: a PDF that yields almost no text is
    almost always an image, and the user cannot tell that from the file.
    """
    if source == "pdf":
        text = _extract_pdf(content)
    elif source == "docx":
        text = _extract_docx(content)
    else:  # pragma: no cover - pasted text does not reach this function
        raise InvalidInputError("Please upload a PDF or DOCX file, or paste your resume text.")

    # V6a
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise InvalidInputError(
            "We couldn't read any text from that file — it may be a scanned image. "
            "Please paste your resume text instead."
        )
    log_event(LogEvent.resume_extracted, chars=len(text))
    return text


def _extract_pdf(content: bytes) -> str:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _extract_docx(content: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(content))
    lines = [p.text for p in document.paragraphs]
    # Tables hold real resume content often enough that skipping them would lose
    # whole sections of a two-column layout.
    for table in document.tables:
        for row in table.rows:
            lines.extend(cell.text for cell in row.cells)
    return "\n".join(lines)


def normalise_newlines(text: str) -> str:
    """Collapse Windows and old-Mac line endings so line numbering is stable."""
    return re.sub(r"\r\n?", "\n", text)
