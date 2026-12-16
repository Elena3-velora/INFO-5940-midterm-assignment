"""Cover letter models (Unit 4; cover-letter domain-entities.md sections 1 to 3).

One model for the letter, kept on the session and in SessionStateResponse
(decision 5). It replaces the earlier `cover_letter_body: str`, which could not
carry paragraphs, their sources or their flags (F1).
"""

from __future__ import annotations

from pydantic import BaseModel, Field, computed_field, field_validator

#: The same 1,000 characters a suggestion edit may have, so a paragraph always
#: fits back into its own edit box.
MAX_PARAGRAPH_CHARS = 1_000
MIN_PARAGRAPHS = 3
MAX_PARAGRAPHS = 4

#: Added by code, never by the model (FR-704, decision 2; D-1).
LETTER_GREETING = "Dear Hiring Manager,"
LETTER_CLOSING = "Sincerely,"

#: Paragraph ID prefix (D-10).
PARAGRAPH_PREFIX = "para"


class CoverLetterParagraph(BaseModel):
    """One paragraph, its sources and its flags."""

    id: str
    text: str = Field(max_length=MAX_PARAGRAPH_CHARS)
    #: Live resume item IDs and fact IDs only (CL-2). May be empty: a closing
    #: paragraph with no claims legitimately cites nothing.
    source_ids: list[str] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    #: True once the user has saved their own words (FR-706).
    edited: bool = False

    @field_validator("text")
    @classmethod
    def _text_non_empty(cls, v: str) -> str:
        # CL-3.
        if not v.strip():
            raise ValueError("CoverLetterParagraph.text must be non-empty")
        return v


class CoverLetter(BaseModel):
    """The letter body plus the fixed greeting and closing.

    The user's NAME is deliberately not stored: it is read from ContactInfo when
    the letter is shown or exported, so fixing a typo in the name never makes the
    letter out of date, and the name never comes near the model (NFR-106).
    """

    paragraphs: list[CoverLetterParagraph] = Field(
        min_length=MIN_PARAGRAPHS, max_length=MAX_PARAGRAPHS
    )
    company: str | None = None
    role_title: str | None = None

    # Computed so the response carries them and the screen shows the letter
    # exactly as the export prints it (decision 8), from one pair of constants.
    @computed_field  # type: ignore[prop-decorator]
    @property
    def greeting(self) -> str:
        return LETTER_GREETING

    @computed_field  # type: ignore[prop-decorator]
    @property
    def closing(self) -> str:
        return LETTER_CLOSING


class ProposedParagraph(BaseModel):
    """One paragraph as the model proposes it. Code checks length and count (L1, L2)."""

    text: str
    source_ids: list[str] = Field(default_factory=list)


class ProposedLetter(BaseModel):
    """The LLM output schema for the single letter call."""

    paragraphs: list[ProposedParagraph] = Field(default_factory=list)
