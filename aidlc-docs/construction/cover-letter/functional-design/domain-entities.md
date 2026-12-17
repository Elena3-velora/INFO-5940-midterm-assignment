# Unit 4 — Cover Letter: Domain Entities

**Unit**: `cover-letter` (build 5 of 6) · **Owner**: Linghui Zhou · **Written**: 2026-12-16
**Stories**: US-COVER-01, US-COVER-02, US-COVER-03 · **Requirements**: FR-701 to FR-708

Everything below is in `backend/app/models/cover_letter.py` unless another file is named.

---

## 1. `CoverLetterParagraph` (new)

```python
MAX_PARAGRAPH_CHARS = 1_000        # same as a suggestion edit, so a paragraph always fits its edit box

class CoverLetterParagraph(BaseModel):
    id: str                        # "para<n>", from the session counter; never reused (PR-1)
    text: str                      # non-empty after stripping, at most 1,000 characters
    source_ids: list[str]          # live resume item IDs and fact IDs only (CL-2); may be empty
    flags: list[str] = []          # same flag strings as Suggestion, plus the format flags (§5)
    edited: bool = False           # True once the user has saved their own words (FR-706)
```

## 2. `CoverLetter` (new, decision 5)

```python
LETTER_GREETING = "Dear Hiring Manager,"     # FR-704, decision 2
LETTER_CLOSING = "Sincerely,"                # D-1

class CoverLetter(BaseModel):
    paragraphs: list[CoverLetterParagraph]   # 3 or 4 (CL-1)
    company: str | None = None               # as typed, stripped; None when blank (D-8)
    role_title: str | None = None

    @computed_field
    def greeting(self) -> str: return LETTER_GREETING

    @computed_field
    def closing(self) -> str: return LETTER_CLOSING
```

`greeting` and `closing` are computed fields so the response carries them: the screen shows the
letter exactly as the export will print it (decision 8), and both read the same two constants.
**The user's name is not stored on the letter.** It is read from `ContactInfo` when the letter is
shown or exported, so fixing a typo in the name never makes the letter out of date, and the name
never passes near the model (NFR-106).

## 3. LLM output schema (new)

```python
class ProposedParagraph(BaseModel):
    text: str
    source_ids: list[str] = []

class ProposedLetter(BaseModel):
    paragraphs: list[ProposedParagraph] = []
```

No length or count constraints on the schema: code checks them (L1, L2) so a bad result becomes
the uniform retry message, not a validation error.

## 4. Request bodies (`models/api.py`)

```python
MAX_COMPANY_CHARS = 100                       # decision 3

class CoverLetterRequest(BaseModel):
    company: str | None = Field(default=None, max_length=MAX_COMPANY_CHARS)
    role_title: str | None = Field(default=None, max_length=MAX_COMPANY_CHARS)

class ParagraphEdit(BaseModel):
    text: str = Field(max_length=MAX_PARAGRAPH_CHARS)
```

Length limits live on the models and on the text boxes' `maxLength`. There is **no friendly
"too long" message**: it could never be reached (the lesson of Unit 3's E3 and C2).

## 5. Changes to existing entities

| Where | Change | Why |
|---|---|---|
| `SessionState.cover_letter_body: str \| None` | **Replaced** by `cover_letter: CoverLetter \| None` | Decision 5: one model, on the session (F1) |
| `SessionStateResponse.cover_letter_body` | **Replaced** by `cover_letter: CoverLetter \| None` | Same; reload keeps the letter |
| `SessionStateResponse` | **Adds** `final_resume_items: list[ResumeItem]` from `build_final_resume_content()` | The screen must show a cited line's *final* text, not its original (F5, D-7) |
| `ExportContent.cover_letter_body` | **Replaced** by `cover_letter: CoverLetter \| None` | Unit 6 renders greeting, paragraphs, closing and name from one model |
| `UntrustedTag`, `SIZE_LIMITS` | **Adds** `company` (100) and `role_title` (100) | Decision 3: wrapped as untrusted text (F3) |
| `SessionState` | **Adds** `discard_generated(flag)`: removes the flag from generated and stale | D-5 "Remove letter" needs it (F4) |
| `SessionState.export_block_reasons()` | **Adds** "Your cover letter has warnings to resolve." when a letter has a flagged paragraph | D-4, FR-708 |
| `LogEvent` | **Adds** `cover_letter_generated`, `cover_letter_paragraph_edited`, `cover_letter_discarded` | Closed enum (F7) |
| ID prefix | **Adds** `para` | D-10 |

Flag strings added by this unit (FR-707): `placeholder:<text>`, `greeting`, `sign_off`. The three
claim flags (`unsupported_number:`, `verb_inflation:`, `unsupported_term:`) are Unit 3's, unchanged.

## 6. Invariants

| ID | Invariant |
|---|---|
| CL-1 | A stored letter has 3 or 4 paragraphs; edits never change the count |
| CL-2 | Every stored `source_id` named a live resume item or fact when the letter was generated; no duplicates. *(2026-12-17)* It is either cited by the model or an entry-less skills line added by L3a for a tool |
| CL-3 | Every paragraph's text is non-empty after stripping and at most 1,000 characters |
| CL-4 | An `edited` paragraph has no flags |
| CL-5 | Regenerating or removing the letter retires every old paragraph ID; no new ID equals a retired one |
| CL-6 | A failed call leaves the previous letter exactly as it was (P6) |
| CL-7 | An edit changes only its own paragraph and marks nothing stale |
| CL-8 | The prompt never contains `ContactInfo` or the raw JD; the `company` and `role_title` blocks are absent when not typed |
| CL-9 | Requirement text is never a source: a claim that only a requirement states is flagged |
| CL-10 | A paragraph that only copies text from its cited sources has no claim flags |
| CL-11 | Continue on step 8 and export are allowed exactly when there is no letter, or the letter is current and no paragraph has flags |
