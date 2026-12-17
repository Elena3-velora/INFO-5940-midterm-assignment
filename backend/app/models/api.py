"""Request and response models for the API layer."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models.cover_letter import MAX_PARAGRAPH_CHARS, CoverLetter
from app.models.export import ExportContents, ExportFormat, ExportPreview
from app.models.matching import ConfirmedFact, FollowUpQuestion, RequirementMatch
from app.models.resume import ContactInfo, EntryRef, ResumeItem, Section
from app.models.suggestions import Suggestion


class StaleFlags(BaseModel):
    matches: bool = False
    suggestions: bool = False
    cover_letter: bool = False


class SessionStateResponse(BaseModel):
    """The single read model returned by GET /api/sessions/{sid} (Q9).

    `export_blocked` and `export_block_reasons` are computed server-side. The
    browser is never asked to decide whether export is permitted, because FR-904
    and FR-133 are safety properties and NFR-210 puts those on the server.
    """

    session_id: str
    current_step: int
    contact: ContactInfo
    resume_items: list[ResumeItem] = Field(default_factory=list)
    jd_text: str | None = None
    requirements: list[str] = Field(default_factory=list)
    matches: list[RequirementMatch] = Field(default_factory=list)
    facts: list[ConfirmedFact] = Field(default_factory=list)
    #: Added 2026-12-16 with the team's approval (Unit 2, decision 3). SessionState
    #: already held the field; the response did not, so every question was lost on
    #: reload -- the identical defect as Unit 5's `entries`, which is why the
    #: contract test in tests/unit/test_api_models.py now checks the whole set.
    questions: list[FollowUpQuestion] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list)
    withheld_suggestion_count: int = 0
    #: Replaced `cover_letter_body: str` 2026-12-16 (Unit 4 F1, decision 5).
    cover_letter: CoverLetter | None = None
    #: build_final_resume_content(), so the step 8 screen shows a cited line's
    #: FINAL text, not its original (Unit 4 F5, D-7).
    final_resume_items: list[ResumeItem] = Field(default_factory=list)
    stale: StaleFlags = Field(default_factory=StaleFlags)
    #: Unit 6 (decision 6, F2): `export_blocked` and `export_block_reasons` cover
    #: what blocks EVERY export (name, matches, suggestions). Letter problems are
    #: listed separately because they block only exports that include the letter.
    export_blocked: bool = False
    export_block_reasons: list[str] = Field(default_factory=list)
    letter_export_block_reasons: list[str] = Field(default_factory=list)
    #: The exact lines the renderers draw (Unit 6 D-9, EX-12).
    export_preview: ExportPreview = Field(default_factory=ExportPreview)

    # Added 2026-12-16 with the team's approval (Unit 5 code-plan review). Both
    # belong on the single read model rather than on a per-unit response: the
    # shell stores every mutation result in one SessionStateResponse slot, and a
    # reload goes through GET, so a field missing here is a field lost on reload.
    #: Live headings in document order - the FR-134 "Move to" list (RI-6).
    entries: list[EntryRef] = Field(default_factory=list)
    #: The FR-120 fallback fired. STORED, not derived: "every item is `other`" is
    #: also what a genuinely unstructured resume looks like, so deriving it would
    #: show a failure notice to a user whose parse succeeded.
    grouping_failed: bool = False
    #: Added 2026-12-16 with the team's approval (Unit 3, F3). "Generated, and
    #: the model suggested nothing" and "never generated" both show an empty
    #: list; only this flag tells them apart, and the step 7 gate needs it.
    suggestions_generated: bool = False


class ExportRequest(BaseModel):
    """Step 9's choices (FR-801). Anything else is a generic 422 (B1)."""

    contents: ExportContents
    format: ExportFormat


class CreateSessionResponse(BaseModel):
    session_id: str


class SetStepRequest(BaseModel):
    """FR-905: persist the wizard step so a reload restores the user's position."""

    step: int = Field(ge=1, le=9)  # FR-902: nine steps


class ResumeItemEdit(BaseModel):
    """One correction to the parsed item list (FR-130, FR-134).

    EXTENDED IN PLACE 2026-12-16 (Unit 5 code generation). Foundation shipped a
    stub with `op` and four operations; the approved Resume Pipeline
    `domain-entities.md` specifies `operation` with six, adding `section` and
    `move`. Nothing called the stub -- Unit 5 is its first caller -- so this is
    the model taking the shape its own design already declared, not a breaking
    change. The field is `operation` because that is what the approved document
    says; `op` was never specified in any Foundation document.
    """

    operation: Literal["edit", "section", "merge", "split", "delete", "move"]
    #: merge takes 2 or more; every other operation takes exactly one.
    item_ids: list[str] = Field(min_length=1)
    #: edit -> the new text.
    text: str | None = None
    #: split -> the fragments, in document order.
    texts: list[str] | None = None
    section: Section | None = None
    #: move only (FR-134).
    to_entry_id: str | None = None

    @model_validator(mode="after")
    def _shape_matches_operation(self) -> ResumeItemEdit:
        # RP-4 / RP-5. Enforced on the model so a malformed edit is a 422 from the
        # schema rather than a surprise part-way through a mutation.
        if (self.operation == "move") != (self.to_entry_id is not None):
            raise ValueError("to_entry_id is set if and only if operation is 'move' (RP-4)")
        if self.operation == "merge":
            if len(self.item_ids) < 2:
                raise ValueError("merge needs at least two item_ids (RP-5)")
        elif len(self.item_ids) != 1:
            raise ValueError(f"{self.operation} takes exactly one item_id (RP-5)")
        if self.operation == "edit" and not self.text:
            raise ValueError("edit needs text")
        if self.operation == "split" and not self.texts:
            raise ValueError("split needs texts")
        if self.operation == "section" and self.section is None:
            raise ValueError("section needs a section")
        return self


class RequirementEdit(BaseModel):
    """One change to the requirement list (FR-211).

    `index` always refers to the list as it was BEFORE the batch (R9): the browser
    sends row positions as the user saw them, and resolving them sequentially
    would make the second index mean a row they never selected.
    """

    op: Literal["add", "edit", "delete"]
    index: int | None = None
    #: R7 / SECURITY-05. Declared here so an oversized payload is refused at the
    #: edge, and checked again in the service so a direct caller cannot bypass it.
    text: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _shape_matches_op(self) -> RequirementEdit:
        # R1-R3. Each op needs a different pair of fields, and a shape that cannot
        # be acted on is a 422 rather than a surprise later.
        if self.op == "add" and not self.text:
            raise ValueError("add needs text")
        if self.op == "edit" and (self.index is None or not self.text):
            raise ValueError("edit needs an index and text")
        if self.op == "delete" and self.index is None:
            raise ValueError("delete needs an index")
        return self


class JDInput(BaseModel):
    """The pasted job description (FR-201). Size is checked by validate_size()."""

    text: str


class AnswerInput(BaseModel):
    """One of the three outcomes for a follow-up question (FR-320, FR-321)."""

    outcome: Literal["answer", "no", "skip"]
    #: A6 / SECURITY-05.
    answer: str | None = Field(default=None, max_length=1_000)

    @model_validator(mode="after")
    def _shape_matches_outcome(self) -> AnswerInput:
        # A3, A5.
        if self.outcome == "answer" and not (self.answer and self.answer.strip()):
            raise ValueError("an answer needs text")
        if self.outcome != "answer" and self.answer is not None:
            raise ValueError("only an answer carries text")
        return self


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody


#: The edit cap, the same 1,000 characters as a follow-up answer (A6).
MAX_EDIT_CHARS = 1_000


class SuggestionDecision(BaseModel):
    """PATCH /api/sessions/{sid}/suggestions/{id} (FR-440, FR-441)."""

    decision: Literal["accept", "reject", "edit"]
    text: str | None = Field(default=None, max_length=MAX_EDIT_CHARS)


#: Unit 4 decision 3. The boxes stop at 100 too; there is no friendly "too
#: long" message because it could never be reached (Unit 3 approval, change 4).
MAX_COMPANY_CHARS = 100


class CoverLetterRequest(BaseModel):
    """POST /api/sessions/{sid}/cover-letter (FR-703). Blank means not typed (G5)."""

    company: str | None = Field(default=None, max_length=MAX_COMPANY_CHARS)
    role_title: str | None = Field(default=None, max_length=MAX_COMPANY_CHARS)


class ParagraphEdit(BaseModel):
    """PATCH /api/sessions/{sid}/cover-letter/paragraphs/{id} (FR-706)."""

    text: str = Field(max_length=MAX_PARAGRAPH_CHARS)
