"""Follow-up questions and confirmed facts (Unit 2 — JD & Matching).

The question flow gets the same PR-1 treatment as matching, and for the same
reason: its output decides what the user is asked about their own experience.
`ProposedQuestion` carries a requirement NUMBER, never the text.

One rule here has no analogue in matching: when there is nothing to ask, no LLM
call is made at all. A resume that covers every requirement is the success case,
and spending a call to be told there is nothing to ask is slow and pointless.
"""

from __future__ import annotations

from app.errors import InvalidInputError
from app.llm.client import SupportsStructured
from app.llm.prompts.matching import (
    QUESTIONS_SYSTEM,
    default_question,
    questions_prompt,
)
from app.log import LogEvent, log_event
from app.models.api import AnswerInput
from app.models.jd import ProposedQuestions
from app.models.matching import ConfirmedFact, FollowUpQuestion
from app.services.shared import create_confirmed_fact
from app.store import SessionState

#: FR-310. A display rule, but named here because the frontend imports the idea
#: and a literal 3 in two places is a literal 3 that will disagree one day.
ROUND_SIZE = 3

#: The two statuses that mean "the resume does not evidence this" (MI-5).
GAP_STATUSES = frozenset({"needs_confirmation", "not_found"})

_NO_QUESTION = "That question is no longer available. Please reload."
_ALREADY_ANSWERED = "You have already answered that question."


def already_confirmed(session: SessionState, requirement: str) -> bool:
    """Correction 2: this requirement already has a confirmed fact.

    Text, the same key the rest of the chain uses. Without this, a user who
    answers a question, edits one requirement and re-runs matching is asked the
    identical question again, having already answered it. The fact survives the
    re-run and the question does not, so the fact is the only thing that can
    suppress the repeat.
    """
    return any(fact.requirement == requirement for fact in session.facts)


def gaps_for(session: SessionState) -> list[tuple[int, str]]:
    """(requirement_number, text) for every requirement that needs asking.

    1-based numbers into `session.requirements`, in requirement order -- which is
    the model's emphasis order (MI-7), so the most important gap is asked first.
    """
    status_by_requirement = {match.requirement: match.status for match in session.matches}
    return [
        (number, requirement)
        for number, requirement in enumerate(session.requirements, start=1)
        if status_by_requirement.get(requirement) in GAP_STATUSES
        and not already_confirmed(session, requirement)
    ]


def apply_question_checks(
    proposed: list[tuple[int, str]], gaps: list[tuple[int, str]]
) -> tuple[list[tuple[int, str]], int]:
    """Q1-Q5. `proposed` and the result are both (requirement_number, question).

    | Q1 | number is a gap's number    | the question is dropped        |
    | Q2 | each number at most once    | the later question is dropped  |
    | Q3 | the question is non-empty   | the question is dropped        |
    | Q4 | the requirement is a gap    | the question is dropped        |
    | Q5 | every gap has one question  | the gap gets the default       |

    Q1 and Q4 collapse into one membership test: `gaps` contains only gap
    requirements, so a number that is not in it either does not exist (Q1) or
    names a `found` requirement (Q4). Keeping them named separately in the design
    is still right -- they are different failures with the same remedy.

    Q5 is the question-side analogue of M5 and carries the same weight: a gap with
    no question is a gap the user is never asked about, which becomes an
    unconfirmed requirement under FR-312 without them ever knowing they were not
    asked. Returns (questions, defaulted_count).
    """
    gap_text = dict(gaps)
    accepted: dict[int, str] = {}
    for number, question in proposed:
        if number not in gap_text:  # Q1 and Q4
            continue
        if number in accepted:  # Q2
            continue
        text = question.strip()
        if not text:  # Q3
            continue
        accepted[number] = text

    # Q5, in gap order so MI-7 holds.
    result: list[tuple[int, str]] = []
    defaulted = 0
    for number, requirement in gaps:
        if number in accepted:
            result.append((number, accepted[number]))
        else:
            result.append((number, default_question(requirement)))
            defaulted += 1
    return result, defaulted


async def generate_follow_up_questions(
    session: SessionState, *, llm: SupportsStructured
) -> list[FollowUpQuestion]:
    """FR-301. ONE LLM call -- or none at all (correction 3).

    Returns the questions and stores them on the session, so a reload keeps them
    (decision 3, F1).
    """
    gaps = gaps_for(session)
    if not gaps:
        # No call. The resume covers everything, which is the success case.
        session.questions = []
        log_event(
            LogEvent.questions_generated,
            session_id=session.session_id,
            count=0,
            counts={"gaps": 0, "defaulted": 0, "skipped_call": 1},
        )
        return []

    proposed = await llm.structured(
        system=QUESTIONS_SYSTEM,
        user=questions_prompt(gaps),
        schema=ProposedQuestions,
        effort="medium",
    )
    checked, defaulted = apply_question_checks(
        [(item.requirement_number, item.question) for item in proposed.questions], gaps
    )

    requirements = session.requirements
    session.retire_ids(*(question.id for question in session.questions))
    session.questions = [
        FollowUpQuestion(
            id=session.next_id("q"),
            requirement=requirements[number - 1],
            question=question,
        )
        for number, question in checked
    ]
    log_event(
        LogEvent.questions_generated,
        session_id=session.session_id,
        count=len(session.questions),
        counts={"gaps": len(gaps), "defaulted": defaulted, "skipped_call": 0},
    )
    return list(session.questions)


def record_answer(
    session: SessionState, question_id: str, answer: AnswerInput
) -> ConfirmedFact | None:
    """FR-320, FR-321. A1-A6.

    Synchronous, a declared deviation from `component-methods.md`'s
    `async def record_answer`: nothing here awaits. Foundation took the same
    deviation for `create_confirmed_fact()`.

    Returns the fact for a real answer, None for "no" and "skip". The MATCH
    STATUS IS NEVER TOUCHED (decision 5) -- it records what the resume shows, and
    an answer is not resume content.
    """
    index = _find(session, question_id)
    question = session.questions[index]

    if question.state != "unanswered":
        # A2. A re-answer would mean either a second fact for one question, which
        # the export cannot choose between, or mutating a stored one, which A4
        # forbids. The FR-330 route remains open for adding further detail.
        raise InvalidInputError(_ALREADY_ANSWERED)

    fact: ConfirmedFact | None = None
    if answer.outcome == "answer":
        assert answer.answer is not None  # guaranteed by _shape_matches_outcome
        fact = create_confirmed_fact(
            session,
            question=question.question,
            answer=answer.answer,
            requirement=question.requirement,
        )

    state = {"answer": "answered", "no": "no", "skip": "skipped"}[answer.outcome]
    session.questions[index] = question.model_copy(
        update={"state": state, "fact_id": fact.id if fact else None}
    )
    return fact


def _find(session: SessionState, question_id: str) -> int:
    """A1. A retired ID lands here too, which is the point of retiring it."""
    for index, question in enumerate(session.questions):
        if question.id == question_id:
            return index
    raise InvalidInputError(_NO_QUESTION)


__all__ = [
    "GAP_STATUSES",
    "ROUND_SIZE",
    "already_confirmed",
    "apply_question_checks",
    "gaps_for",
    "generate_follow_up_questions",
    "record_answer",
]
