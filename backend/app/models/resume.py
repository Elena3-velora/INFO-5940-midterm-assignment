"""Resume-side models: ResumeItem and ContactInfo.

ResumeItem departs from technical-environment.md section 5 by adding `entry_id`
and `kind`; the departure is recorded in requirements.md section 7.3.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Section = Literal["education", "experience", "project", "skills", "other"]
ItemKind = Literal["heading", "bullet"]


class ResumeItem(BaseModel):
    """One line of the resume. `id` is immutable and never reused (FR-130, Q1)."""

    id: str
    entry_id: str | None = None
    kind: ItemKind = "bullet"
    section: Section
    text: str

    @field_validator("text")
    @classmethod
    def _text_non_empty(cls, v: str) -> str:
        # RI-5: text is non-empty after stripping.
        if not v.strip():
            raise ValueError("ResumeItem.text must be non-empty")
        return v

    @model_validator(mode="after")
    def _heading_has_entry(self) -> ResumeItem:
        # RI-1: a heading with no entry has nothing to head.
        if self.kind == "heading" and self.entry_id is None:
            raise ValueError("a heading must have an entry_id (RI-1)")
        return self


class ResumeUpload(BaseModel):
    """A pasted resume (FR-110, FR-113).

    An UPLOADED FILE IS NOT REPRESENTED HERE and must never be: it arrives as a
    multipart UploadFile on the route and stays a BytesIO (FR-115, NFR-102).
    Putting bytes in a Pydantic model would materialise the file into a second
    place the privacy rule then has to cover. Confirmed with the team 2026-12-16.
    """

    text: str


class ContactUpdate(BaseModel):
    """The contact panel's save payload (FR-133).

    Every field optional: the panel saves partial edits, and `name` may be empty
    while the user is still typing. Export gating reads `contact.has_name` live
    (NFR-210), so an empty name blocks export with no flag to keep in sync.
    """

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[str] | None = None


class EntryRef(BaseModel):
    """One live entry, for the FR-134 "Move to" list.

    Server-computed and returned on SessionStateResponse so the browser can never
    offer a heading the server has retired, and so a reload restores the list
    (added 2026-12-16 at the team's instruction).
    """

    id: str
    heading_text: str
    section: Section


class ContactInfo(BaseModel):
    """The user's contact block.

    CI-1: never included in any LLM prompt (NFR-106). This model is not an
    argument of any function in app/llm/, and wrap_untrusted() has no tag for it.

    `email` and `phone` are deliberately NOT format-validated: a student with an
    unusual international phone number must not be blocked from exporting their
    own resume, and the system only ever prints these values.
    """

    name: str = ""
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[str] = Field(default_factory=list)

    @property
    def has_name(self) -> bool:
        """FR-133: the name is required before export; everything else is optional."""
        return bool(self.name.strip())
