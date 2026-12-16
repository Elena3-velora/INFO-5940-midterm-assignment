"""Suggestion models, including the SuggestionBatch withheld count (FR-430)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SuggestionStatus = Literal["pending", "accepted", "rejected", "edited"]
#: Set by code, never by the model (FR-411): "jd" when the bullet is evidence for
#: a requirement, "wording" otherwise.
SuggestionGroup = Literal["jd", "wording"]

#: The model's reason is shown to the user; longer text is cut (Unit 3 design 2.3).
MAX_RATIONALE_CHARS = 300


class Suggestion(BaseModel):
    """A proposed rewrite of one bullet, with the sources that support it."""

    id: str
    original_id: str
    original_text: str
    proposed_text: str
    source_ids: list[str]
    rationale: str
    #: REQUIRED, no default (Unit 3 domain-entities 1): a default would let a
    #: caller forget it and every suggestion would land in one group unnoticed.
    group: SuggestionGroup
    status: SuggestionStatus = "pending"
    flags: list[str] = Field(default_factory=list)

    @field_validator("proposed_text")
    @classmethod
    def _proposed_non_empty(cls, v: str) -> str:
        # SG-6: an empty rewrite would erase the user's line on accept.
        if not v.strip():
            raise ValueError("proposed_text must not be empty (SG-6)")
        return v

    @field_validator("source_ids")
    @classmethod
    def _sources_non_empty(cls, v: list[str]) -> list[str]:
        # SG-1 / FR-423: empty source_ids is a rejected suggestion, not a valid one.
        if not v:
            raise ValueError("source_ids must be non-empty (FR-423)")
        return v

    @model_validator(mode="after")
    def _accepted_is_unflagged(self) -> Suggestion:
        # SG-4 / FR-431: a flagged suggestion is not acceptable as-is. The user must
        # edit it first, which re-runs verification (FR-432).
        if self.status == "accepted" and self.flags:
            raise ValueError("an accepted suggestion must have no flags (FR-431)")
        return self


class SuggestionBatch(BaseModel):
    """Suggestions plus the count withheld for being untraceable (FR-430).

    A bare list[Suggestion] cannot carry the withheld count, so the number of
    dropped candidates was unrepresentable before this type existed.
    """

    suggestions: list[Suggestion] = Field(default_factory=list)
    withheld_count: int = Field(default=0, ge=0)  # SG-5


class ProposedRewrite(BaseModel):
    """One rewrite as the model proposes it (Unit 3 decision 1).

    Separate from Suggestion so the model can never set id, status, flags or
    group. `source_ids` may be empty: code always adds the bullet itself (S5).
    """

    bullet_id: str
    proposed_text: str
    source_ids: list[str] = Field(default_factory=list)
    reason: str


class ProposedRewrites(BaseModel):
    """The structured output of the one suggestion call (NFR-405)."""

    rewrites: list[ProposedRewrite] = Field(default_factory=list)
