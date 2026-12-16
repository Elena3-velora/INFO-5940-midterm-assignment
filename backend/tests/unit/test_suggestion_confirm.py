"""confirm_flagged_suggestion_fact() (Unit 3 Step 5; business-rules.md section 3).

Required tests 8, 9 and 17, a plain "yes", rules C0-C2, and property P-SG-9.
"""

from __future__ import annotations

import asyncio
import inspect

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.errors import InvalidInputError, StaleResultError
from app.services.suggestions import (
    MSG_ANSWER_EMPTY,
    MSG_ANSWER_LONG,
    MSG_GONE,
    MSG_NOTHING_TO_CONFIRM,
    confirm_flagged_suggestion_fact,
    decide_suggestion,
    generate_suggestions,
)
from app.store import SessionState
from tests.unit.suggestion_fixtures import llm_returning, rewrite, session


def _generated() -> SessionState:
    """Two flagged suggestions (AWS, and 75%) and one clean one."""
    s = session()
    llm = llm_returning(
        rewrite("exp1.b2", "Cleaned survey data on AWS"),
        rewrite("exp2.b1", "Tutored 75% of students in statistics"),
        rewrite("sk1", "Python, SQL and Tableau"),
    )
    asyncio.run(generate_suggestions(llm, s))
    aws, number, clean = s.suggestions
    assert aws.flags == ["unsupported_term:AWS"]
    assert number.flags == ["unsupported_number:75%"]
    assert clean.flags == []
    return s


def test_8_confirm_rechecks_only_its_suggestion() -> None:
    s = _generated()
    s.suggestions[1] = s.suggestions[1].model_copy(update={"status": "rejected"})
    untouched = s.suggestions[1:]
    confirm_flagged_suggestion_fact(s, s.suggestions[0].id, "I used AWS S3 at the internship")
    assert s.suggestions[1:] == untouched


def test_9_a_fact_naming_the_term_clears_the_flag_and_allows_accept() -> None:
    """FR-432: acceptable without an edit once the re-check is clean."""
    s = _generated()
    target = s.suggestions[0].id
    result = confirm_flagged_suggestion_fact(s, target, "I stored the survey data on AWS")
    fact = s.facts[-1]
    assert result.flags == []
    assert result.source_ids[-1] == fact.id  # FR-332
    assert result.status == "pending"
    assert decide_suggestion(s, target, "accept", None).status == "accepted"


def test_17_a_facts_question_is_not_a_source() -> None:
    """The question repeats the proposed text; only the answer may support it."""
    s = _generated()
    result = confirm_flagged_suggestion_fact(s, s.suggestions[0].id, "It was a cloud tool")
    assert "AWS" in s.facts[-1].question
    assert result.flags == ["unsupported_term:AWS"]


@pytest.mark.parametrize("answer", ["yes", "Yes, this is true."])
def test_a_plain_yes_cannot_clear_a_flag(answer: str) -> None:
    s = _generated()
    for index in (0, 1):
        before = s.suggestions[index].flags
        assert confirm_flagged_suggestion_fact(s, s.suggestions[index].id, answer).flags == before


def test_a_fact_with_the_number_clears_a_number_flag() -> None:
    s = _generated()
    result = confirm_flagged_suggestion_fact(s, s.suggestions[1].id, "About 75% of my students")
    assert result.flags == []


def test_the_answer_is_stored_verbatim_with_a_code_written_question() -> None:
    s = _generated()
    target = s.suggestions[0]
    confirm_flagged_suggestion_fact(s, target.id, "  I used AWS  ")
    fact = s.facts[-1]
    assert fact.answer == "  I used AWS  "
    assert fact.question == f"Is this true? {target.proposed_text}"
    assert fact.requirement is None


def test_confirm_marks_only_the_cover_letter() -> None:
    s = _generated()
    s.mark_generated("cover_letter")
    confirm_flagged_suggestion_fact(s, s.suggestions[0].id, "I used AWS")
    assert s.stale_flags.model_dump() == {
        "matches": False,
        "suggestions": False,
        "cover_letter": True,
    }


def test_confirm_is_synchronous_and_takes_no_llm() -> None:
    """F5."""
    assert not inspect.iscoroutinefunction(confirm_flagged_suggestion_fact)
    assert "llm" not in inspect.signature(confirm_flagged_suggestion_fact).parameters


# --- C0 to C2: a refusal changes nothing ------------------------------------------


@pytest.mark.parametrize(
    ("pick", "answer", "message"),
    [
        (2, "I used it", MSG_NOTHING_TO_CONFIRM),
        (0, "   ", MSG_ANSWER_EMPTY),
        (0, "x" * 1_001, MSG_ANSWER_LONG),
    ],
)
def test_c1_c2_refusals_create_no_fact(pick: int, answer: str, message: str) -> None:
    s = _generated()
    before = (list(s.facts), list(s.suggestions))
    with pytest.raises(InvalidInputError) as exc:
        confirm_flagged_suggestion_fact(s, s.suggestions[pick].id, answer)
    assert exc.value.public_message == message
    assert (s.facts, s.suggestions) == before


def test_c0_unknown_id() -> None:
    s = _generated()
    with pytest.raises(InvalidInputError) as exc:
        confirm_flagged_suggestion_fact(s, "sug999", "I used AWS")
    assert exc.value.public_message == MSG_GONE
    assert len(s.facts) == 1


def test_c0_out_of_date_suggestions() -> None:
    s = _generated()
    s.mark_dependents_stale(changed="resume")
    with pytest.raises(StaleResultError):
        confirm_flagged_suggestion_fact(s, s.suggestions[0].id, "I used AWS")
    assert len(s.facts) == 1


# --- P-SG-9 ------------------------------------------------------------------------


@given(st.sampled_from([0, 1]), st.sampled_from(["yes", "I used AWS", "75% of them", "no idea"]))
def test_p_sg_9_confirm_changes_only_its_suggestion(index: int, answer: str) -> None:
    s = _generated()
    others = [x for n, x in enumerate(s.suggestions) if n != index]
    target = s.suggestions[index]
    result = confirm_flagged_suggestion_fact(s, target.id, answer)
    assert [x for n, x in enumerate(s.suggestions) if n != index] == others
    assert result.status == target.status
    assert result.source_ids == [*target.source_ids, s.facts[-1].id]
    assert set(result.flags) <= set(target.flags)  # a new source never adds a flag
