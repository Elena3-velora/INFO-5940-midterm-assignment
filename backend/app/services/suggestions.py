"""Rewrite suggestions (Unit 3; business-logic-model.md sections 2 to 4).

The LLM proposes; deterministic code verifies (PR-1.6). One call generates every
rewrite (NFR-405); everything after it -- the S1 to S7 pipeline, the group, the
order, the decisions and the confirm re-check -- is plain code.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Final, Literal

from app.errors import InvalidInputError, StaleResultError
from app.llm.client import SupportsStructured
from app.llm.prompts.suggestions import SUGGEST_SYSTEM, suggest_prompt
from app.log import LogEvent, log_event
from app.models import (
    ConfirmedFact,
    ProposedRewrite,
    ProposedRewrites,
    RequirementMatch,
    ResumeItem,
    Suggestion,
    SuggestionBatch,
)
from app.models.api import MAX_EDIT_CHARS
from app.models.suggestions import MAX_RATIONALE_CHARS
from app.services.shared import create_confirmed_fact
from app.store import SessionState
from app.verification import INVALID_SOURCE_IDS, extract_jd_terms, verify_suggestion

SUGGESTION_PREFIX: Final = "sug"
MAX_PROPOSED_CHARS: Final = MAX_EDIT_CHARS  # S2: the same 1,000 a user edit may have

_NO_MATCHES = "Please check your requirements first."
# business-rules.md section 2: shown to the user as written (NFR-804).
MSG_GONE = "That suggestion no longer exists. Please reload."
MSG_EDIT_FIRST = "Please edit this suggestion before accepting it."
MSG_EDIT_EMPTY = "Please type your version of this line."
MSG_EDIT_LONG = "Please keep this line under 1,000 characters."
MSG_FLAGGED_UNCHANGED = "Please change the flagged part, or reject this suggestion."
MSG_NOTHING_TO_CONFIRM = "This suggestion has no warning to confirm."
MSG_ANSWER_EMPTY = "Please tell us what makes this true."
MSG_ANSWER_LONG = "Please keep your answer under 1,000 characters."
MAX_ANSWER_CHARS: Final = 1_000  # A6
MAX_QUESTION_CHARS: Final = 500

Decision = Literal["accept", "reject", "edit"]


def same_text(a: str, b: str) -> bool:
    """Equal after collapsing whitespace and case-folding.

    Used by S3 and by rule E4, so a case-only or spacing-only change is never a
    "change" in either place.
    """
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def build_known(items: Sequence[ResumeItem], facts: Sequence[ConfirmedFact]) -> dict[str, str]:
    """ID -> text for every live item (headings included) and every fact.

    A fact contributes its ANSWER only, never its question (business-rules.md
    section 1): a confirm-created fact's question contains the proposed text
    itself, so including it would let a suggestion support its own claim.
    """
    known = {item.id: item.text for item in items}
    known.update({fact.id: fact.answer for fact in facts})
    return known


def _in_scope(source_id: str, bullet: ResumeItem, entry_of: dict[str, str | None]) -> bool:
    """S5b (team correction 1): may this live source support this bullet?

    A bullet inside an entry may cite only its own entry's items and confirmed
    facts; an entry-less item (a skills line) may cite any live item.
    """
    if bullet.entry_id is None or source_id not in entry_of:
        return True  # entry-less bullet, or a fact
    return entry_of[source_id] == bullet.entry_id


def apply_suggestion_checks(
    rewrites: Sequence[ProposedRewrite],
    *,
    items: Sequence[ResumeItem],
    matches: Sequence[RequirementMatch],
    facts: Sequence[ConfirmedFact],
    jd_terms: frozenset[str],
    next_id: Callable[[], str],
) -> tuple[list[Suggestion], int, dict[str, int]]:
    """The S1 to S7 pipeline (business-logic-model.md section 2.3).

    Returns (suggestions in document order, withheld count, dropped counts).
    Pure apart from `next_id`, which is only called for a survivor.
    """
    position = {item.id: n for n, item in enumerate(items)}
    bullets = {item.id: item for item in items if item.kind == "bullet"}
    entry_of = {item.id: item.entry_id for item in items}
    known = build_known(items, facts)
    evidence = {eid for match in matches for eid in match.evidence_ids}
    dropped = {"unknown_bullet": 0, "bad_text": 0, "unchanged": 0, "duplicate": 0}

    seen: set[str] = set()
    survivors: list[Suggestion] = []
    withheld = 0
    for rewrite in rewrites:
        bullet = bullets.get(rewrite.bullet_id)
        if bullet is None:  # S1: unknown, retired, or a heading
            dropped["unknown_bullet"] += 1
            continue
        proposed = rewrite.proposed_text.strip()
        if not 1 <= len(proposed) <= MAX_PROPOSED_CHARS:  # S2
            dropped["bad_text"] += 1
            continue
        if same_text(proposed, bullet.text):  # S3
            dropped["unchanged"] += 1
            continue
        if bullet.id in seen:  # S4: the first survivor per bullet wins
            dropped["duplicate"] += 1
            continue
        seen.add(bullet.id)

        sources = list(dict.fromkeys([*rewrite.source_ids, bullet.id]))  # S5
        sources = [s for s in sources if s not in known or _in_scope(s, bullet, entry_of)]  # S5b
        flags = verify_suggestion(proposed, sources, known, jd_terms=jd_terms)  # S6
        if INVALID_SOURCE_IDS in flags:  # S7
            withheld += 1
            continue
        survivors.append(
            Suggestion(
                id=next_id(),
                original_id=bullet.id,
                original_text=bullet.text,
                proposed_text=proposed,
                source_ids=sources,
                rationale=rewrite.reason.strip()[:MAX_RATIONALE_CHARS],
                group="jd" if bullet.id in evidence else "wording",
                flags=flags,
            )
        )
    survivors.sort(key=lambda s: position[s.original_id])
    return survivors, withheld, dropped


def jd_terms_for(session: SessionState) -> frozenset[str]:
    return extract_jd_terms(session.jd_text or "", session.requirements)


async def generate_suggestions(llm: SupportsStructured, session: SessionState) -> SuggestionBatch:
    """FR-401, FR-410 to FR-413, FR-420 to FR-424, FR-430, FR-440 (regenerate).

    ONE call at `high` effort. The session is written only after the call
    returns (P6): a failed call leaves the previous suggestions and decisions
    exactly as they were.
    """
    if not session.is_generated("matches"):  # G1
        raise StaleResultError(_NO_MATCHES)
    session.require_fresh("matches")  # G2

    items = list(session.resume_items)
    facts = list(session.facts)
    matches = list(session.matches)
    rewrites: list[ProposedRewrite] = []
    if any(item.kind == "bullet" for item in items):  # G3: no bullets, no call
        proposed = await llm.structured(
            system=SUGGEST_SYSTEM,
            user=suggest_prompt(items=items, matches=matches, facts=facts),
            schema=ProposedRewrites,
            effort="high",  # NFR-306: rewriting
        )
        rewrites = proposed.rewrites

    suggestions, withheld, dropped = apply_suggestion_checks(
        rewrites,
        items=items,
        matches=matches,
        facts=facts,
        jd_terms=jd_terms_for(session),
        next_id=lambda: session.next_id(SUGGESTION_PREFIX),
    )

    # Commit. Nothing below awaits (P6).
    session.retire_ids(*(s.id for s in session.suggestions))
    session.suggestions = suggestions
    session.withheld_suggestion_count = withheld
    session.mark_generated("suggestions")
    session.mark_dependents_stale(changed="suggestion_decision")  # cover letter only

    log_event(
        LogEvent.suggestions_generated,
        session_id=session.session_id,
        count=len(suggestions),
        counts={
            **dropped,
            "withheld": withheld,
            "flagged": sum(1 for s in suggestions if s.flags),
            "jd": sum(1 for s in suggestions if s.group == "jd"),
        },
    )
    return SuggestionBatch(suggestions=suggestions, withheld_count=withheld)


def _find(session: SessionState, suggestion_id: str) -> int:
    """E2 then E1: suggestions must be current, and the ID must name one."""
    session.require_fresh("suggestions")
    for index, suggestion in enumerate(session.suggestions):
        if suggestion.id == suggestion_id:
            return index
    raise InvalidInputError(MSG_GONE)


def _edited(current: Suggestion, text: str | None) -> Suggestion:
    """E3 and E4. The user's words are confirmed by authorship (FR-441)."""
    typed = (text or "").strip()
    if not typed:
        raise InvalidInputError(MSG_EDIT_EMPTY)
    if len(typed) > MAX_EDIT_CHARS:
        raise InvalidInputError(MSG_EDIT_LONG)
    if current.flags and same_text(typed, current.proposed_text):
        raise InvalidInputError(MSG_FLAGGED_UNCHANGED)
    # D-8: the edit replaces the proposal; the model's text is not kept.
    return current.model_copy(update={"proposed_text": typed, "flags": [], "status": "edited"})


def decide_suggestion(
    session: SessionState, suggestion_id: str, decision: Decision, edited_text: str | None
) -> Suggestion:
    """FR-431, FR-440, FR-441. Any decision may follow any other (decision 8)."""
    index = _find(session, suggestion_id)
    current = session.suggestions[index]
    if decision == "accept":
        if current.flags:  # A1 / FR-431
            raise InvalidInputError(MSG_EDIT_FIRST)
        updated = current.model_copy(update={"status": "accepted"})
    elif decision == "reject":  # R1
        updated = current.model_copy(update={"status": "rejected"})
    else:
        updated = _edited(current, edited_text)

    if updated != current:  # D-7: a decision that changes nothing marks nothing
        session.suggestions[index] = updated
        session.mark_dependents_stale(changed="suggestion_decision")  # FR-903.1
    log_event(LogEvent.suggestion_decided, session_id=session.session_id, item_id=suggestion_id)
    return updated


def confirm_flagged_suggestion_fact(
    session: SessionState, suggestion_id: str, supporting_detail: str
) -> Suggestion:
    """FR-330 to FR-333, FR-432. Synchronous: re-verification is deterministic.

    Every check runs BEFORE the fact is created, so a refused request changes
    nothing. Only the named suggestion is re-checked (FR-331); its status is
    left alone, and its flags are replaced by the re-check, so some may remain.
    A plain "yes" names no tool, number or verb, so it cannot clear a flag.
    """
    index = _find(session, suggestion_id)  # C0
    current = session.suggestions[index]
    if not current.flags:  # C1
        raise InvalidInputError(MSG_NOTHING_TO_CONFIRM)
    if not supporting_detail.strip():  # C2
        raise InvalidInputError(MSG_ANSWER_EMPTY)
    if len(supporting_detail) > MAX_ANSWER_CHARS:
        raise InvalidInputError(MSG_ANSWER_LONG)

    fact = create_confirmed_fact(  # stores the answer verbatim; marks the cover letter
        session,
        question=f"Is this true? {current.proposed_text}"[:MAX_QUESTION_CHARS],
        answer=supporting_detail,
    )
    sources = [*current.source_ids, fact.id]  # FR-332
    flags = verify_suggestion(  # FR-331: this suggestion only
        current.proposed_text,
        sources,
        build_known(session.resume_items, session.facts),
        jd_terms=jd_terms_for(session),
    )
    updated = current.model_copy(update={"source_ids": sources, "flags": flags})
    session.suggestions[index] = updated
    log_event(
        LogEvent.suggestion_confirmed,
        session_id=session.session_id,
        item_id=suggestion_id,
        count=len(flags),
    )
    return updated


__all__ = [
    "SUGGESTION_PREFIX",
    "confirm_flagged_suggestion_fact",
    "decide_suggestion",
    "apply_suggestion_checks",
    "build_known",
    "generate_suggestions",
    "jd_terms_for",
    "same_text",
]
