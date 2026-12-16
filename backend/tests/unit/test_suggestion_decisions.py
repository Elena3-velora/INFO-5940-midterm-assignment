"""decide_suggestion() (Unit 3 Step 4; business-rules.md section 2).

Required test 7, rules E1-E4, A1, R1, D-7, and properties P-SG-7, P-SG-8 and
P-SG-11.
"""

from __future__ import annotations

import asyncio

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.errors import InvalidInputError, StaleResultError
from app.services.suggestions import (
    MSG_EDIT_EMPTY,
    MSG_EDIT_FIRST,
    MSG_EDIT_LONG,
    MSG_FLAGGED_UNCHANGED,
    MSG_GONE,
    decide_suggestion,
    generate_suggestions,
)
from app.store import SessionState
from tests.unit.suggestion_fixtures import llm_returning, rewrite, session

CLEAN = "Cleaned survey data"
FLAGGED = "Cleaned survey data on AWS"  # unsupported_term:AWS


def _generated() -> SessionState:
    """exp1.b2 -> a clean suggestion; exp2.b1 -> a flagged one."""
    s = session()
    llm = llm_returning(rewrite("exp1.b2", CLEAN), rewrite("exp2.b1", "Tutored students on AWS"))
    asyncio.run(generate_suggestions(llm, s))
    return s


def _ids(s: SessionState) -> tuple[str, str]:
    clean, flagged = s.suggestions
    assert not clean.flags and flagged.flags == ["unsupported_term:AWS"]
    return clean.id, flagged.id


# --- Required test 7 --------------------------------------------------------------


@pytest.mark.parametrize("same", ["Tutored students on AWS", "  tutored   STUDENTS on aws  "])
def test_7_saving_flagged_text_unchanged_is_rejected(same: str) -> None:
    s = _generated()
    _, flagged = _ids(s)
    before = list(s.suggestions)
    with pytest.raises(InvalidInputError) as exc:
        decide_suggestion(s, flagged, "edit", same)
    assert exc.value.public_message == MSG_FLAGGED_UNCHANGED
    assert s.suggestions == before


def test_an_edit_with_new_text_clears_flags_and_is_the_users_words() -> None:
    s = _generated()
    _, flagged = _ids(s)
    result = decide_suggestion(s, flagged, "edit", "Tutored students in statistics, weekly")
    assert (result.status, result.flags, result.proposed_text) == (
        "edited",
        [],
        "Tutored students in statistics, weekly",
    )
    assert s.suggestions[1] == result


def test_an_edit_of_a_clean_suggestion_may_keep_its_text() -> None:
    """E4 applies to flagged text only."""
    s = _generated()
    clean, _ = _ids(s)
    assert decide_suggestion(s, clean, "edit", CLEAN).status == "edited"


# --- Accept and reject ------------------------------------------------------------


def test_a1_a_flagged_suggestion_cannot_be_accepted() -> None:
    s = _generated()
    _, flagged = _ids(s)
    with pytest.raises(InvalidInputError) as exc:
        decide_suggestion(s, flagged, "accept", None)
    assert exc.value.public_message == MSG_EDIT_FIRST
    assert s.suggestions[1].status == "pending"


def test_r1_a_flagged_suggestion_can_be_rejected() -> None:
    s = _generated()
    _, flagged = _ids(s)
    assert decide_suggestion(s, flagged, "reject", None).status == "rejected"


def test_a_decision_can_be_changed_in_every_direction() -> None:
    s = _generated()
    clean, _ = _ids(s)
    assert decide_suggestion(s, clean, "accept", None).status == "accepted"
    assert decide_suggestion(s, clean, "reject", None).status == "rejected"
    assert decide_suggestion(s, clean, "edit", "Scrubbed survey data").status == "edited"
    accepted = decide_suggestion(s, clean, "accept", None)
    assert (accepted.status, accepted.proposed_text) == ("accepted", "Scrubbed survey data")


def test_text_is_ignored_for_accept_and_reject() -> None:
    s = _generated()
    clean, _ = _ids(s)
    assert decide_suggestion(s, clean, "accept", "something else").proposed_text == CLEAN


# --- E1, E2, E3 -------------------------------------------------------------------


def test_e1_an_unknown_id_is_rejected() -> None:
    with pytest.raises(InvalidInputError) as exc:
        decide_suggestion(_generated(), "sug999", "reject", None)
    assert exc.value.public_message == MSG_GONE


def test_e1_an_id_retired_by_regeneration_is_rejected() -> None:
    s = _generated()
    clean, _ = _ids(s)
    asyncio.run(generate_suggestions(llm_returning(rewrite("exp1.b2", CLEAN)), s))
    with pytest.raises(InvalidInputError, match="no longer exists"):
        decide_suggestion(s, clean, "accept", None)


def test_e2_out_of_date_suggestions_cannot_be_decided() -> None:
    s = _generated()
    clean, _ = _ids(s)
    s.mark_dependents_stale(changed="resume")
    with pytest.raises(StaleResultError):
        decide_suggestion(s, clean, "accept", None)


@pytest.mark.parametrize(
    ("text", "message"),
    [(None, MSG_EDIT_EMPTY), ("   ", MSG_EDIT_EMPTY), ("x" * 1_001, MSG_EDIT_LONG)],
)
def test_e3_edit_text_must_be_1_to_1000_characters(text: str | None, message: str) -> None:
    s = _generated()
    clean, _ = _ids(s)
    with pytest.raises(InvalidInputError) as exc:
        decide_suggestion(s, clean, "edit", text)
    assert exc.value.public_message == message


# --- Staleness (D-7, FR-903.1) ----------------------------------------------------


def test_d7_a_decision_that_changes_nothing_marks_nothing() -> None:
    s = _generated()
    clean, _ = _ids(s)
    decide_suggestion(s, clean, "accept", None)
    s.mark_generated("cover_letter")
    decide_suggestion(s, clean, "accept", None)
    assert not s.is_stale("cover_letter")


def test_a_real_change_marks_only_the_cover_letter() -> None:
    s = _generated()
    clean, _ = _ids(s)
    s.mark_generated("cover_letter")
    decide_suggestion(s, clean, "reject", None)
    assert s.stale_flags.model_dump() == {
        "matches": False,
        "suggestions": False,
        "cover_letter": True,
    }


# --- Properties -------------------------------------------------------------------

decisions = st.lists(
    st.tuples(
        st.sampled_from([0, 1]),
        st.sampled_from(["accept", "reject", "edit"]),
        st.sampled_from([None, "", "Tutored students on AWS", "My own words", "x" * 1_001]),
    ),
    max_size=8,
)


@given(decisions)
def test_p_sg_7_8_11_hold_for_any_sequence_of_decisions(
    steps: list[tuple[int, str, str | None]],
) -> None:
    s = _generated()
    s.mark_generated("cover_letter")
    s.clear_stale("cover_letter")
    for index, decision, text in steps:
        before = s.suggestions[index]
        try:
            decide_suggestion(s, before.id, decision, text)  # type: ignore[arg-type]
        except InvalidInputError:
            assert s.suggestions[index] == before  # a refusal changes nothing
            if decision == "edit" and before.flags and text is not None and len(text) <= 1_000:
                assert (
                    text.strip() == "" or text.strip().casefold() == before.proposed_text.casefold()
                )
            continue
        after = s.suggestions[index]
        if after.status == "accepted":
            assert after.flags == []  # SI-7
        if decision == "edit":
            assert after.flags == []  # SI-8
    flags = s.stale_flags
    assert not flags.matches and not flags.suggestions  # SI-11
