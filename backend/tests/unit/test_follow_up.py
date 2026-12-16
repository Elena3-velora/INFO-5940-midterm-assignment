"""Steps 6-7: the question checks Q1-Q5, and recording an answer."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.errors import InvalidInputError
from app.llm.fake import FakeLLMClient
from app.models import AnswerInput, ConfirmedFact, FollowUpQuestion, RequirementMatch
from app.models.jd import ProposedQuestion, ProposedQuestions
from app.services.follow_up import (
    ROUND_SIZE,
    already_confirmed,
    apply_question_checks,
    gaps_for,
    generate_follow_up_questions,
    record_answer,
)
from app.store import SessionState, SessionStore

REQUIREMENTS = ["Python", "SQL", "AWS", "Docker"]


def session_with(*statuses: str) -> SessionState:
    """One requirement per status, in REQUIREMENTS order."""
    session = SessionStore().create()
    session.requirements = list(REQUIREMENTS[: len(statuses)])
    session.matches = [
        RequirementMatch(
            requirement=requirement,
            status=status,  # type: ignore[arg-type]
            evidence_ids=["exp1.b1"] if status == "found" else [],
        )
        for requirement, status in zip(session.requirements, statuses, strict=True)
    ]
    return session


# --- gaps_for: MI-5 and MI-11 ---------------------------------------------------


def test_only_gaps_are_asked_about() -> None:
    """MI-5. A found requirement has nothing to ask -- the evidence is there."""
    session = session_with("found", "needs_confirmation", "not_found", "found")

    assert gaps_for(session) == [(2, "SQL"), (3, "AWS")]


def test_a_confirmed_requirement_is_never_asked_again() -> None:
    """MI-11, correction 2. The fact survives the re-run; the question does not."""
    session = session_with("not_found", "not_found")
    session.facts = [ConfirmedFact(id="fact1", question="?", answer="Yes", requirement="Python")]

    assert gaps_for(session) == [(2, "SQL")]


def test_gap_order_follows_requirement_order() -> None:
    """MI-7: requirement order is the model's emphasis order, and FR-310 spends it."""
    session = session_with("not_found", "not_found", "not_found", "not_found")

    assert [number for number, _ in gaps_for(session)] == [1, 2, 3, 4]


def test_already_confirmed_matches_on_exact_text() -> None:
    session = session_with("not_found")
    session.facts = [ConfirmedFact(id="fact1", question="?", answer="y", requirement="Python")]

    assert already_confirmed(session, "Python")
    assert not already_confirmed(session, "python")
    assert not already_confirmed(session, "SQL")


def test_a_fact_with_no_requirement_confirms_nothing() -> None:
    """An FR-330 fact from the suggestions screen must not suppress a question."""
    session = session_with("not_found")
    session.facts = [ConfirmedFact(id="fact1", question="?", answer="y")]

    assert gaps_for(session) == [(1, "Python")]


# --- Q1 to Q5 --------------------------------------------------------------------

GAPS = [(2, "SQL"), (3, "AWS")]


def test_q1_an_out_of_range_number_is_dropped() -> None:
    checked, defaulted = apply_question_checks([(99, "Have you used it?")], GAPS)

    assert defaulted == 2
    assert all("Do you have experience with this" in question for _, question in checked)


def test_q2_a_duplicate_number_keeps_the_first() -> None:
    checked, _ = apply_question_checks([(2, "First?"), (2, "Second?")], GAPS)

    assert dict(checked)[2] == "First?"


def test_q3_an_empty_question_is_dropped_and_defaulted() -> None:
    checked, defaulted = apply_question_checks([(2, "   "), (3, "Used AWS?")], GAPS)

    assert dict(checked)[2] == "Do you have experience with this: SQL?"
    assert dict(checked)[3] == "Used AWS?"
    assert defaulted == 1


def test_q4_a_question_about_a_found_requirement_is_dropped() -> None:
    """The model is told which are gaps; being told is not being verified."""
    checked, _ = apply_question_checks([(1, "Used Python?"), (2, "Used SQL?")], GAPS)

    assert 1 not in dict(checked)
    assert dict(checked)[2] == "Used SQL?"


def test_q5_a_gap_the_model_skipped_gets_the_default() -> None:
    """The question-side analogue of M5."""
    checked, defaulted = apply_question_checks([(2, "Used SQL?")], GAPS)

    assert dict(checked)[3] == "Do you have experience with this: AWS?"
    assert defaulted == 1


def test_the_default_is_deliberately_flat() -> None:
    """A fallback that SOUNDED specific would be code putting words in the mouth."""
    checked, _ = apply_question_checks([], [(1, "Experience with Kubernetes")])

    assert checked == [(1, "Do you have experience with this: Experience with Kubernetes?")]


def test_questions_come_back_in_gap_order() -> None:
    checked, _ = apply_question_checks([(3, "AWS?"), (2, "SQL?")], GAPS)

    assert [number for number, _ in checked] == [2, 3]


@settings(max_examples=300)
@given(
    proposed=st.lists(
        st.tuples(st.integers(min_value=-2, max_value=6), st.text(max_size=20)), max_size=8
    )
)
def test_p_jd_10_every_gap_gets_exactly_one_question(
    proposed: list[tuple[int, str]],
) -> None:
    """P-JD-10 (MI-10). Q1-Q4 drop a question but never a gap."""
    checked, _ = apply_question_checks(proposed, GAPS)

    assert [number for number, _ in checked] == [number for number, _ in GAPS]
    assert all(question.strip() for _, question in checked)


@settings(max_examples=300)
@given(
    proposed=st.lists(
        st.tuples(st.integers(min_value=-2, max_value=6), st.text(max_size=20)), max_size=8
    )
)
def test_p_jd_5_no_question_ever_names_a_non_gap(proposed: list[tuple[int, str]]) -> None:
    """P-JD-5 (MI-5)."""
    checked, _ = apply_question_checks(proposed, GAPS)
    gap_numbers = {number for number, _ in GAPS}

    assert all(number in gap_numbers for number, _ in checked)


# --- generate_follow_up_questions -------------------------------------------------


class Exploding:
    """Fails the test if the LLM is called at all."""

    async def structured(self, **_: object) -> object:
        raise AssertionError("the LLM must not be called when there are no gaps")


async def test_no_gaps_means_no_llm_call_at_all() -> None:
    """Correction 3. Asserts the CALL did not happen, not merely that the result
    was empty -- an empty result is also what a successful call returning nothing
    looks like, so only the exploding client distinguishes them."""
    session = session_with("found", "found")

    questions = await generate_follow_up_questions(session, llm=Exploding())  # type: ignore[arg-type]

    assert questions == []
    assert session.questions == []


async def test_every_requirement_confirmed_means_no_call_either() -> None:
    session = session_with("not_found", "not_found")
    session.facts = [
        ConfirmedFact(id="fact1", question="?", answer="y", requirement="Python"),
        ConfirmedFact(id="fact2", question="?", answer="y", requirement="SQL"),
    ]

    assert await generate_follow_up_questions(session, llm=Exploding()) == []  # type: ignore[arg-type]


async def generate(session: SessionState, *proposed: ProposedQuestion):  # type: ignore[no-untyped-def]
    llm = FakeLLMClient()
    llm.register(ProposedQuestions, ProposedQuestions(questions=list(proposed)))
    return await generate_follow_up_questions(session, llm=llm)


async def test_questions_are_stored_on_the_session() -> None:
    """Decision 3 / F1: this is what makes a reload lossless."""
    session = session_with("not_found", "found")

    questions = await generate(session, ProposedQuestion(requirement_number=1, question="Python?"))

    assert [q.question for q in session.questions] == ["Python?"]
    assert session.questions == questions
    assert questions[0].requirement == "Python"
    assert questions[0].state == "unanswered"


async def test_regenerating_retires_the_previous_question_ids() -> None:
    """MI-9: the old IDs must not be answerable from a stale tab."""
    session = session_with("not_found", "not_found")
    first = await generate(session, ProposedQuestion(requirement_number=1, question="A?"))

    await generate(session, ProposedQuestion(requirement_number=1, question="B?"))

    assert first[0].id in session.retired_ids
    assert session.questions[0].id not in session.retired_ids


async def test_a_question_is_never_generated_for_a_found_requirement() -> None:
    session = session_with("found", "not_found")

    questions = await generate(
        session,
        ProposedQuestion(requirement_number=1, question="Python?"),
        ProposedQuestion(requirement_number=2, question="SQL?"),
    )

    assert [q.requirement for q in questions] == ["SQL"]


# --- record_answer: A1 to A6, and decision 5 ---------------------------------------


async def session_with_a_question() -> SessionState:
    session = session_with("not_found", "not_found")
    await generate(
        session,
        ProposedQuestion(requirement_number=1, question="Have you used Python?"),
        ProposedQuestion(requirement_number=2, question="Have you used SQL?"),
    )
    return session


async def test_an_answer_creates_one_fact_linked_to_its_requirement() -> None:
    session = await session_with_a_question()

    fact = record_answer(
        session, "q1", AnswerInput(outcome="answer", answer="Yes, two internships.")
    )

    assert fact is not None
    assert fact.requirement == "Python"
    assert fact.question == "Have you used Python?"
    assert session.facts == [fact]


async def test_the_answer_is_stored_byte_identically() -> None:
    """A4. A fact edited on the way in is no longer the user's own words."""
    session = await session_with_a_question()
    answer = "  Yes -- I used it at Acme.  \n"

    fact = record_answer(session, "q1", AnswerInput(outcome="answer", answer=answer))

    assert fact is not None
    assert fact.answer == answer


async def test_an_answer_sets_the_state_and_the_fact_link() -> None:
    session = await session_with_a_question()

    fact = record_answer(session, "q1", AnswerInput(outcome="answer", answer="Yes"))

    assert fact is not None
    assert session.questions[0].state == "answered"
    assert session.questions[0].fact_id == fact.id


async def test_no_records_the_state_and_creates_nothing() -> None:
    """FR-321: recorded, but no usable source material."""
    session = await session_with_a_question()

    assert record_answer(session, "q1", AnswerInput(outcome="no")) is None
    assert session.questions[0].state == "no"
    assert session.questions[0].fact_id is None
    assert session.facts == []


async def test_skip_records_the_state_and_creates_nothing() -> None:
    session = await session_with_a_question()

    assert record_answer(session, "q1", AnswerInput(outcome="skip")) is None
    assert session.questions[0].state == "skipped"
    assert session.facts == []


async def test_an_answer_never_changes_the_match_status() -> None:
    """DECISION 5. The status records what the RESUME shows.

    Promoting not_found to found because the user said so would make the
    checklist assert evidence that does not exist.
    """
    session = await session_with_a_question()
    before = [m.model_copy() for m in session.matches]

    record_answer(session, "q1", AnswerInput(outcome="answer", answer="Yes"))

    assert session.matches == before


@pytest.mark.parametrize("outcome", ["answer", "no", "skip"])
async def test_a2_a_question_may_not_be_answered_twice(outcome: str) -> None:
    session = await session_with_a_question()
    record_answer(session, "q1", AnswerInput(outcome="answer", answer="Yes"))

    with pytest.raises(InvalidInputError, match="already answered"):
        record_answer(
            session,
            "q1",
            AnswerInput(
                outcome=outcome,  # type: ignore[arg-type]
                answer="Again" if outcome == "answer" else None,
            ),
        )


async def test_a1_an_unknown_question_id_is_rejected() -> None:
    session = await session_with_a_question()

    with pytest.raises(InvalidInputError, match="no longer available"):
        record_answer(session, "q99", AnswerInput(outcome="skip"))


async def test_a1_a_retired_question_id_is_rejected() -> None:
    """MI-9 / P-JD-9: the point of retiring an ID is that a stale tab fails."""
    session = session_with("not_found", "not_found")
    first = await generate(session, ProposedQuestion(requirement_number=1, question="A?"))
    await generate(session, ProposedQuestion(requirement_number=1, question="B?"))

    with pytest.raises(InvalidInputError, match="no longer available"):
        record_answer(session, first[0].id, AnswerInput(outcome="answer", answer="Yes"))


async def test_answering_marks_the_cover_letter_stale_only() -> None:
    """FR-903.1, via Foundation's create_confirmed_fact."""
    session = await session_with_a_question()
    session.mark_generated("matches")
    session.mark_generated("cover_letter")

    record_answer(session, "q1", AnswerInput(outcome="answer", answer="Yes"))

    assert session.stale_flags.cover_letter is True
    assert session.stale_flags.matches is False


# --- MI-6 across the whole flow ----------------------------------------------------


@settings(max_examples=100, deadline=None)
@given(outcomes=st.lists(st.sampled_from(["answer", "no", "skip"]), min_size=1, max_size=4))
async def test_p_jd_6_a_fact_exists_exactly_where_the_state_is_answered(
    outcomes: list[str],
) -> None:
    """P-JD-6 (MI-6), end to end rather than at the model boundary."""
    session = session_with(*(["not_found"] * len(outcomes)))
    await generate(
        session,
        *[
            ProposedQuestion(requirement_number=n, question=f"Q{n}?")
            for n in range(1, len(outcomes) + 1)
        ],
    )

    for question, outcome in zip(list(session.questions), outcomes, strict=True):
        record_answer(
            session,
            question.id,
            AnswerInput(
                outcome=outcome,  # type: ignore[arg-type]
                answer="Yes" if outcome == "answer" else None,
            ),
        )

    fact_ids = {fact.id for fact in session.facts}
    for question in session.questions:
        assert (question.state == "answered") == (question.fact_id is not None)
        if question.fact_id:
            assert question.fact_id in fact_ids
    assert len(session.facts) == sum(1 for o in outcomes if o == "answer")


def test_round_size_is_three() -> None:
    """FR-310, as a named constant rather than a literal in two files."""
    assert ROUND_SIZE == 3


def test_a_follow_up_question_defaults_to_unanswered() -> None:
    assert FollowUpQuestion(id="q1", requirement="Python", question="?").state == "unanswered"
