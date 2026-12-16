"""Suggestion models, including the SuggestionBatch withheld count (FR-430)."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SuggestionStatus = Literal["pending", "accepted", "rejected", "edited"]


class StyleChoice(StrEnum):
    natural = "natural"
    professional = "professional"
    keep_my_voice = "keep_my_voice"


class Suggestion(BaseModel):
    """A proposed rewrite of one bullet, with the sources that support it."""

    id: str
    original_id: str
    original_text: str
    proposed_text: str
    source_ids: list[str]
    rationale: str
    status: SuggestionStatus = "pending"
    flags: list[str] = Field(default_factory=list)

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
