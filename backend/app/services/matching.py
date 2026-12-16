"""JD intake, requirement editing, and matching (Unit 2 — JD & Matching).

PR-1 in this module: the LLM proposes requirement NUMBERS, deterministic code
verifies. `app/models/jd.py` has no requirement text field anywhere, so the model
cannot restate, paraphrase or invent a requirement -- the text always comes from
`session.requirements`, which is the list the user approved at step 4.

The checks run in the order team decision 2 states them, and the order is
load-bearing: M3 drops unknown evidence IDs BEFORE M4 reads the status, so a
`found` whose citations all fail to resolve arrives at M4 as a `found` with no
evidence and becomes `needs_confirmation` -- the label that earns the user a
question, rather than a silent "not found".
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager

from app.errors import InvalidInputError
from app.llm.client import SupportsStructured
from app.llm.prompts import validate_size
from app.llm.prompts.matching import (
    EXTRACT_SYSTEM,
    MATCH_SYSTEM,
    extract_prompt,
    match_prompt,
    status_counts,
)
from app.log import LogEvent, log_event
from app.models.api import RequirementEdit
from app.models.jd import ProposedMatch, ProposedMatches, ProposedRequirements
from app.models.matching import ConfirmedFact, RequirementMatch
from app.models.resume import ResumeItem
from app.store import SessionState
from app.verification.matching import find_invalid_evidence, verify_match_evidence

#: FR-211 / R5. The checklist is for reading; 21 rows is a list nobody reads.
MAX_REQUIREMENTS = 20
#: R7 / SECURITY-05.
MAX_REQUIREMENT_CHARS = 300

_EMPTY_JD = "Please paste the job description."
_NO_REQUIREMENTS = "Keep at least one requirement to match against."
_TOO_MANY = f"You can keep up to {MAX_REQUIREMENTS} requirements."
_TOO_LONG = f"Please keep each requirement under {MAX_REQUIREMENT_CHARS} characters."
_DUPLICATE = "You already have that requirement."
_GONE = "That requirement no longer exists. Please reload."
_EMPTY_TEXT = "Please type the requirement."


def _key(text: str) -> str:
    """The comparison R8 and E2 share, so a duplicate cannot enter by either door."""
    return re.sub(r"\s+", " ", text).strip().lower()


# --- Flow 1: JD intake and extraction -----------------------------------------


def validate_jd_text(text: str) -> None:
    """J1-J3. Raises InvalidInputError, whose message is shown to the user.

    No minimum length, unlike Unit 5's 200-character resume floor: a 50-character
    resume is a failed paste, while a 50-character job ad is a terse job ad.
    """
    if not text.strip():
        raise InvalidInputError(_EMPTY_JD)
    # FR-113 lives in validate_size(), in one place (Cross-Unit Constraint 2).
    validate_size("job_description", text)


def _clean_requirements(proposed: list[str]) -> tuple[list[str], bool]:
    """E1-E5. Returns (requirements, truncated)."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in proposed:
        text = raw.strip()
        if not text:  # E1
            continue
        if _key(text) in seen:  # E2
            continue
        seen.add(_key(text))
        # E5 truncates rather than dropping. A 400-character "requirement" is a
        # paragraph the model failed to split, and its first 300 characters still
        # name the thing being asked for. Dropping it would lose a requirement
        # outright, which M5 cannot repair -- M5 only fills in requirements that
        # are IN the list.
        cleaned.append(text[:MAX_REQUIREMENT_CHARS])
    truncated = len(cleaned) > MAX_REQUIREMENTS
    return cleaned[:MAX_REQUIREMENTS], truncated  # E3, E4 preserves order


async def extract_requirements(llm: SupportsStructured, jd_text: str) -> list[str]:
    """FR-210. ONE LLM call.

    No fallback, unlike Unit 5's grouping (business-logic-model.md §6): Unit 5
    could fall back because the resume text was in hand and every line could be
    preserved verbatim as an `other` item, inventing nothing. Here the output IS
    the model's judgement, and there is no degraded version of "what does this job
    require" that code can assemble honestly. An LLMError propagates.
    """
    proposed = await llm.structured(
        system=EXTRACT_SYSTEM,
        user=extract_prompt(jd_text),
        schema=ProposedRequirements,
        effort="medium",  # NFR-306: extraction, not rewriting.
    )
    requirements, truncated = _clean_requirements(proposed.requirements)
    log_event(
        LogEvent.requirements_extracted,
        count=len(requirements),
        counts={"proposed": len(proposed.requirements), "truncated": int(truncated)},
    )
    return requirements


def set_jd(session: SessionState, jd_text: str, requirements: list[str]) -> None:
    """Replace the JD and everything derived from it (decision 6).

    Confirmed facts SURVIVE. A fact is the user's own words about their own
    experience; it does not stop being true because they pasted a different job
    description. Each fact carries its question text, so nothing is orphaned.
    """
    session.jd_text = jd_text
    session.requirements = list(requirements)
    _clear_derived(session)
    session.mark_dependents_stale(changed="requirements")


def _clear_derived(session: SessionState) -> None:
    """Drop matches and questions, retiring the question IDs (MI-9).

    Retirement is what stops a stale browser tab answering a question that no
    longer exists and having it silently accepted.
    """
    session.retire_ids(*(question.id for question in session.questions))
    session.questions = []
    session.matches = []


# --- Flow 1b: requirement edits ------------------------------------------------


@contextmanager
def _all_or_nothing(session: SessionState) -> Iterator[None]:
    """Restore everything a failed batch may have touched.

    A half-applied batch leaves a requirement list the user did not ask for and
    cannot see. Unit 5 learned this on `apply_corrections`; the same shape here.
    """
    requirements = list(session.requirements)
    matches = list(session.matches)
    questions = list(session.questions)
    counters = dict(session._counters)  # noqa: SLF001
    retired = set(session.retired_ids)
    try:
        yield
    except Exception:
        session.requirements = requirements
        session.matches = matches
        session.questions = questions
        session._counters = counters  # noqa: SLF001
        session._retired = retired  # noqa: SLF001
        raise


def apply_requirement_edits(session: SessionState, edits: list[RequirementEdit]) -> list[str]:
    """FR-211, FR-212. R1-R9.

    R9 IS THE SUBTLE RULE: every `index` refers to the list as it was BEFORE the
    batch. The browser sent row positions as the user saw them, so applying them
    one after another against a shrinking list would make the second index mean a
    row they never selected -- after deleting row 0, index 1 is the third row.
    """
    with _all_or_nothing(session):
        before = list(session.requirements)
        deletes: set[int] = set()
        replacements: dict[int, str] = {}
        additions: list[str] = []

        for edit in edits:
            if edit.op == "add":
                text = (edit.text or "").strip()
                if not text:
                    raise InvalidInputError(_EMPTY_TEXT)
                additions.append(text)
                continue

            # R4: resolved against `before`, never against a partially edited list.
            assert edit.index is not None  # guaranteed by _shape_matches_op
            if not 0 <= edit.index < len(before):
                raise InvalidInputError(_GONE)

            if edit.op == "delete":
                deletes.add(edit.index)
            else:
                text = (edit.text or "").strip()
                if not text:
                    raise InvalidInputError(_EMPTY_TEXT)
                replacements[edit.index] = text

        updated = [
            replacements.get(position, text)
            for position, text in enumerate(before)
            if position not in deletes
        ]
        # Additions last, so an add can never shift an index a delete or edit needs.
        updated.extend(additions)

        _validate_list(updated)
        session.requirements = updated

        # FR-212: matching that ran against the old list is meaningless against
        # the new one. Mark stale rather than re-running: component-methods.md
        # settles this, and a silent LLM call per edit would be both expensive
        # and surprising.
        _clear_derived(session)
        session.mark_dependents_stale(changed="requirements")

    log_event(
        LogEvent.requirements_edited,
        session_id=session.session_id,
        count=len(session.requirements),
        counts={
            "added": len(additions),
            "edited": len(replacements),
            "deleted": len(deletes),
        },
    )
    return list(session.requirements)


def _validate_list(requirements: list[str]) -> None:
    """R5-R8 on the finished list, so one check covers every path into it."""
    if not requirements:
        raise InvalidInputError(_NO_REQUIREMENTS)
    if len(requirements) > MAX_REQUIREMENTS:
        raise InvalidInputError(_TOO_MANY)
    if any(len(text) > MAX_REQUIREMENT_CHARS for text in requirements):
        raise InvalidInputError(_TOO_LONG)
    keys = [_key(text) for text in requirements]
    if len(set(keys)) != len(keys):
        raise InvalidInputError(_DUPLICATE)


# --- Flow 2: the checks M1 to M5 ------------------------------------------------


def apply_match_checks(
    proposed: list[ProposedMatch], requirements: list[str], known_ids: set[str]
) -> tuple[list[RequirementMatch], int]:
    """M1-M5 (business-logic-model.md §2.1). Returns (matches, dropped_evidence).

    | M1 | number in range             | the match is dropped            |
    | M2 | each number at most once    | the later match is dropped      |
    | M3 | evidence IDs resolve        | the unknown ID is dropped       |
    | M4 | found<->evidence invariant  | the status is normalised        |
    | M5 | every requirement matched   | a missing one becomes not_found |

    M1 and M2 drop a MATCH, never a requirement: a dropped match leaves its
    requirement unmatched and M5 then gives it `not_found`. So nothing is ever
    lost -- M1 and M2 only route a requirement to M5. That is decision 2's "None
    may be lost", and it is the check that makes the checklist trustworthy: a
    model that quietly omits a requirement would otherwise produce a list the
    user reads as complete.
    """
    by_number: dict[int, ProposedMatch] = {}
    for match in proposed:
        # M1: 1-based into `requirements`.
        if not 1 <= match.requirement_number <= len(requirements):
            continue
        # M2: the first claim wins, like Unit 5's C2.
        if match.requirement_number in by_number:
            continue
        by_number[match.requirement_number] = match

    dropped = 0
    matches: list[RequirementMatch] = []
    for number, requirement in enumerate(requirements, start=1):
        proposal = by_number.get(number)
        if proposal is None:
            # M5.
            matches.append(RequirementMatch(requirement=requirement, status="not_found"))
            continue

        # M3 first, so M4 judges the status against evidence that actually exists.
        unknown = set(find_invalid_evidence([_as_match(proposal, requirement)], known_ids))
        evidence = [e for e in proposal.evidence_ids if e not in unknown]
        dropped += len(proposal.evidence_ids) - len(evidence)

        # M4.
        status = proposal.status
        if status == "found" and not evidence:
            status = "needs_confirmation"
        elif status == "not_found":
            evidence = []

        assert verify_match_evidence(status, evidence)  # M4's final gate
        matches.append(
            RequirementMatch(requirement=requirement, status=status, evidence_ids=evidence)
        )

    return matches, dropped


def _as_match(proposal: ProposedMatch, requirement: str) -> RequirementMatch:
    """A throwaway for find_invalid_evidence, which takes RequirementMatch.

    Built as `needs_confirmation` regardless of the proposal's own status: that is
    the one status whose validator accepts any evidence list, so this cannot raise
    on exactly the invalid combination M4 is about to repair.
    """
    return RequirementMatch(
        requirement=requirement,
        status="needs_confirmation",
        evidence_ids=list(proposal.evidence_ids),
    )


async def match_requirements(
    llm: SupportsStructured,
    items: list[ResumeItem],
    facts: list[ConfirmedFact],
    requirements: list[str],
    jd_text: str,
) -> tuple[list[RequirementMatch], int]:
    """FR-220 to FR-224. ONE LLM call, then the checks.

    `requirements` is the user-edited list and is AUTHORITATIVE (FR-211). It is
    never re-extracted from `jd_text`, which is passed only as context for judging
    what a requirement means.
    """
    proposed = await llm.structured(
        system=MATCH_SYSTEM,
        user=match_prompt(items=items, facts=facts, requirements=requirements, jd_text=jd_text),
        schema=ProposedMatches,
        effort="medium",
    )
    known_ids = {item.id for item in items} | {fact.id for fact in facts}
    return apply_match_checks(proposed.matches, requirements, known_ids)


async def run_matching(session: SessionState, *, llm: SupportsStructured) -> list[RequirementMatch]:
    """Match, then commit (business-logic-model.md §4.1).

    ON SUCCESS ONLY. A failed re-run leaves `matches` and `questions` exactly as
    they were, because destroying a good previous run on a 502 would punish the
    user for the model's failure -- so the LLM call completes before anything is
    touched.
    """
    if not session.requirements:
        raise InvalidInputError(_NO_REQUIREMENTS)

    matches, dropped = await match_requirements(
        llm,
        session.resume_items,
        session.facts,
        session.requirements,
        session.jd_text or "",
    )

    # Questions were generated against the PREVIOUS statuses. A requirement that
    # was not_found and is now found would otherwise keep a question that Q4
    # would reject if generated fresh, so clearing is the only state that cannot
    # be internally inconsistent. The facts carry the answers (MI-11), which is
    # what makes clearing safe.
    _clear_derived(session)
    session.matches = matches
    session.mark_generated("matches")
    # Team addition 2026-12-16: suggestions and the cover letter were built FROM
    # the old matches. Only results that exist are marked (FR-903.2).
    session.mark_dependents_stale(changed="matches")

    log_event(
        LogEvent.matching_completed,
        session_id=session.session_id,
        count=len(matches),
        counts={**status_counts(matches), "dropped_evidence": dropped},
    )
    return matches


__all__ = [
    "MAX_REQUIREMENTS",
    "MAX_REQUIREMENT_CHARS",
    "apply_match_checks",
    "apply_requirement_edits",
    "extract_requirements",
    "match_requirements",
    "run_matching",
    "set_jd",
    "validate_jd_text",
]
