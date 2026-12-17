"""Unit 6 Step 2: the export layout (rules L1-L5; invariants EX-1, EX-3, EX-12)."""

from __future__ import annotations

from collections import Counter

from hypothesis import given, settings

from app.models import ContactInfo, CoverLetter, DocLine, ResumeItem
from app.services.export_layout import (
    SECTION_ORDER,
    contact_line,
    export_preview,
    letter_lines,
    resume_lines,
)
from app.services.shared import build_final_resume_content
from tests.unit.export_fixtures import (
    CONTACT,
    ITEMS,
    LETTER_LINES,
    RESUME_LINES,
    contacts,
    item,
    letter,
    letters,
    resume_items,
    session,
)

# --- Examples ---------------------------------------------------------------------------


def test_the_sample_resume_lays_out_exactly() -> None:
    assert resume_lines(CONTACT, ITEMS) == RESUME_LINES


def test_the_sample_letter_lays_out_exactly() -> None:
    assert letter_lines(CONTACT, letter()) == LETTER_LINES


def test_other_section_prints_as_additional_and_last() -> None:
    lines = resume_lines(CONTACT, ITEMS)
    sections = [line.text for line in lines if line.kind == "section"]
    assert sections == ["Education", "Experience", "Skills", "Additional"]


def test_empty_sections_have_no_heading() -> None:
    lines = resume_lines(CONTACT, [item("sk1", "skills", "Python")])
    assert [line.text for line in lines if line.kind == "section"] == ["Skills"]


def test_skills_line_without_entry_is_plain_and_with_entry_is_a_bullet() -> None:
    items = [
        item("sk1", "skills", "Python, SQL"),
        item("e1.h", "skills", "Certifications", entry="e1", heading=True),
        item("e1.b1", "skills", "Tableau Desktop Specialist", entry="e1"),
    ]
    assert resume_lines(ContactInfo(name="A"), items)[1:] == [
        DocLine(kind="section", text="Skills"),
        DocLine(kind="line", text="Python, SQL"),
        DocLine(kind="entry", text="Certifications"),
        DocLine(kind="bullet", text="Tableau Desktop Specialist"),
    ]


def test_entry_less_bullet_outside_skills_is_a_bullet() -> None:
    lines = resume_lines(ContactInfo(name="A"), [item("x1", "experience", "Volunteer tutor")])
    assert lines[-1] == DocLine(kind="bullet", text="Volunteer tutor")


def test_contact_line_order_and_skipping() -> None:
    assert contact_line(CONTACT) == (
        "priya.natarajan@example.com | (315) 555-0187 | Syracuse, NY"
        " | linkedin.com/in/priya-example"
    )
    assert contact_line(ContactInfo(name="A", phone=" 555 ", links=["", "gh.io/a"])) == (
        "555 | gh.io/a"
    )


def test_no_contact_line_when_nothing_is_set() -> None:
    assert contact_line(ContactInfo(name="A", email="  ")) is None
    assert resume_lines(ContactInfo(name="A"), []) == [DocLine(kind="name", text="A")]


def test_an_empty_name_prints_no_name_line_and_no_placeholder() -> None:
    lines = letter_lines(ContactInfo(name=" "), letter())
    assert lines[0] == DocLine(kind="line", text="Dear Hiring Manager,")
    assert lines[-1] == DocLine(kind="line", text="Sincerely,")


def test_the_letter_has_no_date_address_or_placeholder() -> None:
    texts = [line.text for line in letter_lines(CONTACT, letter())]
    assert not any("[" in t or "202" in t for t in texts)


def test_the_resume_uses_the_final_text_of_an_accepted_suggestion() -> None:
    from app.models import Suggestion

    s = session()
    s.suggestions = [Suggestion(
        id="sug1", original_id="exp1.b1", original_text=ITEMS[3].text,
        proposed_text="Wrote SQL queries for weekly applicant reports", source_ids=["exp1.b1"],
        rationale="r", group="wording", status="accepted")]  # fmt: skip
    texts = [line.text for line in s.to_response().export_preview.resume]
    assert "Wrote SQL queries for weekly applicant reports" in texts
    assert ITEMS[3].text not in texts


# --- Properties -------------------------------------------------------------------------

ORDER = [section for section, _ in SECTION_ORDER]
TITLE = dict(SECTION_ORDER)


@given(contacts(), resume_items())
def test_ex1_every_item_once_in_section_then_document_order(
    contact: ContactInfo, items: list[ResumeItem]
) -> None:
    """EX-1. The expected body is built independently: sort by (section rank, index)."""
    lines = resume_lines(contact, items)
    body = lines[(1 if contact.has_name else 0) + (contact_line(contact) is not None) :]
    ranked = sorted(enumerate(items), key=lambda p: (ORDER.index(p[1].section), p[0]))
    expected: list[str] = []
    seen: list[str] = []
    for _, it in ranked:
        if it.section not in seen:
            seen.append(it.section)
            expected.append(f"section:{TITLE[it.section]}")
        expected.append(f"item:{it.text}")
    got = [f"section:{line.text}" if line.kind == "section" else f"item:{line.text}"
           for line in body]  # fmt: skip
    assert got == expected
    item_texts = [line.text for line in body if line.kind != "section"]
    assert Counter(item_texts) == Counter(it.text for it in items)


@given(contacts(), letters())
def test_ex3_a_letter_is_header_greeting_paragraphs_closing_name(
    contact: ContactInfo, cover: CoverLetter
) -> None:
    contact = contact.model_copy(update={"name": contact.name or "A"})
    lines = letter_lines(contact, cover)
    header = [DocLine(kind="name", text=contact.name.strip())]
    if (c := contact_line(contact)) is not None:
        header.append(DocLine(kind="contact", text=c))
    assert lines == [
        *header,
        DocLine(kind="line", text="Dear Hiring Manager,"),
        *[DocLine(kind="paragraph", text=p.text) for p in cover.paragraphs],
        DocLine(kind="line", text="Sincerely,"),
        DocLine(kind="line", text=contact.name.strip()),
    ]


@settings(max_examples=50)
@given(contacts(), resume_items(), letters())
def test_ex12_the_response_preview_is_the_layout(
    contact: ContactInfo, items: list[ResumeItem], cover: CoverLetter
) -> None:
    s = session()
    s.contact, s.resume_items, s.cover_letter = contact, items, cover
    preview = s.to_response().export_preview
    assert preview == export_preview(contact, build_final_resume_content(s), cover)
    assert preview.resume == resume_lines(contact, items)
    assert preview.cover_letter == letter_lines(contact, cover)


def test_no_letter_means_no_letter_preview() -> None:
    assert session().to_response().export_preview.cover_letter is None
