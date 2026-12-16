"""Export models."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.cover_letter import CoverLetter
from app.models.resume import ContactInfo, ResumeItem


class ExportContent(BaseModel):
    """What the renderers receive.

    `cover_letter` replaced `cover_letter_body: str` on 2026-12-16 (Unit 4 F1).
    It carries the greeting, paragraphs and closing; the sign-off NAME and the
    contact block are still added by the renderers from `contact`, because the
    model that wrote the paragraphs never received them (NFR-106).
    """

    contact: ContactInfo
    items: list[ResumeItem] = Field(default_factory=list)
    cover_letter: CoverLetter | None = None
    pending_suggestion_count: int = 0
