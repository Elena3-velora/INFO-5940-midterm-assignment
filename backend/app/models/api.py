"""Request and response models for the API layer."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.matching import ConfirmedFact, RequirementMatch
from app.models.resume import ContactInfo, EntryRef, ResumeItem
from app.models.suggestions import StyleChoice, Suggestion


class StaleFlags(BaseModel):
    matches: bool = False
    suggestions: bool = False
    cover_letter: bool = False


class SessionStateResponse(BaseModel):
    """The single read model returned by GET /api/sessions/{sid} (Q9).

    `writing_sample` is deliberately ABSENT: it is accepted on the way in and
    never echoed back (NFR-101). No feature needs to re-display it.

    `export_blocked` and `export_block_reasons` are computed server-side. The
    browser is never asked to decide whether export is permitted, because FR-904
    and FR-133 are safety properties and NFR-210 puts those on the server.
    """

    session_id: str
    current_step: int
    contact: ContactInfo
    resume_items: list[ResumeItem] = Field(default_factory=list)
    jd_text: str | None = None
    requirements: list[str] = Field(default_factory=list)
    matches: list[RequirementMatch] = Field(default_factory=list)
    facts: list[ConfirmedFact] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list)
    withheld_suggestion_count: int = 0
    cover_letter_body: str | None = None
    style: StyleChoice | None = None
    stale: StaleFlags = Field(default_factory=StaleFlags)
    export_blocked: bool = False
    export_block_reasons: list[str] = Field(default_factory=list)

    # Added 2026-12-16 with the team's approval (Unit 5 code-plan review). Both
    # belong on the single read model rather than on a per-unit response: the
    # shell stores every mutation result in one SessionStateResponse slot, and a
    # reload goes through GET, so a field missing here is a field lost on reload.
    #: Live headings in document order - the FR-134 "Move to" list (RI-6).
    entries: list[EntryRef] = Field(default_factory=list)
    #: The FR-120 fallback fired. STORED, not derived: "every item is `other`" is
    #: also what a genuinely unstructured resume looks like, so deriving it would
    #: show a failure notice to a user whose parse succeeded.
    grouping_failed: bool = False


class CreateSessionResponse(BaseModel):
    session_id: str


class SetStepRequest(BaseModel):
    """FR-905: persist the wizard step so a reload restores the user's position."""

    step: int = Field(ge=1, le=9)  # FR-902: nine steps


class ResumeItemEdit(BaseModel):
    op: Literal["edit", "merge", "split", "delete"]
    item_ids: list[str]
    text: str | None = None


class RequirementEdit(BaseModel):
    op: Literal["add", "edit", "delete"]
    index: int | None = None
    text: str | None = None


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody
