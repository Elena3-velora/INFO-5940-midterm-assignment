"""The LLM's parse output schema (FR-120, Resume Pipeline FD Q1 = A).

There is NO TEXT FIELD anywhere in this module, and that absence is the point.

Code numbers the resume's lines and sends them numbered; the model returns only
line numbers, a section, and a heading/bullet flag. "Every item's text is copied
from the resume" therefore holds by construction rather than by a check a future
edit could remove: a model with nowhere to put prose cannot paraphrase, cannot
silently fix a typo, and cannot smooth two bullets into one sentence.

This is the same enforcement shape as wrap_untrusted() having no tag for
ContactInfo (NFR-106): the safest control is a field that does not exist.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.resume import ItemKind, Section


class ProposedItem(BaseModel):
    """One grouped item, as line numbers.

    No `entry_id`: entries are derived by code from the heading/bullet sequence
    (business-logic-model.md section 2.2), so the model cannot invent an entry
    that no heading introduces.
    """

    lines: list[int] = Field(min_length=1)
    section: Section
    kind: ItemKind


class ParsedGrouping(BaseModel):
    """What the model returns for one resume."""

    items: list[ProposedItem] = Field(default_factory=list)
    #: Lines the model judged to be section titles (EDUCATION, EXPERIENCE...).
    #: Accepted only if business-rules.md section 2's closed vocabulary agrees;
    #: a rejected title becomes an `other` item rather than disappearing.
    section_title_lines: list[int] = Field(default_factory=list)
