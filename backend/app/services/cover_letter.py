"""Cover letter (Unit 4; cover-letter business-logic-model.md and business-rules.md).

The LLM writes 3 or 4 paragraphs with source IDs; deterministic code checks the
shape, removes unknown source IDs, flags unsupported claims and format problems,
and stores the letter only after the call has returned (P6). Edits and removal
are plain code.

This module imports no other slice's service (unit-of-work.md): the JD terms
come straight from app.verification, and `same_text` lives in services.shared.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Final

from app.errors import InvalidInputError, LLMError, StaleResultError
from app.llm.client import SupportsStructured
from app.llm.prompts.cover_letter import LETTER_SYSTEM, letter_prompt
from app.log import LogEvent, log_event
from app.models import (
    ConfirmedFact,
    CoverLetter,
    CoverLetterParagraph,
    ProposedLetter,
    ProposedParagraph,
    ResumeItem,
)
from app.models.cover_letter import (
    MAX_PARAGRAPH_CHARS,
    MAX_PARAGRAPHS,
    MIN_PARAGRAPHS,
    PARAGRAPH_PREFIX,
)
from app.services.shared import build_final_resume_content, same_text
from app.store import SessionState
from app.verification import check_paragraph, extract_jd_terms, find_unsupported_terms

# business-rules.md section 1, shown as written (NFR-804).
MSG_NO_MATCHES: Final = "Please check your requirements first."
MSG_NO_SUGGESTIONS: Final = "Please review the suggestions first."
# Section 4.
MSG_PARAGRAPH_GONE: Final = "That paragraph no longer exists. Please reload."
MSG_LETTER_STALE: Final = "Your letter is out of date. Please regenerate it first."
MSG_PARAGRAPH_EMPTY: Final = "Please type your version of this paragraph."
MSG_FLAGGED_UNCHANGED: Final = "Please change the flagged part, or regenerate the letter."


def _clean_optional(value: str | None) -> str | None:
    """G5: stripped; blank means not typed."""
    stripped = (value or "").strip()
    return stripped or None


def build_letter_known(final_items: list[ResumeItem], facts: list[ConfirmedFact]) -> dict[str, str]:
    """ID -> text: final resume text for items, the ANSWER only for facts (L4).

    Requirements are never in here (CL-9).
    """
    known = {item.id: item.text for item in final_items}
    known.update({fact.id: fact.answer for fact in facts})
    return known


def skills_lines(final_items: list[ResumeItem]) -> list[tuple[str, str]]:
    """(id, text) of every entry-less skills line, in document order (L3a)."""
    return [
        (item.id, item.text)
        for item in final_items
        if item.section == "skills" and item.entry_id is None
    ]


def add_skills_sources(
    text: str,
    source_ids: list[str],
    source_texts: list[str],
    lines: list[tuple[str, str]],
    jd_terms: frozenset[str],
) -> list[tuple[str, str]]:
    """L3a: the skills lines to add as sources, for tools the paragraph names.

    A line is added only if it supports a tool that is still unsupported, so a
    tool already on a cited line, or on a line added earlier, adds nothing. The
    lines are for the term check only; the caller never passes them to the
    number or verb checks.
    """
    added: list[tuple[str, str]] = []
    missing = find_unsupported_terms(text, source_texts, jd_terms)
    for line_id, line_text in lines:
        if not missing:
            break
        if line_id in source_ids:
            continue
        still = find_unsupported_terms(
            text, [*source_texts, *(t for _, t in added), line_text], jd_terms
        )
        if len(still) < len(missing):
            added.append((line_id, line_text))
            missing = still
    return added


def _word_count(paragraphs: list[CoverLetterParagraph]) -> int:
    return sum(len(p.text.split()) for p in paragraphs)


def check_letter(
    proposed: ProposedLetter,
    *,
    known: dict[str, str],
    extras: list[str],
    jd_terms: frozenset[str],
    next_id: Callable[[], str],
    skills: list[tuple[str, str]] | None = None,
) -> tuple[list[CoverLetterParagraph], int]:
    """L1 to L6, with L3a when `skills` (entry-less skills lines) is given.

    Returns the paragraphs and the number of removed source IDs.

    Raises LLMError for a wrong shape (L1, L2, D-2): nothing partial is shown.
    """
    raw: list[ProposedParagraph] = proposed.paragraphs
    if not MIN_PARAGRAPHS <= len(raw) <= MAX_PARAGRAPHS:  # L1
        raise LLMError(f"cover letter had {len(raw)} paragraphs")
    texts = [p.text.strip() for p in raw]
    if any(not t or len(t) > MAX_PARAGRAPH_CHARS for t in texts):  # L2
        raise LLMError("cover letter paragraph empty or too long")

    removed = 0
    paragraphs: list[CoverLetterParagraph] = []
    for text, p in zip(texts, raw, strict=True):
        source_ids: list[str] = []
        for source_id in p.source_ids:  # L3: dedupe, drop unknown
            if source_id not in known:
                removed += 1
            elif source_id not in source_ids:
                source_ids.append(source_id)
        source_texts = [known[i] for i in source_ids] + extras  # decision 4
        added = add_skills_sources(text, source_ids, source_texts, skills or [], jd_terms)  # L3a
        paragraphs.append(
            CoverLetterParagraph(
                id=next_id(),
                text=text,
                source_ids=source_ids + [line_id for line_id, _ in added],
                flags=check_paragraph(  # L4, L5, L6
                    text, source_texts, jd_terms, tool_sources=[t for _, t in added]
                ),
            )
        )
    return paragraphs, removed


async def draft_cover_letter(
    llm: SupportsStructured,
    session: SessionState,
    company: str | None,
    role_title: str | None,
    *,
    today: Callable[[], date] = date.today,
) -> CoverLetter:
    """FR-701 to FR-704, FR-707, FR-709. ONE call at `high` effort (NFR-306).

    `today` returns the LOCAL date put in the prompt (FR-709). The route uses
    the default; tests pass a fixed date. The model is never asked for it.

    The session is written only after the call returns (P6): a failed call, or a
    letter of the wrong shape, leaves the previous letter exactly as it was.
    """
    if not session.is_generated("matches"):  # G1
        raise StaleResultError(MSG_NO_MATCHES)
    if not session.is_generated("suggestions"):  # G2
        raise StaleResultError(MSG_NO_SUGGESTIONS)
    session.require_fresh("matches", "suggestions")  # G3

    company = _clean_optional(company)  # G5
    role_title = _clean_optional(role_title)
    final_items = build_final_resume_content(session)
    facts = list(session.facts)
    matches = list(session.matches)

    proposed = await llm.structured(
        system=LETTER_SYSTEM,
        user=letter_prompt(
            today=today(),
            final_items=final_items,
            matches=matches,
            facts=facts,
            company=company,
            role_title=role_title,
        ),
        schema=ProposedLetter,
        effort="high",
    )

    known = build_letter_known(final_items, facts)
    extras = [t for t in (company, role_title) if t]
    jd_terms = extract_jd_terms(session.jd_text or "", session.requirements)

    # check_letter() raises on a bad shape before drawing any ID, so a rejected
    # letter spends no IDs and changes nothing.
    paragraphs, removed = check_letter(
        proposed,
        known=known,
        extras=extras,
        jd_terms=jd_terms,
        next_id=lambda: session.next_id(PARAGRAPH_PREFIX),
        skills=skills_lines(final_items),
    )
    letter = CoverLetter(paragraphs=paragraphs, company=company, role_title=role_title)

    # Commit. Nothing below awaits (P6).
    if session.cover_letter is not None:
        session.retire_ids(*(p.id for p in session.cover_letter.paragraphs))
    session.cover_letter = letter
    session.mark_generated("cover_letter")

    log_event(
        LogEvent.cover_letter_generated,
        session_id=session.session_id,
        count=len(paragraphs),
        counts={
            "words": _word_count(paragraphs),
            "flagged": sum(1 for p in paragraphs if p.flags),
            "removed_source_ids": removed,
        },
    )
    return letter


def edit_letter_paragraph(
    session: SessionState, paragraph_id: str, text: str
) -> CoverLetterParagraph:
    """FR-706, E1 to E5. The user's words are confirmed by authorship.

    Every check runs before anything changes, so a refused edit changes nothing.
    Marks nothing stale (CL-7): nothing is built from the letter.
    """
    letter = session.cover_letter
    ids = [p.id for p in letter.paragraphs] if letter is not None else []
    if letter is None or paragraph_id not in ids:  # E1
        raise InvalidInputError(MSG_PARAGRAPH_GONE)
    index = ids.index(paragraph_id)
    if session.is_stale("cover_letter"):  # E2 (D-6)
        raise StaleResultError(MSG_LETTER_STALE)
    typed = text.strip()
    if not typed:  # E3; the 1,000 cap is the body model's
        raise InvalidInputError(MSG_PARAGRAPH_EMPTY)
    current = letter.paragraphs[index]
    if current.flags and same_text(typed, current.text):  # E4
        raise InvalidInputError(MSG_FLAGGED_UNCHANGED)

    updated = current.model_copy(update={"text": typed, "flags": [], "edited": True})  # E5
    paragraphs = list(letter.paragraphs)
    paragraphs[index] = updated
    session.cover_letter = letter.model_copy(update={"paragraphs": paragraphs})
    log_event(
        LogEvent.cover_letter_paragraph_edited,
        session_id=session.session_id,
        item_id=paragraph_id,
        counts={"cleared_flags": len(current.flags)},
    )
    return updated


def discard_cover_letter(session: SessionState) -> None:
    """FR-708, D-5: "Remove letter". Allowed even when out of date.

    Retires every paragraph ID; afterwards the letter is neither generated nor
    stale, so it blocks nothing. Removing when there is no letter changes nothing.
    """
    letter = session.cover_letter
    if letter is None:
        return
    session.retire_ids(*(p.id for p in letter.paragraphs))
    session.cover_letter = None
    session.discard_generated("cover_letter")
    log_event(
        LogEvent.cover_letter_discarded,
        session_id=session.session_id,
        count=len(letter.paragraphs),
    )
