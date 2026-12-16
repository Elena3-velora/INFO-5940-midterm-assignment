"""Unit 3 Step 0: the model and contract changes F3, F4 and F6 (domain-entities.md).

Each test pins one approved change, by equality, so it fails if the change is
reverted.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import BaseModel, ValidationError

from app.log import LogEvent
from app.models import (
    ProposedRewrite,
    ProposedRewrites,
    SessionStateResponse,
    Suggestion,
    SuggestionDecision,
)
from app.store import SessionState

text = st.text(min_size=1, max_size=40).filter(lambda s: s.strip())
ids = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789.", min_size=1, max_size=12)


def _round_trips(m: BaseModel) -> None:
    assert type(m)(**m.model_dump()) == m
    assert type(m).model_validate_json(m.model_dump_json()) == m


def _suggestion(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "sug1",
        "original_id": "exp1.b1",
        "original_text": "old",
        "proposed_text": "new",
        "source_ids": ["exp1.b1"],
        "rationale": "clearer",
        "group": "jd",
    }
    base.update(overrides)
    return base


# --- F4: Suggestion.group ------------------------------------------------------


def test_group_is_required() -> None:
    """No default: a forgotten group must fail loudly, not land in one bucket."""
    fields = _suggestion()
    del fields["group"]
    with pytest.raises(ValidationError, match="group"):
        Suggestion(**fields)  # type: ignore[arg-type]


def test_group_accepts_only_its_two_values() -> None:
    assert Suggestion(**_suggestion(group="wording")).group == "wording"  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Suggestion(**_suggestion(group="other"))  # type: ignore[arg-type]


@pytest.mark.parametrize("blank", ["", "   ", "\n\t"])
def test_proposed_text_may_not_be_blank(blank: str) -> None:
    """SG-6: accepting a blank rewrite would erase the user's line."""
    with pytest.raises(ValidationError, match="SG-6"):
        Suggestion(**_suggestion(proposed_text=blank))  # type: ignore[arg-type]


# --- The LLM output schema and the decision body (PBT-02) ----------------------


@st.composite
def proposed_rewrites(draw: st.DrawFn) -> ProposedRewrites:
    rewrites = draw(
        st.lists(
            st.builds(
                ProposedRewrite,
                bullet_id=ids,
                proposed_text=text,
                source_ids=st.lists(ids, max_size=3),
                reason=text,
            ),
            max_size=4,
        )
    )
    return ProposedRewrites(rewrites=rewrites)


@given(proposed_rewrites())
def test_proposed_rewrites_round_trip(batch: ProposedRewrites) -> None:
    _round_trips(batch)


@given(
    st.builds(
        SuggestionDecision,
        decision=st.sampled_from(["accept", "reject", "edit"]),
        text=st.one_of(st.none(), text),
    )
)
def test_suggestion_decision_round_trips(body: SuggestionDecision) -> None:
    _round_trips(body)


def test_model_cannot_set_id_status_flags_or_group() -> None:
    """The reason ProposedRewrite is a separate type."""
    assert set(ProposedRewrite.model_fields) == {
        "bullet_id",
        "proposed_text",
        "source_ids",
        "reason",
    }


def test_edit_text_is_capped_at_1000() -> None:
    SuggestionDecision(decision="edit", text="a" * 1_000)
    with pytest.raises(ValidationError):
        SuggestionDecision(decision="edit", text="a" * 1_001)


# --- F3: suggestions_generated ---------------------------------------------------


def test_suggestions_generated_follows_the_store() -> None:
    state = SessionState(session_id="s", last_touched=datetime.now(UTC))
    assert state.to_response().suggestions_generated is False
    state.mark_generated("suggestions")
    response = state.to_response()
    assert response.suggestions_generated is True
    assert response.suggestions == []  # generated with nothing suggested is a real state


def test_suggestions_generated_is_on_the_read_model() -> None:
    assert SessionStateResponse.model_fields["suggestions_generated"].default is False


# --- F6: LogEvent ----------------------------------------------------------------


def test_unit3_log_events_exist() -> None:
    assert {
        LogEvent.suggestions_generated.value,
        LogEvent.suggestion_decided.value,
        LogEvent.suggestion_confirmed.value,
    } == {"suggestions_generated", "suggestion_decided", "suggestion_confirmed"}
