"""Intake validation (FR-111 to FR-115, business-rules.md section 1)."""

from __future__ import annotations

import pytest

from app.errors import InvalidInputError
from app.services.resume import (
    MAX_UPLOAD_BYTES,
    extract_text,
    normalise_newlines,
    validate_pasted,
    validate_upload,
)
from tests.fixtures.documents import make_docx, make_pdf

LONG = (
    "Alex Chen\n"
    "Ithaca, NY | alex@example.com | (607) 555-0199\n"
    "EDUCATION\n"
    "Cornell University, Ithaca NY\n"
    "BA in Economics, expected May 2027\n"
    "EXPERIENCE\n"
    "Research Assistant, Campus Policy Lab\n"
    "Cleaned and merged 12 survey datasets covering 3,400 responses\n"
    "Wrote a weekly summary read by 8 staff members\n"
    "SKILLS\n"
    "Python, SQL, Stata, Excel\n"
)


# --- V1: extension (FR-110) --------------------------------------------------


@pytest.mark.parametrize("filename", ["resume.pages", "resume.txt", "resume", "resume.PDF.exe"])
def test_an_unsupported_extension_is_rejected(filename: str) -> None:
    with pytest.raises(InvalidInputError, match="Please upload a PDF or DOCX file"):
        validate_upload(filename, b"%PDF-1.4 whatever")


def test_the_extension_check_is_case_insensitive() -> None:
    assert validate_upload("RESUME.PDF", make_pdf(LONG)) == "pdf"


# --- V2: signature (FR-111) --------------------------------------------------


def test_a_pdf_extension_with_a_zip_signature_is_rejected() -> None:
    """FR-111 requires BOTH checks. An extension is a claim by whoever named the
    file; the signature is the file's own account of itself."""
    with pytest.raises(InvalidInputError, match="isn't a valid PDF"):
        validate_upload("resume.pdf", make_docx(LONG))


def test_a_docx_extension_with_a_pdf_signature_is_rejected() -> None:
    with pytest.raises(InvalidInputError, match="isn't a valid DOCX"):
        validate_upload("resume.docx", make_pdf(LONG))


def test_a_matching_pdf_passes() -> None:
    assert validate_upload("resume.pdf", make_pdf(LONG)) == "pdf"


def test_a_matching_docx_passes() -> None:
    assert validate_upload("resume.docx", make_docx(LONG)) == "docx"


# --- V3: size (FR-112) -------------------------------------------------------


def test_exactly_five_megabytes_passes() -> None:
    content = make_pdf(LONG)
    padded = content + b"\n%" + b"x" * (MAX_UPLOAD_BYTES - len(content) - 2)
    assert len(padded) == MAX_UPLOAD_BYTES
    assert validate_upload("resume.pdf", padded) == "pdf"


def test_one_byte_over_five_megabytes_fails() -> None:
    content = make_pdf(LONG)
    padded = content + b"\n%" + b"x" * (MAX_UPLOAD_BYTES - len(content) - 1)
    assert len(padded) == MAX_UPLOAD_BYTES + 1
    with pytest.raises(InvalidInputError, match="over 5 MB"):
        validate_upload("resume.pdf", padded)


# --- V4: page count (FR-112) -------------------------------------------------


def test_four_pages_passes() -> None:
    assert validate_upload("resume.pdf", make_pdf(LONG, pages=4)) == "pdf"


def test_five_pages_fails_and_names_the_count() -> None:
    with pytest.raises(InvalidInputError, match="That PDF is 5 pages"):
        validate_upload("resume.pdf", make_pdf(LONG, pages=5))


# --- V5, V6b: pasted text (FR-113, FR-114) -----------------------------------


def test_pasted_text_over_the_limit_is_rejected_with_its_length() -> None:
    with pytest.raises(InvalidInputError, match="over the 20,000 limit"):
        validate_pasted("x" * 20_001)


def test_pasted_text_at_the_limit_passes() -> None:
    validate_pasted("x" * 20_000)


def test_short_pasted_text_gets_its_own_message() -> None:
    """V6b, FR-114 as amended 2026-12-16.

    The file route says "paste your resume text instead", which is advice a
    paster has already taken. The two routes must not share a message.
    """
    with pytest.raises(InvalidInputError, match="too short to be a resume"):
        validate_pasted("Alex Chen, Cornell.")


def test_the_two_short_input_messages_differ() -> None:
    """The point of the FR-114 amendment, asserted directly."""
    with pytest.raises(InvalidInputError) as paste:
        validate_pasted("too short")
    with pytest.raises(InvalidInputError) as upload:
        extract_text(make_pdf("Alex Chen"), "pdf")
    paste_message = paste.value.public_message
    file_message = upload.value.public_message
    assert paste_message != file_message
    assert "scanned image" in file_message
    assert "scanned image" not in paste_message


# --- V6a: the scanned-PDF floor (FR-114) --------------------------------------


def test_a_pdf_with_almost_no_text_is_rejected_as_a_scan() -> None:
    with pytest.raises(InvalidInputError, match="scanned image"):
        extract_text(make_pdf("Alex Chen"), "pdf")


# --- extract_text ------------------------------------------------------------


def test_pdf_text_round_trips() -> None:
    text = extract_text(make_pdf(LONG), "pdf")
    assert "Research Assistant" in text
    assert "Python, SQL, Stata, Excel" in text


def test_docx_text_round_trips() -> None:
    text = extract_text(make_docx(LONG), "docx")
    assert "Research Assistant" in text
    assert "EDUCATION" in text


def test_docx_table_cells_are_not_lost() -> None:
    """Two-column resumes keep whole sections in tables."""
    import io as _io

    import docx

    document = docx.Document()
    document.add_paragraph(LONG)
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Certifications"
    table.rows[0].cells[1].text = "Tableau Desktop Specialist"
    buffer = _io.BytesIO()
    document.save(buffer)

    text = extract_text(buffer.getvalue(), "docx")
    assert "Tableau Desktop Specialist" in text


def test_extraction_never_touches_the_filesystem(monkeypatch: pytest.MonkeyPatch) -> None:
    """FR-115, NFR-102: BytesIO only, no disk and no temp file."""
    import builtins
    import pathlib
    import tempfile

    # Build the fixtures BEFORE the trap: python-docx reads its own default
    # template from site-packages when creating a document. That is the test's
    # own setup, not the code under test.
    pdf_bytes = make_pdf(LONG)
    docx_bytes = make_docx(LONG)

    def explode(*args: object, **kwargs: object) -> None:
        raise AssertionError("extraction touched the filesystem")

    monkeypatch.setattr(builtins, "open", explode)
    monkeypatch.setattr(pathlib.Path, "write_bytes", explode)
    monkeypatch.setattr(pathlib.Path, "write_text", explode)
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", explode)
    monkeypatch.setattr(tempfile, "mkstemp", explode)

    assert "Research Assistant" in extract_text(pdf_bytes, "pdf")
    assert "Research Assistant" in extract_text(docx_bytes, "docx")


def test_newlines_are_normalised_so_line_numbers_are_stable() -> None:
    assert normalise_newlines("a\r\nb\rc\nd") == "a\nb\nc\nd"


def test_extraction_logs_nothing_itself(caplog: pytest.LogCaptureFixture) -> None:
    """The ROUTE logs resume_extracted, with the session id.

    This function logged it too, which emitted a second, sessionless copy on the
    two file paths only -- useless for tracing and misleading in any count.
    Found by reading the real server's log during the Step 13.5 walkthrough, not
    by a test; recorded as one now.
    """
    import logging

    with caplog.at_level(logging.INFO, logger="storywell"):
        extract_text(make_pdf(LONG), "pdf")
        extract_text(make_docx(LONG), "docx")

    assert [r for r in caplog.records if "resume_extracted" in r.getMessage()] == []
