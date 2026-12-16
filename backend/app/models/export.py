"""Export models."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.resume import ContactInfo, ResumeItem


class ExportContent(BaseModel):
    """What the renderers receive.

    `cover_letter_body` is the BODY ONLY. The sign-off name and the contact block
    are added by the renderers, because the model that wrote the body never
    received them (NFR-106).
    """

    contact: ContactInfo
    items: list[ResumeItem] = Field(default_factory=list)
    cover_letter_body: str | None = None
    pending_suggestion_count: int = 0
