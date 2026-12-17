"""Session store and session state (Functional Design section 2 and 3).

Holds all per-session state in memory with TTL-based expiry (FR-103), and owns
the staleness rule from FR-903/904.

Nothing here is written to disk (NFR-102). Restarting the server clears
everything, which is the privacy promise made in US-FOUNDATION-03.
"""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from app.config import SESSION_TTL_SECONDS
from app.errors import InvalidInputError, SessionNotFound, StaleResultError
from app.log import LogEvent, log_event
from app.models import (
    ConfirmedFact,
    ContactInfo,
    CoverLetter,
    EntryRef,
    FollowUpQuestion,
    RequirementMatch,
    ResumeItem,
    SessionStateResponse,
    StaleFlags,
    Suggestion,
)

StaleFlag = Literal["matches", "suggestions", "cover_letter"]
ChangeKind = Literal["resume", "requirements", "suggestion_decision", "confirmed_fact", "matches"]

#: Changes that invalidate only the cover letter (FR-903.1).
_LETTER_ONLY: frozenset[ChangeKind] = frozenset({"suggestion_decision", "confirmed_fact"})
_ALL_FLAGS: frozenset[str] = frozenset({"matches", "suggestions", "cover_letter"})

#: Export block reasons, shown word for word on step 9 and in the 409 (Unit 6 D-7).
MATCHES_STALE_REASON = "Matches are out of date."
SUGGESTIONS_STALE_REASON = "Suggestions are out of date."
NAME_REQUIRED_REASON = "Your name is required before export."
LETTER_STALE_REASON = "Your cover letter is out of date."
#: Unit 4 D-4.
LETTER_FLAGGED_REASON = "Your cover letter has warnings to resolve."

MIN_STEP = 1
MAX_STEP = 9  # FR-902: nine steps


def _utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class SessionState:
    """Everything one session holds (FR-102)."""

    session_id: str
    last_touched: datetime
    current_step: int = 1

    contact: ContactInfo = field(default_factory=ContactInfo)
    resume_items: list[ResumeItem] = field(default_factory=list)
    jd_text: str | None = None
    requirements: list[str] = field(default_factory=list)
    matches: list[RequirementMatch] = field(default_factory=list)
    facts: list[ConfirmedFact] = field(default_factory=list)
    questions: list[FollowUpQuestion] = field(default_factory=list)
    suggestions: list[Suggestion] = field(default_factory=list)
    withheld_suggestion_count: int = 0
    #: Replaced `cover_letter_body: str` 2026-12-16 (Unit 4 F1, decision 5).
    cover_letter: CoverLetter | None = None
    #: The FR-120 fallback produced the current items (Unit 5). Stored rather
    #: than derived: an all-`other` item list is also what a genuinely
    #: unstructured resume parses to, so deriving this would warn a user whose
    #: parse in fact succeeded. Added 2026-12-16 with the team's approval.
    grouping_failed: bool = False

    # Staleness bookkeeping. A flag is "absent" until its result is generated.
    _generated: set[str] = field(default_factory=set)
    _stale: set[str] = field(default_factory=set)

    # Monotonic ID counters, never reset (Q1).
    _counters: dict[str, int] = field(default_factory=dict)
    #: IDs that existed and no longer do. Never reused - the core PR-1 property.
    _retired: set[str] = field(default_factory=set)

    # --- IDs ---------------------------------------------------------------

    def next_id(self, prefix: str) -> str:
        """Allocate the next ID for a prefix. Monotonic, never reset."""
        self._counters[prefix] = self._counters.get(prefix, 0) + 1
        return f"{prefix}{self._counters[prefix]}"

    def next_bullet_id(self, entry_id: str) -> str:
        """Bullet IDs are per-entry and never reset, even after a delete."""
        key = f"{entry_id}.b"
        self._counters[key] = self._counters.get(key, 0) + 1
        return f"{entry_id}.b{self._counters[key]}"

    def retire_ids(self, *ids: str) -> None:
        """Mark IDs as gone. A retired ID is never reissued (P-ID-2)."""
        self._retired.update(ids)

    @property
    def retired_ids(self) -> frozenset[str]:
        return frozenset(self._retired)

    def live_ids(self) -> set[str]:
        """Every ID a suggestion may legitimately cite as a source."""
        return {i.id for i in self.resume_items} | {f.id for f in self.facts}

    # --- Wizard position (FR-905) ------------------------------------------

    def set_current_step(self, step: int) -> None:
        """Persist the wizard step so a reload restores the user's position.

        Deliberately does NOT call mark_dependents_stale(): navigation is not a
        content change. Routing it through staleness would invalidate every
        dependent result each time the user pressed Back, inverting FR-903.
        """
        if not MIN_STEP <= step <= MAX_STEP:
            raise InvalidInputError(f"Step must be between {MIN_STEP} and {MAX_STEP}.")
        self.current_step = step
        log_event(LogEvent.step_changed, session_id=self.session_id, count=step)

    # --- Staleness (FR-903, FR-903.1, FR-903.2) ----------------------------

    def mark_generated(self, flag: StaleFlag) -> None:
        """A result now exists and is current."""
        self._generated.add(flag)
        self._stale.discard(flag)

    def mark_dependents_stale(self, *, changed: ChangeKind) -> None:
        """Mark every result that `changed` invalidates - if it exists."""
        if changed == "matches":
            # Unit 2 team addition, 2026-12-16: a successful re-run of matching
            # invalidates what was built FROM the old matches, and nothing else.
            # `matches` itself is deliberately absent -- the operation doing the
            # marking is the one that just refreshed it.
            targets: frozenset[str] = _MATCH_TARGETS
        elif changed in _LETTER_ONLY:
            targets = _LETTER_ONLY_TARGETS
        else:
            targets = _ALL_FLAGS
        # The intersection IS FR-903.2: a result that was never generated is
        # never marked, so a user is never blocked by a result they never asked for.
        self._stale |= targets & self._generated

    def clear_stale(self, flag: StaleFlag) -> None:
        self._stale.discard(flag)

    def require_fresh(self, *flags: StaleFlag) -> None:
        """Raise if any named result is out of date (Q7 = A)."""
        stale = [f for f in flags if f in self._stale]
        if stale:
            raise StaleResultError(f"Please regenerate {', '.join(stale)} first.")

    @property
    def stale_flags(self) -> StaleFlags:
        return StaleFlags(
            matches="matches" in self._stale,
            suggestions="suggestions" in self._stale,
            cover_letter="cover_letter" in self._stale,
        )

    def is_stale(self, flag: StaleFlag) -> bool:
        return flag in self._stale

    def discard_generated(self, flag: StaleFlag) -> None:
        """The result no longer exists: neither generated nor stale (Unit 4 F4).

        Used only by "Remove letter" (D-5). A removed letter must not block
        export as stale, and must not be marked stale by a later change, which
        FR-903.2 guarantees once the flag is no longer in `_generated`.
        """
        self._generated.discard(flag)
        self._stale.discard(flag)

    def is_generated(self, flag: StaleFlag) -> bool:
        return flag in self._generated

    # --- Export gating (FR-904, FR-133, FR-808) -----------------------------

    def export_block_reasons(self) -> list[str]:
        """What blocks EVERY export, computed server-side (NFR-210, FR-810).

        SPLIT 2026-12-17 (Unit 6 F2, decision 6): letter problems used to be in
        this list, so a stale or flagged letter blocked a resume-only export.
        They are now in letter_export_block_reasons(). Texts reworded (D-7).
        """
        reasons: list[str] = []
        if "matches" in self._stale:
            reasons.append(MATCHES_STALE_REASON)
        if "suggestions" in self._stale:
            reasons.append(SUGGESTIONS_STALE_REASON)
        if not self.contact.has_name:
            reasons.append(NAME_REQUIRED_REASON)
        return reasons

    def letter_export_block_reasons(self) -> list[str]:
        """What blocks only exports that INCLUDE the letter (FR-708, FR-810)."""
        reasons: list[str] = []
        if "cover_letter" in self._stale:
            reasons.append(LETTER_STALE_REASON)
        # Unit 4 D-4: a flagged letter blocks, the same rule as the step 8 gate.
        if self.cover_letter is not None and any(p.flags for p in self.cover_letter.paragraphs):
            reasons.append(LETTER_FLAGGED_REASON)
        return reasons

    @property
    def export_blocked(self) -> bool:
        return bool(self.export_block_reasons())

    @property
    def pending_suggestion_count(self) -> int:
        """FR-808: pending suggestions are a notice, never a block."""
        return sum(1 for s in self.suggestions if s.status == "pending")

    # --- Read model ---------------------------------------------------------

    def entries(self) -> list[EntryRef]:
        """Live headings in document order - the FR-134 "Move to" list (RI-6).

        Computed here, not in the browser, so the list can never offer a heading
        the server has retired.

        `id` is the ENTRY id (`exp1`), not the heading item's id (`exp1.h`).
        FIXED 2026-12-16 (Unit 5 Step 8): it was the item's. The browser sends
        this value back as `to_entry_id`, which _move() matches against
        `item.entry_id`, so every move from the UI would have failed 422 with
        "That heading no longer exists" -- the two halves of FR-134 disagreed
        about what an entry is called. Caught by test_entries_lists_the_live_headings.
        """
        return [
            EntryRef(id=item.entry_id, heading_text=item.text, section=item.section)
            for item in self.resume_items
            if item.kind == "heading" and item.entry_id is not None
        ]

    def to_response(self) -> SessionStateResponse:
        # Local import: services.shared imports this module for its types.
        from app.services.export_layout import export_preview
        from app.services.shared import build_final_resume_content

        final_items = build_final_resume_content(self)
        return SessionStateResponse(
            session_id=self.session_id,
            current_step=self.current_step,
            contact=self.contact,
            resume_items=list(self.resume_items),
            jd_text=self.jd_text,
            requirements=list(self.requirements),
            matches=list(self.matches),
            facts=list(self.facts),
            questions=list(self.questions),
            suggestions=list(self.suggestions),
            withheld_suggestion_count=self.withheld_suggestion_count,
            cover_letter=self.cover_letter,
            final_resume_items=final_items,
            stale=self.stale_flags,
            export_blocked=self.export_blocked,
            export_block_reasons=self.export_block_reasons(),
            letter_export_block_reasons=self.letter_export_block_reasons(),
            export_preview=export_preview(self.contact, final_items, self.cover_letter),
            entries=self.entries(),
            grouping_failed=self.grouping_failed,
            suggestions_generated=self.is_generated("suggestions"),
        )


_LETTER_ONLY_TARGETS: frozenset[str] = frozenset({"cover_letter"})
#: What a fresh set of matches invalidates (Unit 2 team addition).
_MATCH_TARGETS: frozenset[str] = frozenset({"suggestions", "cover_letter"})


class SessionStore:
    """In-memory sessions with lazy expiry (FR-103) and per-session locks (NFR-310)."""

    def __init__(
        self,
        clock: Callable[[], datetime] = _utcnow,
        ttl_seconds: int = SESSION_TTL_SECONDS,
    ) -> None:
        self._clock = clock
        self._ttl = ttl_seconds
        self._sessions: dict[str, SessionState] = {}
        # Co-located with the session so eviction can never strand a lock.
        self._locks: dict[str, asyncio.Lock] = {}

    def create(self) -> SessionState:
        self.expire_inactive()
        # FR-101, X-5: 128 bits of CSPRNG output. Settled; not re-decided here.
        sid = secrets.token_urlsafe(16)
        state = SessionState(session_id=sid, last_touched=self._clock())
        self._sessions[sid] = state
        self._locks[sid] = asyncio.Lock()
        log_event(LogEvent.session_created, session_id=sid)
        return state

    def get(self, session_id: str) -> SessionState:
        """Return a live session, refreshing its timer (team's instruction)."""
        self.expire_inactive()
        state = self._sessions.get(session_id)
        if state is None:
            raise SessionNotFound()
        state.last_touched = self._clock()
        return state

    def get_with_lock(self, session_id: str) -> tuple[SessionState, asyncio.Lock]:
        """Return a live session and its mutation lock (NFR-310, P5)."""
        state = self.get(session_id)
        return state, self._locks[session_id]

    def expire_inactive(self) -> None:
        """Sweep lapsed sessions. Called on every create() and get(); no background task."""
        now = self._clock()
        lapsed = [
            sid
            for sid, s in self._sessions.items()
            if (now - s.last_touched).total_seconds() > self._ttl
        ]
        for sid in lapsed:
            self._evict(sid)

    def _evict(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
        # The lock dies with the session: one lifecycle, so no lock is stranded.
        self._locks.pop(session_id, None)
        log_event(LogEvent.session_expired, session_id=session_id)

    # --- Introspection, for tests and the expiry sweep ----------------------

    def __len__(self) -> int:
        return len(self._sessions)

    def has_lock(self, session_id: str) -> bool:
        return session_id in self._locks

    def session_ids(self) -> Iterable[str]:
        return tuple(self._sessions)


#: The process-wide store. Single uvicorn worker is load-bearing: with more than
#: one worker, requests land on a process that has never seen the session.
store = SessionStore()
