"""Export models (Unit 6, domain-entities.md)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.cover_letter import CoverLetter
from app.models.resume import ContactInfo, ResumeItem

#: One printed line's role. The renderers map each to one style (domain-entities §1).
LineKind = Literal["name", "contact", "section", "entry", "bullet", "line", "paragraph"]

ExportContents = Literal["resume", "cover_letter", "both"]
ExportFormat = Literal["docx", "pdf"]


class DocLine(BaseModel):
    """One printed line. A bullet's "•" is added by the renderer, never stored."""

    kind: LineKind
    text: str


class ExportPreview(BaseModel):
    """The lines both renderers draw, shown on step 9 (D-9, EX-12)."""

    resume: list[DocLine] = Field(default_factory=list)
    cover_letter: list[DocLine] | None = None


class ExportContent(BaseModel):
    """What one export draws on, after the block rules have passed.

    `cover_letter` replaced `cover_letter_body: str` on 2026-12-16 (Unit 4 F1);
    it is set only when the letter is selected. `pending_suggestion_count` was
    removed 2026-12-17 (Unit 6 F8): nothing read it, and the notice is the
    screen's. The contact block and the sign-off name are added by the layout
    from `contact`, because the model that wrote the paragraphs never saw them
    (NFR-106).
    """

    contact: ContactInfo
    items: list[ResumeItem] = Field(default_factory=list)
    cover_letter: CoverLetter | None = None
