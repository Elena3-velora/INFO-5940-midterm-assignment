"""Matching-side models: RequirementMatch, ConfirmedFact, FollowUpQuestion."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

MatchStatus = Literal["found", "needs_confirmation", "not_found"]


class ConfirmedFact(BaseModel):
    """A user's answer to a follow-up question, stored verbatim (FR-320)."""

    id: str
    question: str
    answer: str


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
