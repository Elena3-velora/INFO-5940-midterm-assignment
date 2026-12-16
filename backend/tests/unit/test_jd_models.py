"""Step 1: the Proposed* models and the two new API input shapes.

The field-set tests here are the structural half of PR-1. The model cannot invent
a requirement because there is nowhere in the schema to put one -- and a test
that pins the field set is what keeps that true when someone later finds it
convenient to add `requirement_text` "just for logging".
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models import AnswerInput, JDInput, RequirementEdit
from app.models.jd import (
    ProposedMatch,
    ProposedMatches,
    ProposedQuestion,
    ProposedQuestions,
    ProposedRequirements,
)

# --- PR-1: no requirement text anywhere in the schema -------------------------


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (ProposedRequirements, {"requirements"}),
        (ProposedMatch, {"requirement_number", "status", "evidence_ids"}),
        (ProposedMatches, {"matches"}),
        (ProposedQuestion, {"requirement_number", "question"}),
        (ProposedQuestions, {"questions"}),
    ],
)
def test_the_field_set_is_exactly_as_designed(model: type, expected: set[str]) -> None:
    assert set(model.model_fields) == expected


@pytest.mark.parametrize("model", [ProposedMatch, ProposedQuestion])
def test_no_proposed_model_can_carry_requirement_text(model: type) -> None:
    """The structural guarantee: the model names a number, code supplies the text.

    `ProposedRequirements` is the one exception and is not in this list -- flow 1's
    whole output IS the text, which is what the user then reviews and edits at
    step 4. Flows 2 and 3 only ever point back at that approved list.
    """
    for field in model.model_fields:
        assert field != "requirement"
        assert not field.endswith("_text")


def test_a_proposed_match_accepts_found_with_no_evidence() -> None:
    """The combination M4 exists to normalise MUST be constructible.

    If this raised, the checks could never see the most likely model error and
    would instead surface it as a 500 from a validator.
    """
    match = ProposedMatch(requirement_number=1, status="found")

    assert match.evidence_ids == []


def test_a_proposed_match_accepts_not_found_with_evidence() -> None:
    """The mirror case, likewise normalised rather than rejected."""
    match = ProposedMatch(requirement_number=1, status="not_found", evidence_ids=["exp1.b1"])

    assert match.evidence_ids == ["exp1.b1"]


def test_a_proposed_match_accepts_an_out_of_range_number() -> None:
    """M1's job, not the model's. A negative number must reach the check."""
    assert ProposedMatch(requirement_number=-3, status="not_found").requirement_number == -3


def test_an_unknown_status_is_rejected() -> None:
    """The one thing the schema DOES enforce: status is a closed set."""
    with pytest.raises(ValidationError):
        ProposedMatch(requirement_number=1, status="maybe")  # type: ignore[arg-type]


# --- RequirementEdit: R1-R3 shape, R7 cap -------------------------------------


def test_add_needs_text() -> None:
    with pytest.raises(ValidationError, match="add needs text"):
        RequirementEdit(op="add")


def test_edit_needs_an_index_and_text() -> None:
    with pytest.raises(ValidationError, match="edit needs an index and text"):
        RequirementEdit(op="edit", text="Python")
    with pytest.raises(ValidationError, match="edit needs an index and text"):
        RequirementEdit(op="edit", index=0)


def test_delete_needs_an_index() -> None:
    with pytest.raises(ValidationError, match="delete needs an index"):
        RequirementEdit(op="delete")


def test_delete_needs_no_text() -> None:
    assert RequirementEdit(op="delete", index=0).text is None


def test_a_requirement_over_300_characters_is_rejected() -> None:
    """R7 / SECURITY-05, enforced at the edge."""
    with pytest.raises(ValidationError):
        RequirementEdit(op="add", text="a" * 301)


def test_a_requirement_of_exactly_300_characters_is_accepted() -> None:
    """The boundary belongs to the user, not to the error path."""
    assert len(RequirementEdit(op="add", text="a" * 300).text or "") == 300


# --- AnswerInput: A3, A5, A6 --------------------------------------------------


def test_an_answer_needs_text() -> None:
    with pytest.raises(ValidationError, match="an answer needs text"):
        AnswerInput(outcome="answer")


def test_a_whitespace_only_answer_is_not_an_answer() -> None:
    """A3. Otherwise a stray space creates an empty ConfirmedFact."""
    with pytest.raises(ValidationError, match="an answer needs text"):
        AnswerInput(outcome="answer", answer="   \n ")


@pytest.mark.parametrize("outcome", ["no", "skip"])
def test_no_and_skip_carry_no_text(outcome: str) -> None:
    """A5."""
    with pytest.raises(ValidationError, match="only an answer carries text"):
        AnswerInput(outcome=outcome, answer="something")  # type: ignore[arg-type]


@pytest.mark.parametrize("outcome", ["no", "skip"])
def test_no_and_skip_are_valid_on_their_own(outcome: str) -> None:
    assert AnswerInput(outcome=outcome).answer is None  # type: ignore[arg-type]


def test_an_answer_over_1000_characters_is_rejected() -> None:
    """A6 / SECURITY-05."""
    with pytest.raises(ValidationError):
        AnswerInput(outcome="answer", answer="a" * 1_001)


def test_an_answer_of_exactly_1000_characters_is_accepted() -> None:
    assert len(AnswerInput(outcome="answer", answer="a" * 1_000).answer or "") == 1_000


def test_an_unknown_outcome_is_rejected() -> None:
    with pytest.raises(ValidationError):
        AnswerInput(outcome="maybe")  # type: ignore[arg-type]


# --- JDInput ------------------------------------------------------------------


def test_jd_input_carries_only_text() -> None:
    """No size cap here: validate_size() owns FR-113 in one place."""
    assert set(JDInput.model_fields) == {"text"}
