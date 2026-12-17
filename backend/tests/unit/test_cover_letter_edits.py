"""edit_letter_paragraph and discard_cover_letter (Unit 4 Step 4; business-rules.md 4 and 6)."""

from __future__ import annotations

import asyncio

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.errors import InvalidInputError, StaleResultError
from app.models import ProposedLetter
from app.services.cover_letter import (
    MSG_FLAGGED_UNCHANGED,
    MSG_LETTER_STALE,
    MSG_PARAGRAPH_EMPTY,
    MSG_PARAGRAPH_GONE,
    discard_cover_letter,
    draft_cover_letter,
    edit_letter_paragraph,
)
from app.store import SessionState
from tests.unit.letter_fixtures import CLOSING, OPENING, SKILLS, llm_returning, para, session

FLAGGED_TEXT = "I led 12 analysts in AWS."


def _with_letter() -> SessionState:
    """para1 clean, para2 flagged, para3 clean."""
    s = session()
    letter = ProposedLetter(
        paragraphs=[para(OPENING), para(FLAGGED_TEXT, "sk1"), para(SKILLS, "sk1"), para(CLOSING)]
    )
    asyncio.run(draft_cover_letter(llm_returning(letter), s, None, None))
    assert s.cover_letter is not None and s.cover_letter.paragraphs[1].flags
    return s


def _refused(s: SessionState, pid: str, text: str) -> str:
    before = s.cover_letter
    with pytest.raises((InvalidInputError, StaleResultError)) as exc:
        edit_letter_paragraph(s, pid, text)
    assert s.cover_letter == before  # a refusal changes nothing
    return exc.value.public_message


# --- E1 to E5 ------------------------------------------------------------------------


def test_e1_unknown_paragraph_and_no_letter() -> None:
    assert _refused(_with_letter(), "para99", "x") == MSG_PARAGRAPH_GONE
    s = session()
    with pytest.raises(InvalidInputError) as exc:
        edit_letter_paragraph(s, "para1", "x")
    assert exc.value.public_message == MSG_PARAGRAPH_GONE
    assert MSG_PARAGRAPH_GONE == "That paragraph no longer exists. Please reload."


def test_e2_an_out_of_date_letter_cannot_be_edited() -> None:
    s = _with_letter()
    s.mark_dependents_stale(changed="suggestion_decision")
    assert _refused(s, "para1", "New words.") == MSG_LETTER_STALE
    assert MSG_LETTER_STALE == "Your letter is out of date. Please regenerate it first."


@pytest.mark.parametrize("text", ["", "   ", "\n"])
def test_e3_empty_text_is_refused(text: str) -> None:
    assert _refused(_with_letter(), "para1", text) == MSG_PARAGRAPH_EMPTY
    assert MSG_PARAGRAPH_EMPTY == "Please type your version of this paragraph."


@pytest.mark.parametrize(
    "same", [FLAGGED_TEXT, f"  {FLAGGED_TEXT.upper()}  ", "I led 12  analysts in AWS."]
)
def test_e4_flagged_text_saved_unchanged_is_refused(same: str) -> None:
    assert _refused(_with_letter(), "para2", same) == MSG_FLAGGED_UNCHANGED
    assert MSG_FLAGGED_UNCHANGED == "Please change the flagged part, or regenerate the letter."


def test_e5_an_edit_replaces_text_clears_flags_and_keeps_sources() -> None:
    s = _with_letter()
    assert s.cover_letter is not None
    before = s.cover_letter.paragraphs[1]
    after = edit_letter_paragraph(s, "para2", "  I helped a team of analysts.  ")
    assert after == before.model_copy(
        update={"text": "I helped a team of analysts.", "flags": [], "edited": True}
    )
    assert s.cover_letter.paragraphs[1] == after


def test_an_unflagged_paragraph_may_be_saved_unchanged() -> None:
    s = _with_letter()
    after = edit_letter_paragraph(s, "para1", OPENING)
    assert (after.text, after.edited, after.flags) == (OPENING, True, [])


def test_an_edit_marks_nothing_stale_and_changes_no_other_paragraph() -> None:
    """CL-7."""
    s = _with_letter()
    assert s.cover_letter is not None
    others = [p for p in s.cover_letter.paragraphs if p.id != "para2"]
    stale = s.stale_flags
    edit_letter_paragraph(s, "para2", "I helped a team of analysts.")
    assert [p for p in s.cover_letter.paragraphs if p.id != "para2"] == others
    assert s.stale_flags == stale


@given(text=st.text(min_size=1, max_size=200).filter(lambda t: t.strip()))
def test_any_accepted_edit_leaves_no_flags(text: str) -> None:
    """CL-4."""
    s = _with_letter()
    try:
        after = edit_letter_paragraph(s, "para2", text)
    except InvalidInputError:
        return  # E4: the same text
    assert after.flags == [] and after.edited


# --- Remove (D-5) ----------------------------------------------------------------------


def test_remove_retires_ids_and_leaves_nothing_generated_or_stale() -> None:
    s = _with_letter()
    assert s.cover_letter is not None
    ids = {p.id for p in s.cover_letter.paragraphs}
    s.mark_dependents_stale(changed="confirmed_fact")  # remove works while stale
    discard_cover_letter(s)
    assert s.cover_letter is None
    assert ids <= s.retired_ids
    assert not s.is_generated("cover_letter") and not s.is_stale("cover_letter")
    assert s.to_response().export_block_reasons == []
    assert s.to_response().letter_export_block_reasons == []


def test_remove_with_no_letter_changes_nothing() -> None:
    s = session()
    stale, retired = s.stale_flags, set(s.retired_ids)
    discard_cover_letter(s)
    assert (s.cover_letter, s.stale_flags, s.retired_ids) == (None, stale, retired)


def test_after_remove_a_new_letter_uses_new_ids() -> None:
    """CL-5."""
    s = _with_letter()
    discard_cover_letter(s)
    letter = ProposedLetter(paragraphs=[para(OPENING), para(SKILLS, "sk1"), para(CLOSING)])
    new = asyncio.run(draft_cover_letter(llm_returning(letter), s, None, None))
    assert not ({p.id for p in new.paragraphs} & s.retired_ids)
