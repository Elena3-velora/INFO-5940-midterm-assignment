"""Unit 4 Step 0: the model and contract changes F1, F3, F4, F7, D-4, D-7 (domain-entities.md).

Each test pins one approved change by equality, so it fails if the change is reverted.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import BaseModel, ValidationError

from app.errors import InvalidInputError
from app.llm.prompts import SIZE_LIMITS, wrap_untrusted
from app.log import LogEvent
from app.models import (
    CoverLetter,
    CoverLetterParagraph,
    CoverLetterRequest,
    ExportContent,
    ParagraphEdit,
    ProposedLetter,
    ProposedParagraph,
    ResumeItem,
    SessionStateResponse,
    Suggestion,
)
from app.models.cover_letter import LETTER_CLOSING, LETTER_GREETING
from app.store import LETTER_FLAGGED_REASON, SessionState

text = st.text(min_size=1, max_size=60).filter(lambda s: s.strip())
ids = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789.", min_size=1, max_size=12)


def _round_trips(m: BaseModel) -> None:
    assert type(m)(**m.model_dump()) == m
    assert type(m).model_validate_json(m.model_dump_json()) == m


def _para(n: int = 1, **overrides: object) -> CoverLetterParagraph:
    fields: dict[str, object] = {"id": f"para{n}", "text": f"Paragraph {n}."}
    fields.update(overrides)
    return CoverLetterParagraph(**fields)  # type: ignore[arg-type]


def _letter(*paras: CoverLetterParagraph) -> CoverLetter:
    return CoverLetter(paragraphs=list(paras) or [_para(1), _para(2), _para(3)])


def _session() -> SessionState:
    return SessionState(session_id="s", last_touched=datetime.now(UTC))


# --- The letter model (decision 5) -------------------------------------------------


def test_greeting_and_closing_are_the_fixed_constants_and_are_serialised() -> None:
    dumped = _letter().model_dump()
    assert (dumped["greeting"], dumped["closing"]) == ("Dear Hiring Manager,", "Sincerely,")
    assert (LETTER_GREETING, LETTER_CLOSING) == ("Dear Hiring Manager,", "Sincerely,")


@pytest.mark.parametrize("count", [0, 1, 2, 5])
def test_a_letter_has_three_or_four_paragraphs(count: int) -> None:
    """CL-1."""
    with pytest.raises(ValidationError):
        CoverLetter(paragraphs=[_para(n) for n in range(1, count + 1)])


@pytest.mark.parametrize("bad", ["", "   ", "x" * 1_001])
def test_paragraph_text_is_non_empty_and_at_most_1000(bad: str) -> None:
    """CL-3."""
    with pytest.raises(ValidationError):
        _para(text=bad)


def test_the_name_is_not_stored_on_the_letter() -> None:
    """NFR-106: the name is read from ContactInfo at display and export time."""
    assert "name" not in CoverLetter.model_fields


@given(
    texts=st.lists(text, min_size=3, max_size=4),
    sources=st.lists(ids, max_size=3),
    flags=st.lists(text, max_size=2),
    edited=st.booleans(),
    company=st.none() | text,
)
def test_letter_round_trips(
    texts: list[str], sources: list[str], flags: list[str], edited: bool, company: str | None
) -> None:
    letter = CoverLetter(
        paragraphs=[
            CoverLetterParagraph(
                id=f"para{n}", text=t, source_ids=sources, flags=flags, edited=edited
            )  # fmt: skip
            for n, t in enumerate(texts, start=1)
        ],
        company=company,
    )
    _round_trips(letter)


@given(texts=st.lists(text, max_size=5), sources=st.lists(ids, max_size=3))
def test_proposed_letter_round_trips(texts: list[str], sources: list[str]) -> None:
    _round_trips(ProposedLetter(paragraphs=[ProposedParagraph(text=t, source_ids=sources)
                                            for t in texts]))  # fmt: skip


# --- Request bodies (decision 3; no unreachable messages) --------------------------


def test_company_and_role_are_capped_at_100() -> None:
    CoverLetterRequest(company="x" * 100, role_title="y" * 100)
    for field in ("company", "role_title"):
        with pytest.raises(ValidationError):
            CoverLetterRequest(**{field: "x" * 101})  # type: ignore[arg-type]


def test_a_paragraph_edit_is_capped_at_1000() -> None:
    ParagraphEdit(text="x" * 1_000)
    with pytest.raises(ValidationError):
        ParagraphEdit(text="x" * 1_001)


# --- F1: one model on the session, the response and the export ---------------------


def test_cover_letter_body_is_gone_everywhere() -> None:
    assert "cover_letter_body" not in SessionStateResponse.model_fields
    assert "cover_letter_body" not in ExportContent.model_fields
    assert not hasattr(_session(), "cover_letter_body")


def test_the_letter_survives_the_read_model() -> None:
    s = _session()
    s.cover_letter = _letter()
    assert s.to_response().cover_letter == s.cover_letter


# --- D-7: final_resume_items --------------------------------------------------------


def test_final_resume_items_carry_the_accepted_text() -> None:
    s = _session()
    s.resume_items = [
        ResumeItem(
            id="exp1.h", entry_id="exp1", kind="heading", section="experience", text="Analyst, Co"
        ),  # fmt: skip
        ResumeItem(id="exp1.b1", entry_id="exp1", section="experience", text="Old line"),
        ResumeItem(id="exp1.b2", entry_id="exp1", section="experience", text="Kept line"),
    ]
    s.suggestions = [
        Suggestion(
            id="sug1",
            original_id="exp1.b1",
            original_text="Old line",
            proposed_text="New line",
            source_ids=["exp1.b1"],
            rationale="r",
            group="jd",
            status="accepted",
        ),  # fmt: skip
    ]
    texts = [i.text for i in s.to_response().final_resume_items]
    assert texts == ["Analyst, Co", "New line", "Kept line"]
    # The original items are untouched.
    assert [i.text for i in s.to_response().resume_items][1] == "Old line"


# --- F4: discard_generated ----------------------------------------------------------


def test_discard_generated_clears_both_generated_and_stale() -> None:
    s = _session()
    s.mark_generated("cover_letter")
    s.mark_dependents_stale(changed="confirmed_fact")
    assert s.is_stale("cover_letter")
    s.discard_generated("cover_letter")
    assert not s.is_generated("cover_letter")
    assert not s.is_stale("cover_letter")
    # FR-903.2: a later change cannot mark a result that no longer exists.
    s.mark_dependents_stale(changed="confirmed_fact")
    assert not s.is_stale("cover_letter")


# --- D-4: a flagged letter blocks export --------------------------------------------


def test_a_flagged_letter_adds_the_export_reason_and_a_clean_one_does_not() -> None:
    s = _session()
    s.contact = s.contact.model_copy(update={"name": "Jordan Alvarez"})
    s.cover_letter = _letter()
    assert s.export_block_reasons() == []
    s.cover_letter = _letter(_para(1), _para(2, flags=["unsupported_number:40%"]), _para(3))
    # Unit 6 F2: the flagged letter blocks only exports that include the letter.
    assert s.export_block_reasons() == []
    assert s.letter_export_block_reasons() == [LETTER_FLAGGED_REASON]
    assert LETTER_FLAGGED_REASON == "Your cover letter has warnings to resolve."


# --- F3: two new untrusted tags, F7: three log events -------------------------------


def test_company_and_role_tags_exist_with_a_100_character_cap() -> None:
    assert (SIZE_LIMITS["company"], SIZE_LIMITS["role_title"]) == (100, 100)
    assert wrap_untrusted("company", "Acme <b>") == "<company>\nAcme &lt;b&gt;\n</company>"
    with pytest.raises(InvalidInputError):
        wrap_untrusted("role_title", "x" * 101)


def test_unit4_log_events_exist() -> None:
    assert {e.value for e in LogEvent} >= {
        "cover_letter_generated",
        "cover_letter_paragraph_edited",
        "cover_letter_discarded",
    }
