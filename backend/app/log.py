"""Logging (NFR-103, SECURITY-03, NFR Design P8).

NFR-103 permits session IDs, item IDs, counts and timings. It prohibits content.
`print()` is prohibited project-wide.

The `event` parameter is a CLOSED vocabulary and no parameter accepts free text,
so passing resume content is a type error rather than something a reviewer has to
notice. A unit needing a new event adds an enum member in a one-line diff.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from enum import StrEnum

logger = logging.getLogger("storywell")


class LogEvent(StrEnum):
    """Every event this application may log."""

    session_created = "session_created"
    session_expired = "session_expired"
    session_busy = "session_busy"
    resume_parsed = "resume_parsed"
    jd_received = "jd_received"
    llm_call_started = "llm_call_started"
    llm_call_succeeded = "llm_call_succeeded"
    llm_call_retried = "llm_call_retried"
    llm_call_failed = "llm_call_failed"
    llm_refusal_fallback = "llm_refusal_fallback"
    verification_run = "verification_run"
    suggestion_flagged = "suggestion_flagged"
    export_built = "export_built"
    export_blocked = "export_blocked"
    step_changed = "step_changed"

    # Unit 5 - Resume Pipeline, added 2026-12-16. The enum is closed by design
    # (Foundation Q: `event` is a fixed set, not free text), so a unit adds its
    # own members here rather than passing a string. Each records counts and
    # timings only, never content (NFR-103).
    resume_extracted = "resume_extracted"
    resume_replaced = "resume_replaced"
    grouping_fallback = "grouping_fallback"
    items_corrected = "items_corrected"
    contact_saved = "contact_saved"

    # Unit 2 - JD & Matching, added 2026-12-16.
    requirements_extracted = "requirements_extracted"
    requirements_edited = "requirements_edited"
    matching_completed = "matching_completed"
    questions_generated = "questions_generated"

    # Unit 3 - Suggestions & Verification, added 2026-12-16 (F6).
    suggestions_generated = "suggestions_generated"
    suggestion_decided = "suggestion_decided"
    suggestion_confirmed = "suggestion_confirmed"

    # Unit 4 - Cover Letter, added 2026-12-16 (F7).
    cover_letter_generated = "cover_letter_generated"
    cover_letter_paragraph_edited = "cover_letter_paragraph_edited"
    cover_letter_discarded = "cover_letter_discarded"


def log_event(
    event: LogEvent,
    *,
    session_id: str | None = None,
    item_id: str | None = None,
    count: int | None = None,
    chars: int | None = None,
    ms: int | None = None,
    counts: Mapping[str, int] | None = None,
) -> None:
    """Record one event. No parameter can carry user content.

    `counts` carries the several named figures a Unit 2 flow produces -- status
    counts, dropped evidence, defaulted questions -- without growing this
    signature once per unit. Its VALUES are typed `int`, so mypy refuses any
    attempt to log text through it, and its KEYS are developer-written literals
    at the call site, exactly like the parameter names above. Passing a value
    derived from user input is a type error, not a review finding.

    This is within Foundation's approved description of logging -- "session IDs,
    item IDs, counts and timings" (NFR-103) -- not an extension of it.
    """
    parts = [f"event={event.value}"]
    if session_id is not None:
        parts.append(f"session={session_id}")
    if item_id is not None:
        parts.append(f"item={item_id}")
    if count is not None:
        parts.append(f"count={count}")
    if chars is not None:
        parts.append(f"chars={chars}")
    if ms is not None:
        parts.append(f"ms={ms}")
    if counts:
        parts.extend(f"{name}={value}" for name, value in sorted(counts.items()))
    logger.info(" ".join(parts))
