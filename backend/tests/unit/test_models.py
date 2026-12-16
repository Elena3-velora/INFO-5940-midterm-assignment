"""Model tests. PBT-02 round-trip properties plus the documented invariants."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import BaseModel, ValidationError

from app.models import (
    ConfirmedFact,
    ContactInfo,
    ExportContent,
    FollowUpQuestion,
    RequirementMatch,
    ResumeItem,
    SessionStateResponse,
    SetStepRequest,
    Suggestion,
    SuggestionBatch,
)

# --- PBT-07: domain generators, not raw primitives -------------------------

text = st.text(min_size=1, max_size=40).filter(lambda s: s.strip())
ids = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789.", min_size=1, max_size=12)
sections = st.sampled_from(["education", "experience", "project", "skills", "other"])


@st.composite
def resume_items(draw: st.DrawFn) -> ResumeItem:
    kind = draw(st.sampled_from(["heading", "bullet"]))
    entry = draw(ids) if kind == "heading" else draw(st.one_of(st.none(), ids))
    return ResumeItem(
        id=draw(ids), entry_id=entry, kind=kind, section=draw(sections), text=draw(text)
    )


@st.composite
def confirmed_facts(draw: st.DrawFn) -> ConfirmedFact:
    return ConfirmedFact(id=draw(ids), question=draw(text), answer=draw(text))


@st.composite
def suggestions(draw: st.DrawFn) -> Suggestion:
    return Suggestion(
        id=draw(ids),
        original_id=draw(ids),
        original_text=draw(text),
        proposed_text=draw(text),
        source_ids=draw(st.lists(ids, min_size=1, max_size=4)),
        rationale=draw(text),
        group=draw(st.sampled_from(["jd", "wording"])),
        status=draw(st.sampled_from(["pending", "rejected", "edited"])),
        flags=draw(st.lists(st.sampled_from(["unsupported_number:40%"]), max_size=2)),
    )


@st.composite
def requirement_matches(draw: st.DrawFn) -> RequirementMatch:
    status = draw(st.sampled_from(["found", "needs_confirmation", "not_found"]))
    if status == "found":
        evidence = draw(st.lists(ids, min_size=1, max_size=3))
    elif status == "not_found":
        evidence = []
    else:
        evidence = draw(st.lists(ids, max_size=3))
    return RequirementMatch(requirement=draw(text), status=status, evidence_ids=evidence)


def _round_trips(m: BaseModel) -> None:
    assert type(m)(**m.model_dump()) == m
    assert type(m).model_validate_json(m.model_dump_json()) == m


# --- PBT-02: round-trip ----------------------------------------------------


@given(resume_items())
def test_resume_item_round_trips(item: ResumeItem) -> None:
    _round_trips(item)


@given(confirmed_facts())
def test_confirmed_fact_round_trips(fact: ConfirmedFact) -> None:
    _round_trips(fact)


@given(suggestions())
def test_suggestion_round_trips(s: Suggestion) -> None:
    _round_trips(s)


@given(requirement_matches())
def test_requirement_match_round_trips(m: RequirementMatch) -> None:
    _round_trips(m)


@given(st.builds(ContactInfo, name=st.text(max_size=30), links=st.lists(text, max_size=3)))
def test_contact_info_round_trips(c: ContactInfo) -> None:
    _round_trips(c)


def test_remaining_models_round_trip() -> None:
    for m in (
        FollowUpQuestion(id="q1", requirement="Python", question="Which version?"),
        SuggestionBatch(suggestions=[], withheld_count=2),
        ExportContent(contact=ContactInfo(name="A Student")),
        SessionStateResponse(session_id="abc", current_step=1, contact=ContactInfo()),
    ):
        _round_trips(m)


# --- RequirementMatch evidence invariant (FR-222, FR-223) ------------------


def test_found_requires_evidence() -> None:
    with pytest.raises(ValidationError, match="found"):
        RequirementMatch(requirement="Python", status="found", evidence_ids=[])


def test_not_found_requires_empty_evidence() -> None:
    with pytest.raises(ValidationError, match="not_found"):
        RequirementMatch(requirement="Python", status="not_found", evidence_ids=["exp1.b1"])


def test_needs_confirmation_allows_either() -> None:
    assert RequirementMatch(requirement="Go", status="needs_confirmation").evidence_ids == []
    assert RequirementMatch(
        requirement="Go", status="needs_confirmation", evidence_ids=["fact1"]
    ).evidence_ids == ["fact1"]


@given(requirement_matches())
def test_evidence_invariant_holds_for_any_match(m: RequirementMatch) -> None:
    """PBT-03: the invariant, not just the two examples."""
    if m.status == "found":
        assert m.evidence_ids
    if m.status == "not_found":
        assert not m.evidence_ids


# --- Suggestion invariants (FR-423, FR-431) --------------------------------


def test_empty_source_ids_rejected() -> None:
    """FR-423 - not FR-424, which does not exist."""
    with pytest.raises(ValidationError, match="source_ids"):
        Suggestion(
            id="sug1",
            original_id="exp1.b1",
            original_text="old",
            proposed_text="new",
            source_ids=[],
            rationale="because",
            group="jd",
        )


def test_accepted_suggestion_cannot_be_flagged() -> None:
    with pytest.raises(ValidationError, match="no flags"):
        Suggestion(
            id="sug1",
            original_id="exp1.b1",
            original_text="old",
            proposed_text="new",
            source_ids=["exp1.b1"],
            rationale="because",
            group="jd",
            status="accepted",
            flags=["unsupported_number:40%"],
        )


def test_withheld_count_is_non_negative() -> None:
    with pytest.raises(ValidationError):
        SuggestionBatch(withheld_count=-1)


# --- ResumeItem invariants (RI-1, RI-5) ------------------------------------


def test_heading_requires_entry_id() -> None:
    with pytest.raises(ValidationError, match="RI-1"):
        ResumeItem(id="exp1.h", kind="heading", section="experience", text="Acme Corp")


def test_blank_text_rejected() -> None:
    with pytest.raises(ValidationError, match="non-empty"):
        ResumeItem(id="exp1.b1", section="experience", text="   ")


def test_bullet_may_have_no_entry() -> None:
    item = ResumeItem(id="skl1", section="skills", text="Python")
    assert item.entry_id is None and item.kind == "bullet"


# --- ContactInfo (FR-133, CI-1) --------------------------------------------


def test_contact_name_may_be_blank_while_editing() -> None:
    c = ContactInfo()
    assert c.name == "" and c.has_name is False


def test_contact_has_name_strips_whitespace() -> None:
    assert ContactInfo(name="   ").has_name is False
    assert ContactInfo(name=" A Student ").has_name is True


def test_contact_fields_are_not_format_validated() -> None:
    """A student with an unusual phone must never be blocked from their own resume."""
    c = ContactInfo(name="A", email="not-an-email", phone="+44 (0)20 1234 5678 ext. 9")
    assert c.email == "not-an-email"


# --- Writing style cut from the MVP (2026-12-16) ----------------------------


def test_writing_style_is_gone_from_the_read_model() -> None:
    """FR-601 to FR-604 were cut. Neither field may return by accident: a
    writing sample on the response would also break NFR-101."""
    assert "style" not in SessionStateResponse.model_fields
    assert "writing_sample" not in SessionStateResponse.model_fields


def test_response_carries_server_computed_export_block() -> None:
    """NFR-210: safety properties are decided server-side."""
    for field in ("export_blocked", "export_block_reasons", "current_step"):
        assert field in SessionStateResponse.model_fields


# --- SetStepRequest (FR-905, FR-902) ---------------------------------------


@pytest.mark.parametrize("step", [1, 5, 9])
def test_valid_steps_accepted(step: int) -> None:
    assert SetStepRequest(step=step).step == step


@pytest.mark.parametrize("step", [0, 10, -1, 100])
def test_out_of_range_steps_rejected(step: int) -> None:
    with pytest.raises(ValidationError):
        SetStepRequest(step=step)
