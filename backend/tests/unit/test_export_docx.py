"""Unit 6 Step 4: the DOCX renderer, read back (rules L6-L8; EX-2, EX-4)."""

from __future__ import annotations

from io import BytesIO

import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches
from hypothesis import given, settings

from app.errors import InvalidInputError
from app.models import ContactInfo, DocLine, ResumeItem
from app.services.export_layout import resume_lines
from app.services.export_render import BOLD_KINDS, render_docx
from tests.unit.export_fixtures import (
    LETTER_LINES,
    RESUME_LINES,
    contacts,
    item,
    resume_items,
)
from tests.unit.export_readback import assert_docx_matches, docx_paragraphs

LONG_LINE = ("Analysed weekly applicant numbers across twelve programmes and " * 20)[:1000]
UNBROKEN = "https://example.com/" + "x" * 100  # 120 characters, no space
SPECIAL = "José Ñúñez — “quoted” ‘single’ – dash … çüøŁő and a non-breaking space"


def sixty_line_resume() -> list[DocLine]:
    items: list[ResumeItem] = []
    for e in range(12):
        items.append(item(f"e{e}.h", "experience", f"Role {e}, Example Org {e}", entry=f"e{e}",
                          heading=True))  # fmt: skip
        items += [item(f"e{e}.b{b}", "experience", f"Bullet {e}.{b}: " + "did the work " * 9,
                       entry=f"e{e}") for b in range(4)]  # fmt: skip
    return resume_lines(ContactInfo(name="Priya Natarajan"), items)


CASES = {
    "sample resume": RESUME_LINES,
    "sample letter": LETTER_LINES,
    "sixty lines": sixty_line_resume(),
    "1,000-character line": [DocLine(kind="name", text="A"),
                             DocLine(kind="bullet", text=LONG_LINE)],
    "unbroken word": [DocLine(kind="name", text="A"), DocLine(kind="bullet", text=UNBROKEN)],
    "special characters": [DocLine(kind="name", text="José Ñúñez"),
                           DocLine(kind="bullet", text=SPECIAL)],
}  # fmt: skip


@pytest.mark.parametrize("lines", CASES.values(), ids=CASES.keys())
def test_paragraphs_equal_the_lines_one_to_one(lines: list[DocLine]) -> None:
    assert_docx_matches(render_docx(lines, "Resume"), lines)


def test_the_long_case_really_has_sixty_two_lines() -> None:
    assert len(CASES["sixty lines"]) == 1 + 12 + 1 + 48  # name, section, entries, bullets


def test_bold_exactly_on_name_section_and_entry() -> None:
    document = Document(BytesIO(render_docx(RESUME_LINES, "Resume")))
    for paragraph, line in zip(document.paragraphs, RESUME_LINES, strict=True):
        assert [run.bold for run in paragraph.runs] == [line.kind in BOLD_KINDS], line


def test_every_run_names_liberation_sans_for_every_script_and_no_theme_font() -> None:
    document = Document(BytesIO(render_docx(LETTER_LINES + RESUME_LINES, "Resume")))
    for paragraph in document.paragraphs:
        for run in paragraph.runs:
            fonts = run._element.rPr.find(qn("w:rFonts"))
            assert {k: fonts.get(qn(k)) for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs")} == {
                k: "Liberation Sans" for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs")
            }
            assert not any(a.endswith("Theme") or a.endswith("theme") for a in fonts.attrib)


def test_no_colour_table_image_or_second_section() -> None:
    data = render_docx(RESUME_LINES, "Resume")
    document = Document(BytesIO(data))
    assert document.tables == []
    assert len(document.inline_shapes) == 0
    assert len(document.sections) == 1
    body = document.element.body.xml
    assert "w:color" not in body and "w:drawing" not in body and "w:tbl" not in body
    cols = document.sections[0]._sectPr.find(qn("w:cols"))
    assert cols is None or cols.get(qn("w:num")) in (None, "1")


def test_page_is_us_letter_with_three_quarter_inch_margins() -> None:
    section = Document(BytesIO(render_docx(RESUME_LINES, "Resume"))).sections[0]
    assert (section.page_width, section.page_height) == (Inches(8.5), Inches(11))
    margins = (section.left_margin, section.right_margin, section.top_margin, section.bottom_margin)
    assert margins == (Inches(0.75),) * 4


def test_bullets_use_the_bullet_character_and_no_list_style() -> None:
    document = Document(BytesIO(render_docx(RESUME_LINES, "Resume")))
    bullets = [p for p, line in zip(document.paragraphs, RESUME_LINES, strict=True)
               if line.kind == "bullet"]  # fmt: skip
    assert bullets and all(p.text.startswith("•\t") for p in bullets)
    assert all(p.style.name == "Normal" for p in document.paragraphs)
    assert "w:numPr" not in document.element.body.xml


def test_metadata_has_the_title_and_no_python_docx_author() -> None:
    props = Document(BytesIO(render_docx(RESUME_LINES, "Cover Letter"))).core_properties
    assert (props.title, props.author, props.comments, props.last_modified_by) == (
        "Cover Letter", "", "", "")  # fmt: skip


def test_a_control_character_is_refused_not_a_500() -> None:
    with pytest.raises(InvalidInputError):
        render_docx([DocLine(kind="bullet", text="a\x0cb")], "Resume")


def test_two_identical_bullets_both_appear() -> None:
    lines = [DocLine(kind="bullet", text="Same"), DocLine(kind="bullet", text="Same")]
    assert docx_paragraphs(render_docx(lines, "Resume")) == ["Same", "Same"]


@settings(max_examples=40, deadline=None)
@given(contacts(), resume_items())
def test_ex2_docx_generated_resumes_round_trip(
    contact: ContactInfo, items: list[ResumeItem]
) -> None:
    lines = resume_lines(contact, items)
    assert_docx_matches(render_docx(lines, "Resume"), lines)
