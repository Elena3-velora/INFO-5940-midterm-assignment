"""Shared service tests (FR-132, FR-320, FR-601-604, FR-803, NFR-106)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.models import ResumeItem, StyleChoice, Suggestion
from app.services.shared import (
    build_final_resume_content,
    create_confirmed_fact,
    extract_contact_block,
    get_style_context,
)
from app.store import SessionState

RESUME = """A Student
astudent@cornell.edu | (607) 555-0142
Ithaca, NY
linkedin.com/in/astudent

EXPERIENCE
Data Analyst, Acme Corp
Helped migrate 12 dashboards
"""


def _session(**kwargs: object) -> SessionState:
    return SessionState(
        session_id="s1",
        last_touched=datetime(2026, 12, 16, tzinfo=UTC),
        **kwargs,  # type: ignore[arg-type]
    )


# --- FR-320 / FR-330: confirmed facts ---------------------------------------


@given(answer=st.text(max_size=200))
def test_answer_is_stored_byte_identically(answer: str) -> None:
    """P-SH-6. A confirmed fact's whole value is that it is the user's own words."""
    fact = create_confirmed_fact(_session(), question="Were you the lead?", answer=answer)
    assert fact.answer == answer


def test_answer_is_not_stripped_or_normalised() -> None:
    answer = "  I led it, yes.  \n"
    assert create_confirmed_fact(_session(), question="q", answer=answer).answer == answer


def test_question_is_recorded_with_the_answer() -> None:
    fact = create_confirmed_fact(_session(), question="Were you the lead?", answer="Yes")
    assert fact.question == "Were you the lead?"


def test_fact_is_appended_to_the_session() -> None:
    """Reported defect: the fact was built and returned but never stored.

    An unstored fact is not a live source id, so every suggestion citing it
    would have failed verification against live_ids().
    """
    session = _session()
    fact = create_confirmed_fact(session, question="Were you the lead?", answer="Yes")
    assert session.facts == [fact]
    assert fact.id in session.live_ids()


def test_each_fact_gets_its_own_id() -> None:
    session = _session()
    first = create_confirmed_fact(session, question="q1", answer="a1")
    second = create_confirmed_fact(session, question="q2", answer="a2")
    assert first.id != second.id
    assert [f.id for f in session.facts] == [first.id, second.id]


def test_creating_a_fact_marks_the_cover_letter_stale() -> None:
    """FR-903.1. Reported defect: mark_dependents_stale() was never called."""
    session = _session()
    session.mark_generated("cover_letter")
    create_confirmed_fact(session, question="q", answer="a")
    assert session.is_stale("cover_letter") is True


def test_creating_a_fact_does_not_mark_matches_or_suggestions() -> None:
    """A new fact invalidates the letter only (FR-903.1), not the whole pipeline."""
    session = _session()
    for flag in ("matches", "suggestions", "cover_letter"):
        session.mark_generated(flag)
    create_confirmed_fact(session, question="q", answer="a")
    assert session.is_stale("matches") is False
    assert session.is_stale("suggestions") is False
    assert session.is_stale("cover_letter") is True


def test_a_fact_never_marks_a_result_that_does_not_exist() -> None:
    """FR-903.2: only generated results are marked."""
    session = _session()
    create_confirmed_fact(session, question="q", answer="a")
    assert session.is_stale("cover_letter") is False


# --- FR-132: contact extraction --------------------------------------------


def test_extracts_every_field_from_a_typical_header() -> None:
    contact, _ = extract_contact_block(RESUME)
    assert contact.name == "A Student"
    assert contact.email == "astudent@cornell.edu"
    assert contact.phone is not None and "555-0142" in contact.phone
    assert contact.location == "Ithaca, NY"
    assert any("linkedin.com" in link for link in contact.links)


def test_consumed_lines_are_removed_from_the_remaining_text() -> None:
    """P-SH-1 / V-1: the contact block must not reach the LLM."""
    contact, remaining = extract_contact_block(RESUME)
    assert contact.email is not None
    assert contact.email not in remaining
    assert "A Student" not in remaining
    assert "Ithaca, NY" not in remaining
    assert "linkedin.com" not in remaining


def test_resume_body_survives_extraction() -> None:
    _, remaining = extract_contact_block(RESUME)
    assert "Helped migrate 12 dashboards" in remaining
    assert "EXPERIENCE" in remaining


def test_a_resume_with_no_contact_block_yields_empty_contact() -> None:
    """CORRECTED 2026-12-16: this used to assert has_name is True.

    The old scan took "EXPERIENCE" as the name and deleted the line. A resume
    whose first line is a section heading has no contact block, so the right
    answer is an empty ContactInfo and an untouched body (FR-133 then asks).
    """
    body = "EXPERIENCE\nData Analyst, Acme Corp\nHelped migrate 12 dashboards"
    contact, remaining = extract_contact_block(body)
    assert contact.email is None and contact.phone is None
    assert contact.has_name is False
    assert "EXPERIENCE" in remaining
    assert "Helped migrate 12 dashboards" in remaining


def test_empty_input_is_safe() -> None:
    contact, remaining = extract_contact_block("")
    assert contact == type(contact)() or contact.name == ""
    assert remaining == ""


@given(text=st.text(max_size=400))
def test_extraction_never_raises_and_never_grows_the_text(text: str) -> None:
    """P-SH-2."""
    contact, remaining = extract_contact_block(text)
    assert len(remaining) <= len(text)
    assert isinstance(contact.links, list)


def test_scan_is_confined_to_the_first_ten_nonempty_lines() -> None:
    """An email deep in the body is not a contact field."""
    body = "\n".join(["Line"] * 12) + "\nburied@example.com"
    contact, remaining = extract_contact_block(body)
    assert contact.email is None
    assert "buried@example.com" in remaining


def test_a_linkedin_path_is_not_read_as_a_phone_number() -> None:
    contact, _ = extract_contact_block("A Student\nlinkedin.com/in/astudent-12345678")
    assert contact.phone is None
    assert contact.links


def test_name_is_never_a_line_containing_digits() -> None:
    contact, _ = extract_contact_block("607 555 0142\nA Student\nx@y.com")
    assert contact.name == "A Student"


# --- FR-412 / FR-803: final resume content ----------------------------------


def _items() -> list[ResumeItem]:
    return [
        ResumeItem(id="exp1.h", entry_id="exp1", kind="heading", section="experience", text="Acme"),
        ResumeItem(id="exp1.b1", entry_id="exp1", section="experience", text="First bullet"),
        ResumeItem(id="exp1.b2", entry_id="exp1", section="experience", text="Second bullet"),
    ]


def _with_suggestion(status: str, proposed: str = "Rewritten bullet") -> SessionState:
    session = _session()
    session.resume_items = _items()
    session.suggestions = [
        Suggestion(
            id="sg1",
            original_id="exp1.b1",
            original_text="First bullet",
            proposed_text=proposed,
            source_ids=["exp1.b1"],
            rationale="tightens the phrasing",
            status=status,  # type: ignore[arg-type]
        )
    ]
    return session


def test_items_are_returned_in_original_parsed_order() -> None:
    """P-SH-3. NOT accepted-bullet order - reordering was cut 2026-12-16."""
    session = _session()
    session.resume_items = _items()
    result = build_final_resume_content(session)
    assert [i.id for i in result] == ["exp1.h", "exp1.b1", "exp1.b2"]


def test_build_returns_one_entry_per_item() -> None:
    session = _session()
    session.resume_items = _items()
    assert len(build_final_resume_content(session)) == len(session.resume_items)


def test_build_does_not_mutate_its_input() -> None:
    session = _session()
    session.resume_items = _items()
    build_final_resume_content(session).clear()
    assert len(session.resume_items) == 3


@pytest.mark.parametrize("status", ["accepted", "edited"])
def test_accepted_and_edited_use_the_proposed_text(status: str) -> None:
    """Reported defect: the function returned items unchanged, so accepting a
    suggestion changed nothing in the export or the cover letter."""
    session = _with_suggestion(status)
    texts = {i.id: i.text for i in build_final_resume_content(session)}
    assert texts["exp1.b1"] == "Rewritten bullet"


@pytest.mark.parametrize("status", ["rejected", "pending"])
def test_rejected_and_pending_keep_the_original_text(status: str) -> None:
    """FR-412."""
    session = _with_suggestion(status)
    texts = {i.id: i.text for i in build_final_resume_content(session)}
    assert texts["exp1.b1"] == "First bullet"


def test_an_item_with_no_suggestion_keeps_its_text() -> None:
    session = _with_suggestion("accepted")
    texts = {i.id: i.text for i in build_final_resume_content(session)}
    assert texts["exp1.b2"] == "Second bullet"


def test_a_heading_is_never_rewritten() -> None:
    session = _with_suggestion("accepted")
    session.suggestions[0] = session.suggestions[0].model_copy(update={"original_id": "exp1.h"})
    texts = {i.id: i.text for i in build_final_resume_content(session)}
    assert texts["exp1.h"] == "Acme"


def test_the_latest_decision_on_a_bullet_wins() -> None:
    session = _with_suggestion("accepted")
    session.suggestions.append(
        session.suggestions[0].model_copy(update={"id": "sg2", "status": "rejected"})
    )
    texts = {i.id: i.text for i in build_final_resume_content(session)}
    assert texts["exp1.b1"] == "First bullet"


def test_the_source_items_are_not_mutated() -> None:
    """model_copy, not assignment: session.resume_items is the parsed original."""
    session = _with_suggestion("accepted")
    build_final_resume_content(session)
    assert session.resume_items[1].text == "First bullet"


# --- FR-601-604: style context ----------------------------------------------


def test_sample_returned_only_for_keep_my_voice() -> None:
    """P-SH-5 / V-7."""
    session = _session()
    session.writing_sample = "a paragraph the user pasted"

    session.style = StyleChoice.keep_my_voice
    assert get_style_context(session) == (StyleChoice.keep_my_voice, "a paragraph the user pasted")

    for style in (StyleChoice.natural, StyleChoice.professional):
        session.style = style
        assert get_style_context(session) == (style, None)


def test_no_style_defaults_to_natural() -> None:
    session = _session()
    assert get_style_context(session) == (StyleChoice.natural, None)


def test_keep_my_voice_with_no_sample_returns_none() -> None:
    session = _session()
    session.style = StyleChoice.keep_my_voice
    assert get_style_context(session) == (StyleChoice.keep_my_voice, None)


@pytest.mark.parametrize("style", list(StyleChoice))
def test_style_context_shape_is_stable(style: StyleChoice) -> None:
    """Units 3 and 4 both depend on this shape."""
    session = _session()
    session.style = style
    session.writing_sample = "sample"
    returned_style, sample = get_style_context(session)
    assert returned_style is style
    assert (sample is not None) == (style is StyleChoice.keep_my_voice)
