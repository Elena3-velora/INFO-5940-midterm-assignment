"""Matching-side models: RequirementMatch, ConfirmedFact, FollowUpQuestion."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

MatchStatus = Literal["found", "needs_confirmation", "not_found"]

#: What has happened to a follow-up question. A closed set rather than a pair of
#: booleans: answered / no / skipped are mutually exclusive, and two booleans
#: would admit the combination that means nothing (Unit 2, decision 4).
QuestionState = Literal["unanswered", "answered", "no", "skipped"]


class ConfirmedFact(BaseModel):
    """A user's answer to a follow-up question, stored verbatim (FR-320)."""

    id: str
    question: str
    answer: str
    #: The requirement this fact was raised against (Unit 2, decision 4).
    #:
    #: OPTIONAL, and deliberately so: FR-330 creates a fact from a flagged
    #: *suggestion* on Unit 3's screen, where there is no requirement at all. A
    #: required field would force that caller to invent one.
    #:
    #: Text, not an index. Facts outlive the requirement list (a new JD replaces
    #: the list and keeps the facts), so an index could later point at a
    #: different requirement or at nothing. Two readers depend on this being an
    #: exact snapshot: the checklist's "You confirmed" (correction 1) and
    #: already_confirmed() (correction 2).
    requirement: str | None = None


class RequirementMatch(BaseModel):
    """One JD requirement and the evidence for it.

    An evidence_id may name a `kind == "heading"` item: a degree or job title is
    frequently the only evidence a requirement has. Headings are citable but never
    rewritable (FR-410 as amended 2026-12-16).
    """

    requirement: str
    status: MatchStatus
    evidence_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _evidence_invariant(self) -> RequirementMatch:
        # requirements.md section 7.1 / FR-222, FR-223.
        if self.status == "found" and not self.evidence_ids:
            raise ValueError("status 'found' requires non-empty evidence_ids (FR-223)")
        if self.status == "not_found" and self.evidence_ids:
            raise ValueError("status 'not_found' requires empty evidence_ids (FR-223)")
        return self


class FollowUpQuestion(BaseModel):
    """A question generated for a requirement that lacks evidence."""

    id: str
    requirement: str
    question: str
    state: QuestionState = "unanswered"
    #: The fact this question produced, if any. An AUDIT LINK, not a display
    #: source: the checklist reads "You confirmed" from ConfirmedFact.requirement
    #: instead (correction 1), because questions are cleared on a new JD, a
    #: requirement edit or a successful re-run while the facts survive. Its one
    #: remaining job is making the invariant below checkable on the question alone.
    fact_id: str | None = None

    @model_validator(mode="after")
    def _answered_iff_fact(self) -> FollowUpQuestion:
        # MI-6. `answered` and "has a fact" are the same statement, so the pair
        # cannot be allowed to disagree -- the same technique RequirementMatch
        # uses for FR-223.
        if (self.state == "answered") != (self.fact_id is not None):
            raise ValueError("state 'answered' and fact_id must agree (MI-6)")
        return self
