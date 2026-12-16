"""Steps 2-5: JD intake, extraction, requirement edits, and the checks M1-M5.

Every required test named in business-rules.md §2a and §4 appears here under the
name the design gave it, so a reviewer can tick them off the document.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.errors import InvalidInputError, LLMError
from app.llm.fake import FakeLLMClient
from app.models import (
    ConfirmedFact,
    FollowUpQuestion,
    RequirementEdit,
    RequirementMatch,
    ResumeItem,
)
from app.models.jd import ProposedMatch, ProposedMatches, ProposedRequirements
from app.services.matching import (
    MAX_REQUIREMENT_CHARS,
    MAX_REQUIREMENTS,
    apply_match_checks,
    apply_requirement_edits,
    extract_requirements,
    run_matching,
    set_jd,
    validate_jd_text,
)
from app.store import SessionState, SessionStore

REQUIREMENTS = ["Python", "SQL", "AWS", "Docker"]
KNOWN = {"exp1.h", "exp1.b1", "edu1.h", "fact1"}


def a_match(requirement: str = "Old") -> RequirementMatch:
    return RequirementMatch(requirement=requirement, status="not_found")


def a_question(question_id: str = "q1") -> FollowUpQuestion:
    return FollowUpQuestion(id=question_id, requirement="Old", question="?")


def session_with(*requirements: str) -> SessionState:
    session = SessionStore().create()
    session.jd_text = "A job description."
    session.requirements = list(requirements)
    session.resume_items = [
        ResumeItem(
            id="exp1.h",
            text="Data Analyst Intern",
            section="experience",
            kind="heading",
            entry_id="exp1",
        ),
        ResumeItem(
            id="exp1.b1",
            text="Built a Python pipeline",
            section="experience",
            kind="bullet",
            entry_id="exp1",
        ),
    ]
    return session


# --- J1-J3: JD validation -----------------------------------------------------


def test_an_empty_jd_is_rejected() -> None:
    with pytest.raises(InvalidInputError, match="Please paste the job description"):
        validate_jd_text("   \n  ")


def test_a_jd_over_15000_characters_is_rejected() -> None:
    """FR-113, delegated to validate_size so the cap lives in one place."""
    with pytest.raises(InvalidInputError, match="15,000"):
        validate_jd_text("a" * 15_001)


def test_a_jd_of_exactly_15000_characters_is_accepted() -> None:
    validate_jd_text("a" * 15_000)


def test_a_very_short_jd_is_accepted() -> None:
    """No minimum: a terse job ad is still a job ad (unlike Unit 5's resume floor)."""
    validate_jd_text("Python required.")


# --- E1-E5: extraction ---------------------------------------------------------


async def extract(*proposed: str) -> list[str]:
    llm = FakeLLMClient()
    llm.register(ProposedRequirements, ProposedRequirements(requirements=list(proposed)))
    return await extract_requirements(llm, "A job description.")


async def test_e1_an_empty_requirement_is_dropped() -> None:
    assert await extract("Python", "   ", "SQL") == ["Python", "SQL"]


async def test_e2_a_duplicate_is_dropped() -> None:
    """A JD naming Python in both the requirements and the responsibilities."""
    assert await extract("Python", "  python  ", "SQL") == ["Python", "SQL"]


async def test_e3_at_most_twenty_survive() -> None:
    result = await extract(*[f"Requirement {n}" for n in range(1, 31)])

    assert len(result) == MAX_REQUIREMENTS
    assert result[0] == "Requirement 1"


async def test_e4_the_model_order_is_preserved_exactly() -> None:
    """The emphasis order is the only such signal, and FR-310 spends it."""
    order = ["Docker", "Python", "AWS", "SQL"]

    assert await extract(*order) == order


async def test_e5_a_long_requirement_is_truncated_not_dropped() -> None:
    """Dropping would lose a requirement outright, which M5 cannot repair."""
    result = await extract("a" * 400)

    assert len(result) == 1
    assert len(result[0]) == MAX_REQUIREMENT_CHARS


# --- set_jd (decision 6) --------------------------------------------------------


def test_a_new_jd_replaces_requirements_and_clears_derived_results() -> None:
    session = session_with("Old")
    session.matches = [a_match()]
    session.questions = [a_question()]

    set_jd(session, "New JD", ["New"])

    assert session.requirements == ["New"]
    assert session.matches == []
    assert session.questions == []


def test_a_new_jd_keeps_the_facts() -> None:
    """Decision 6. A fact does not stop being true because the JD changed."""
    session = session_with("Old")
    session.facts = [ConfirmedFact(id="fact1", question="?", answer="yes", requirement="Old")]

    set_jd(session, "New JD", ["New"])

    assert len(session.facts) == 1
    assert session.facts[0].answer == "yes"


def test_a_new_jd_retires_the_old_question_ids() -> None:
    """MI-9: a stale tab must not be able to answer a question that is gone."""
    session = session_with("Old")
    session.questions = [a_question("q1"), a_question("q2")]

    set_jd(session, "New JD", ["New"])

    assert {"q1", "q2"} <= session.retired_ids


# --- R1-R9: requirement edits ----------------------------------------------------


def test_r9_two_deletes_in_one_batch_remove_both_named_rows() -> None:
    """REQUIRED TEST (correction 4). Fails under sequential application.

    Sequentially: delete(0) gives ["SQL","Docker"], then delete(1) removes Docker
    and leaves ["SQL"] -- a row the user never selected.
    """
    session = session_with("Python", "SQL", "Docker")

    result = apply_requirement_edits(
        session, [RequirementEdit(op="delete", index=0), RequirementEdit(op="delete", index=1)]
    )

    assert result == ["Docker"]


def test_r9_a_delete_and_an_edit_in_one_batch_both_land_correctly() -> None:
    session = session_with("Python", "SQL", "Docker")

    result = apply_requirement_edits(
        session,
        [RequirementEdit(op="delete", index=0), RequirementEdit(op="edit", index=2, text="Podman")],
    )

    assert result == ["SQL", "Podman"]


def test_r9_an_add_never_shifts_an_index_a_delete_needs() -> None:
    session = session_with("Python", "SQL")

    result = apply_requirement_edits(
        session, [RequirementEdit(op="add", text="AWS"), RequirementEdit(op="delete", index=0)]
    )

    assert result == ["SQL", "AWS"]


def test_an_add_appends() -> None:
    session = session_with("Python")

    assert apply_requirement_edits(session, [RequirementEdit(op="add", text="SQL")]) == [
        "Python",
        "SQL",
    ]


def test_r4_an_out_of_range_index_is_rejected() -> None:
    session = session_with("Python")

    with pytest.raises(InvalidInputError, match="no longer exists"):
        apply_requirement_edits(session, [RequirementEdit(op="delete", index=5)])


def test_r5_the_list_may_not_exceed_twenty() -> None:
    session = session_with(*[f"R{n}" for n in range(MAX_REQUIREMENTS)])

    with pytest.raises(InvalidInputError, match="up to 20"):
        apply_requirement_edits(session, [RequirementEdit(op="add", text="One more")])


def test_r6_the_list_may_not_be_emptied() -> None:
    session = session_with("Python")

    with pytest.raises(InvalidInputError, match="at least one requirement"):
        apply_requirement_edits(session, [RequirementEdit(op="delete", index=0)])


def test_r8_an_added_duplicate_is_rejected() -> None:
    """Correction 5: matches and facts are linked by text."""
    session = session_with("Python", "SQL")

    with pytest.raises(InvalidInputError, match="already have that requirement"):
        apply_requirement_edits(session, [RequirementEdit(op="add", text="  python ")])


def test_r8_an_edit_that_creates_a_duplicate_is_rejected() -> None:
    session = session_with("Python", "SQL")

    with pytest.raises(InvalidInputError, match="already have that requirement"):
        apply_requirement_edits(session, [RequirementEdit(op="edit", index=1, text="Python")])


def test_a_failed_batch_restores_everything() -> None:
    """All-or-nothing: a half-applied batch is a list the user cannot see."""
    session = session_with("Python", "SQL")
    session.questions = [a_question("q1")]

    with pytest.raises(InvalidInputError):
        apply_requirement_edits(
            session,
            [RequirementEdit(op="add", text="AWS"), RequirementEdit(op="delete", index=99)],
        )

    assert session.requirements == ["Python", "SQL"]
    assert [q.id for q in session.questions] == ["q1"]
    assert "q1" not in session.retired_ids


def test_an_edit_clears_matches_and_questions() -> None:
    """FR-212: matching against the old list is meaningless against the new one."""
    session = session_with("Python", "SQL")
    session.matches = [a_match()]
    session.questions = [a_question("q1")]
    session.mark_generated("matches")

    apply_requirement_edits(session, [RequirementEdit(op="add", text="AWS")])

    assert session.matches == []
    assert session.questions == []
    assert session.stale_flags.matches is True


def test_an_edit_keeps_the_facts() -> None:
    session = session_with("Python")
    session.facts = [ConfirmedFact(id="fact1", question="?", answer="yes", requirement="Python")]

    apply_requirement_edits(session, [RequirementEdit(op="add", text="SQL")])

    assert len(session.facts) == 1


# --- M1-M5: the six required tests from business-rules.md §4 ---------------------


def check(*proposed: ProposedMatch, requirements: list[str] | None = None):  # type: ignore[no-untyped-def]
    return apply_match_checks(list(proposed), requirements or REQUIREMENTS, KNOWN)


def test_required_found_with_no_evidence_becomes_needs_confirmation() -> None:
    """REQUIRED TEST 1. The single most likely model error."""
    matches, _ = check(ProposedMatch(requirement_number=1, status="found", evidence_ids=[]))

    assert matches[0].status == "needs_confirmation"
    assert matches[0].evidence_ids == []


def test_required_not_found_with_evidence_has_it_stripped() -> None:
    """REQUIRED TEST 2. A gap with citations is a contradiction."""
    matches, _ = check(
        ProposedMatch(requirement_number=1, status="not_found", evidence_ids=["exp1.b1"])
    )

    assert matches[0].status == "not_found"
    assert matches[0].evidence_ids == []


def test_required_a_requirement_the_model_never_mentioned_becomes_not_found() -> None:
    """REQUIRED TEST 3. MI-1, and what makes the checklist trustworthy."""
    matches, _ = check(
        ProposedMatch(requirement_number=1, status="found", evidence_ids=["exp1.b1"])
    )

    assert len(matches) == len(REQUIREMENTS)
    assert [m.status for m in matches[1:]] == ["not_found"] * 3


def test_required_an_out_of_range_number_is_dropped_then_m5_fills_in() -> None:
    """REQUIRED TEST 4. M1 hands off to M5 rather than losing the requirement."""
    matches, _ = check(
        ProposedMatch(requirement_number=99, status="found", evidence_ids=["exp1.b1"])
    )

    assert len(matches) == len(REQUIREMENTS)
    assert all(m.status == "not_found" for m in matches)


def test_required_the_same_number_twice_keeps_the_first() -> None:
    """REQUIRED TEST 5. M2, like Unit 5's C2."""
    matches, _ = check(
        ProposedMatch(requirement_number=1, status="found", evidence_ids=["exp1.b1"]),
        ProposedMatch(requirement_number=1, status="not_found", evidence_ids=[]),
    )

    assert matches[0].status == "found"
    assert matches[0].evidence_ids == ["exp1.b1"]


def test_required_an_unknown_evidence_id_is_dropped() -> None:
    """REQUIRED TEST 6. MI-4 -- a citation naming nothing cannot be checked."""
    matches, dropped = check(
        ProposedMatch(requirement_number=1, status="found", evidence_ids=["exp1.b1", "exp9.b9"])
    )

    assert matches[0].evidence_ids == ["exp1.b1"]
    assert dropped == 1


def test_a_found_whose_evidence_all_fails_becomes_needs_confirmation() -> None:
    """Decision 2 read as a pipeline: M3 drops first, then M4 reads the status.

    This is the case the deleted drop_unsupported_matches() mapped to not_found.
    needs_confirmation is the label that earns the user a question.
    """
    matches, dropped = check(
        ProposedMatch(requirement_number=1, status="found", evidence_ids=["exp9.b9"])
    )

    assert matches[0].status == "needs_confirmation"
    assert matches[0].evidence_ids == []
    assert dropped == 1


def test_a_fact_id_is_accepted_as_evidence() -> None:
    """A confirmed fact is a live source: the user already told us this."""
    matches, _ = check(ProposedMatch(requirement_number=1, status="found", evidence_ids=["fact1"]))

    assert matches[0].status == "found"
    assert matches[0].evidence_ids == ["fact1"]


def test_a_heading_is_accepted_as_evidence() -> None:
    """requirements.md §7.3: a degree or job title is often the only evidence."""
    matches, _ = check(ProposedMatch(requirement_number=1, status="found", evidence_ids=["edu1.h"]))

    assert matches[0].evidence_ids == ["edu1.h"]


def test_needs_confirmation_keeps_partial_evidence() -> None:
    """FR-222 permits it; the UI labels it "partial evidence"."""
    matches, _ = check(
        ProposedMatch(requirement_number=1, status="needs_confirmation", evidence_ids=["exp1.b1"])
    )

    assert matches[0].evidence_ids == ["exp1.b1"]


# --- Properties P-JD-1 to P-JD-4, P-JD-13 -----------------------------------------

_proposed = st.builds(
    ProposedMatch,
    requirement_number=st.integers(min_value=-2, max_value=len(REQUIREMENTS) + 3),
    status=st.sampled_from(["found", "needs_confirmation", "not_found"]),
    evidence_ids=st.lists(st.sampled_from([*KNOWN, "ghost1", "ghost2"]), max_size=4),
)


@settings(max_examples=400)
@given(st.lists(_proposed, max_size=8))
def test_p_jd_1_no_requirement_is_ever_lost(proposed: list[ProposedMatch]) -> None:
    """P-JD-1 (MI-1). Decision 2's "None may be lost", whatever the model returns."""
    matches, _ = apply_match_checks(proposed, REQUIREMENTS, KNOWN)

    assert [m.requirement for m in matches] == REQUIREMENTS


@settings(max_examples=400)
@given(st.lists(_proposed, max_size=8))
def test_p_jd_2_and_3_the_evidence_invariants_always_hold(
    proposed: list[ProposedMatch],
) -> None:
    """P-JD-2 (MI-2) and P-JD-3 (MI-3), FR-223."""
    matches, _ = apply_match_checks(proposed, REQUIREMENTS, KNOWN)

    for match in matches:
        if match.status == "found":
            assert match.evidence_ids
        if match.status == "not_found":
            assert not match.evidence_ids


@settings(max_examples=400)
@given(st.lists(_proposed, max_size=8))
def test_p_jd_4_every_evidence_id_resolves(proposed: list[ProposedMatch]) -> None:
    """P-JD-4 (MI-4). An unknown ID never survives the checks."""
    matches, _ = apply_match_checks(proposed, REQUIREMENTS, KNOWN)

    for match in matches:
        assert all(evidence_id in KNOWN for evidence_id in match.evidence_ids)


@settings(max_examples=400)
@given(st.lists(_proposed, max_size=8))
def test_p_jd_13_a_dropped_match_never_loses_its_requirement(
    proposed: list[ProposedMatch],
) -> None:
    """P-JD-13. M1 and M2 only ever route a requirement to M5."""
    matches, _ = apply_match_checks(proposed, REQUIREMENTS, KNOWN)

    assert len(matches) == len(REQUIREMENTS)
    assert len({m.requirement for m in matches}) == len(REQUIREMENTS)


@settings(max_examples=200)
@given(st.lists(_proposed, max_size=8))
def test_evidence_is_never_invented(proposed: list[ProposedMatch]) -> None:
    """The checks may drop and downgrade; they may never add."""
    matches, _ = apply_match_checks(proposed, REQUIREMENTS, KNOWN)
    offered = {e for p in proposed for e in p.evidence_ids}

    for match in matches:
        assert set(match.evidence_ids) <= offered


# --- run_matching: the commit and the staleness addition --------------------------


async def run_with(session: SessionState, *proposed: ProposedMatch):  # type: ignore[no-untyped-def]
    llm = FakeLLMClient()
    llm.register(ProposedMatches, ProposedMatches(matches=list(proposed)))
    return await run_matching(session, llm=llm)


async def test_a_successful_run_clears_and_retires_the_old_questions() -> None:
    """Correction 2. They were generated against the previous statuses."""
    session = session_with(*REQUIREMENTS)
    session.questions = [a_question("q1"), a_question("q2")]

    await run_with(session, ProposedMatch(requirement_number=1, status="not_found"))

    assert session.questions == []
    assert {"q1", "q2"} <= session.retired_ids


async def test_a_successful_run_keeps_the_facts() -> None:
    session = session_with(*REQUIREMENTS)
    session.facts = [ConfirmedFact(id="fact1", question="?", answer="yes", requirement="Python")]

    await run_with(session, ProposedMatch(requirement_number=1, status="not_found"))

    assert len(session.facts) == 1


async def test_a_successful_run_marks_suggestions_and_the_cover_letter() -> None:
    """MI-13, the team's addition: both were built from the OLD matches."""
    session = session_with(*REQUIREMENTS)
    session.mark_generated("suggestions")
    session.mark_generated("cover_letter")

    await run_with(session, ProposedMatch(requirement_number=1, status="not_found"))

    assert session.stale_flags.suggestions is True
    assert session.stale_flags.cover_letter is True


async def test_a_successful_run_leaves_matches_fresh() -> None:
    """The operation marking dependents is the one that just refreshed matches."""
    session = session_with(*REQUIREMENTS)
    session.mark_generated("matches")
    session.mark_dependents_stale(changed="requirements")
    assert session.stale_flags.matches is True

    await run_with(session, ProposedMatch(requirement_number=1, status="not_found"))

    assert session.stale_flags.matches is False


async def test_a_successful_run_marks_nothing_that_was_never_generated() -> None:
    """FR-903.2, and the team's "mark only results that exist"."""
    session = session_with(*REQUIREMENTS)

    await run_with(session, ProposedMatch(requirement_number=1, status="not_found"))

    assert session.stale_flags.suggestions is False
    assert session.stale_flags.cover_letter is False


async def test_a_failed_run_leaves_the_previous_results_intact() -> None:
    """A 502 must not punish the user for the model's failure."""
    session = session_with(*REQUIREMENTS)
    previous = [a_match()]
    session.matches = previous
    session.questions = [a_question("q1")]

    class Failing:
        async def structured(self, **_: object) -> object:
            raise LLMError("boom")

    with pytest.raises(LLMError):
        await run_matching(session, llm=Failing())  # type: ignore[arg-type]

    assert session.matches == previous
    assert [q.id for q in session.questions] == ["q1"]
    assert "q1" not in session.retired_ids


async def test_matching_with_no_requirements_is_rejected_before_any_call() -> None:
    session = session_with()

    class Exploding:
        async def structured(self, **_: object) -> object:
            raise AssertionError("the LLM must not be called")

    with pytest.raises(InvalidInputError, match="at least one requirement"):
        await run_matching(session, llm=Exploding())  # type: ignore[arg-type]
