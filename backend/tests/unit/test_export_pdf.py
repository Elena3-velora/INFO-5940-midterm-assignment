"""Unit 6 Step 5: the PDF renderer, read back (rules L6, L8; EX-2, EX-4, EX-5)."""

from __future__ import annotations

import logging
from io import BytesIO

import pdfplumber
import pytest
from hypothesis import given, settings

from app.errors import InvalidInputError
from app.models import ContactInfo, DocLine, ResumeItem
from app.services.export_layout import resume_lines
from app.services.export_render import render_pdf
from tests.unit.export_fixtures import RESUME_LINES, contacts, resume_items
from tests.unit.export_readback import (
    assert_pdf_matches,
    first_missing_line,
    pdf_pages,
    pdf_text,
)
from tests.unit.test_export_docx import CASES, UNBROKEN


@pytest.mark.parametrize("lines", CASES.values(), ids=CASES.keys())
def test_text_equals_the_lines_with_whitespace_removed(lines: list[DocLine]) -> None:
    assert_pdf_matches(render_pdf(lines, "Resume"), lines)


def test_the_long_resume_runs_to_at_least_three_pages_and_still_matches() -> None:
    lines = CASES["sixty lines"]
    data = render_pdf(lines, "Resume")
    assert pdf_pages(data) >= 3
    assert_pdf_matches(data, lines)


def test_the_unbroken_word_really_wraps() -> None:
    text = pdf_text(render_pdf([DocLine(kind="bullet", text=UNBROKEN)], "Resume"))
    assert UNBROKEN not in text  # broken across lines ...
    assert UNBROKEN in text.replace("\n", "").replace("• ", "")  # ... and nothing lost


def test_the_1000_character_line_wraps_onto_many_lines() -> None:
    text = pdf_text(render_pdf(CASES["1,000-character line"], "Resume"))
    assert text.count("\n") >= 8


def test_the_diagnostic_names_the_first_missing_line() -> None:
    data = render_pdf(RESUME_LINES[:5] + RESUME_LINES[6:], "Resume")
    assert first_missing_line(RESUME_LINES, pdf_text(data)) == RESUME_LINES[5].text
    with pytest.raises(AssertionError, match="Experience"):
        assert_pdf_matches(data, RESUME_LINES)


def test_every_glyph_is_in_the_bundled_regular_or_bold_face() -> None:
    with pdfplumber.open(BytesIO(render_pdf(RESUME_LINES, "Resume"))) as pdf:
        fonts = {c["fontname"].split("+")[-1] for page in pdf.pages for c in page.chars}
        bold = {c["text"] for page in pdf.pages for c in page.chars
                if c["fontname"].endswith("Bold")}  # fmt: skip
    assert fonts == {"LiberationSans", "LiberationSansBold"}
    assert "P" in bold  # the name is bold


def test_black_text_no_image_no_drawing() -> None:
    with pdfplumber.open(BytesIO(render_pdf(RESUME_LINES, "Resume"))) as pdf:
        page = pdf.pages[0]
        assert page.images == [] and page.rects == [] and page.lines == []
        colours = {tuple(c["non_stroking_color"] or (0,)) for c in page.chars}
    assert colours <= {(0,), (0, 0, 0), (0.0,), (0.0, 0.0, 0.0)}


def test_us_letter_and_the_title_in_the_metadata() -> None:
    with pdfplumber.open(BytesIO(render_pdf(RESUME_LINES, "Cover Letter"))) as pdf:
        assert (round(pdf.pages[0].width), round(pdf.pages[0].height)) == (612, 792)
        assert pdf.metadata.get("Title") == "Cover Letter"
        assert not pdf.metadata.get("Author")


def test_a_missing_character_is_refused_never_dropped(caplog: pytest.LogCaptureFixture) -> None:
    """F3: fpdf2 alone would print "Li end" and log a warning."""
    with caplog.at_level(logging.WARNING), pytest.raises(InvalidInputError) as caught:
        render_pdf([DocLine(kind="name", text="Li 李明 end")], "Resume")
    assert "U+674E" in caught.value.public_message
    assert "missing the following glyphs" not in caplog.text  # nothing was drawn


def test_a_soft_hyphen_prints_like_word_invisible() -> None:
    line = DocLine(kind="bullet", text="data­base work")
    text = pdf_text(render_pdf([line], "Resume"))
    assert "database work" in text and "-" not in text
    assert_pdf_matches(render_pdf([line], "Resume"), [line])


def test_two_identical_bullets_both_appear() -> None:
    lines = [DocLine(kind="bullet", text="Same line"), DocLine(kind="bullet", text="Same line")]
    assert pdf_text(render_pdf(lines, "Resume")).count("Same line") == 2


@settings(max_examples=25, deadline=None)
@given(contacts(), resume_items())
def test_ex2_pdf_generated_resumes_round_trip(
    contact: ContactInfo, items: list[ResumeItem]
) -> None:
    lines = resume_lines(contact, items)
    assert_pdf_matches(render_pdf(lines, "Resume"), lines)
