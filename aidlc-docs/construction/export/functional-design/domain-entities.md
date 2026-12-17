# Unit 6 — Export: Domain Entities

**Unit**: `export` (build 6 of 6) · **Owner**: Yunzhu Qiu · **Written**: 2026-12-17
**Stories**: US-EXPORT-01 to 04 (4 of 23 active) · **Requirements**: FR-801 to FR-811, FR-133, FR-705, FR-708, FR-904

No LLM call anywhere in this unit (decision 1). Models live in `backend/app/models/export.py`
unless another file is named.

---

## 1. `DocLine` (new): one printed line

```python
LineKind = Literal["name", "contact", "section", "entry", "bullet", "line", "paragraph"]

class DocLine(BaseModel):
    kind: LineKind
    text: str          # exactly what is printed; a bullet's "•" is added by the renderer, not stored
```

| Kind | Used for | Printed as (both formats) |
|---|---|---|
| `name` | The user's name at the top of the resume and the letter | Bold, 16 pt |
| `contact` | One line of the contact details that exist (§4) | 10 pt |
| `section` | "Education", "Experience", "Projects", "Skills", "Additional" | Bold, 12 pt, space before |
| `entry` | A heading item (job, project, school) | Bold, 10.5 pt |
| `bullet` | A bullet item | 10.5 pt, "•" and a hanging indent |
| `line` | An entry-less skills line; the letter's greeting, closing and signature name | 10.5 pt, plain |
| `paragraph` | A letter paragraph | 10.5 pt, space after |

One list of `DocLine`s is **one document**. Both renderers draw that list and nothing else, the
step 9 preview shows the same list, and the read-back tests compare each file against it
(D-9, EX-2, EX-12).

## 2. `ExportPreview` (new), on `SessionStateResponse`

```python
class ExportPreview(BaseModel):
    resume: list[DocLine]
    cover_letter: list[DocLine] | None     # None when no letter exists
```

## 3. Request and result

```python
ExportContents = Literal["resume", "cover_letter", "both"]
ExportFormat = Literal["docx", "pdf"]

class ExportRequest(BaseModel):            # models/api.py
    contents: ExportContents
    format: ExportFormat

@dataclass(frozen=True)
class ExportFile:                          # services/export.py; never stored, never on disk
    filename: str                          # e.g. "Priya_Natarajan_Resume.pdf"
    media_type: str
    data: bytes
```

## 4. Layout rules (`services/export_layout.py`)

```python
SECTION_ORDER = [("education", "Education"), ("experience", "Experience"),
                 ("project", "Projects"), ("skills", "Skills"), ("other", "Additional")]

def contact_line(contact: ContactInfo) -> str | None:
    # email | phone | location | link1 | link2 ...  only the fields that are set, stripped;
    # None when nothing is set, so no empty line is printed (D-4)

def resume_lines(contact: ContactInfo, items: list[ResumeItem]) -> list[DocLine]:
    # name (if set), contact (if any); then per SECTION_ORDER, only if the section has items:
    #   section heading, then that section's items in document order:
    #   heading -> entry;  entry-less bullet in "skills" -> line;  any other bullet -> bullet

def letter_lines(contact: ContactInfo, letter: CoverLetter) -> list[DocLine]:
    # name (if set), contact (if any), line(greeting), paragraph x 3-4, line(closing), line(name)
```

`items` is always `build_final_resume_content(session)` (decision 2, FR-805). The letter's
greeting and closing come from `CoverLetter.greeting` / `.closing` (Unit 4). No date, no
recipient block, no placeholder (decision 3).

## 5. Changes to existing entities

| Where | Change | Why |
|---|---|---|
| `ExportContent` | **Drops** `pending_suggestion_count` (never read); `cover_letter` is set only when the letter is selected | The notice is the screen's (FR-808); a field nobody reads drifts (F7) |
| `SessionState.export_block_reasons()` | **Split** into `export_block_reasons()` (name, matches, suggestions: block every export) and `letter_export_block_reasons()` (letter out of date, letter flagged: block only exports that include the letter) | Decision 6; today one list blocks a resume-only export over a letter problem (F2) |
| Block reason texts | "Matches is out of date." → **"Matches are out of date."**; "Suggestions is out of date." → **"Suggestions are out of date."**; "Cover letter is out of date." → **"Your cover letter is out of date."** Name and flagged-letter texts unchanged | Grammar; these are shown word for word (D-7) |
| `SessionStateResponse` | `export_blocked` now means "common reasons exist"; **adds** `letter_export_block_reasons: list[str]` and `export_preview: ExportPreview` | The screen shows the reasons for what is selected, and the preview, from the server (D-7, D-9) |
| `app/errors.py` | **Adds** `ExportBlockedError`: code `EXPORT_BLOCKED`, 409, message = the reasons joined by one space | Decision 6; its own code, so the screen can show it (as `SESSION_BUSY`) |
| `LogEvent` | **Uses** `export_built`, `export_blocked` (both already declared by Foundation; corrected 2026-12-17 at Step 1, standing rule 2) | Closed enum |
| `backend/app/fonts/` | **New**: `LiberationSans-Regular.ttf`, `LiberationSans-Bold.ttf`, `LICENSE` (SIL OFL 1.1), `README.md` (source URL, version, SHA-256) | Decision 4 (D-1) |

## 6. Invariants

| ID | Invariant |
|---|---|
| EX-1 | Every final resume item appears in the resume layout **exactly once**; a section's items keep document order; sections follow `SECTION_ORDER`; a section with no items has no heading |
| EX-2 | **Read-back.** A DOCX's paragraphs equal the layout's lines one to one (text, in order). A PDF's extracted text, with all whitespace removed, equals the layout's text with all whitespace removed, for any length, including lines that wrap, words broken mid-word and page breaks |
| EX-3 | A letter layout is exactly: name, contact (if any), greeting, the paragraphs in order, closing, name |
| EX-4 | One font: every DOCX run names "Liberation Sans"; every PDF glyph is in the bundled regular or bold face. No colour, no table, no image, one column |
| EX-5 | A PDF is returned only if the font can show every character; otherwise 422 naming the character, and no file |
| EX-6 | A DOCX is returned only if every character is allowed in XML; otherwise 422 naming the character, and no file |
| EX-7 | Export is refused (409) exactly when `export_block_reasons()` is non-empty, or the letter is included and `letter_export_block_reasons()` is non-empty; the message is those reasons, in that order. Pending suggestions never block |
| EX-8 | File names contain only ASCII letters, digits, `-` and `_` before the extension, are never empty, and share one stem across resume, letter and zip |
| EX-9 | "Both" returns a zip of exactly two entries, named by F3/F4, whose bytes are exactly the two rendered files, and each reads back equal to the layout of the matching single export. *(Restated 2026-12-17 at Step 5: renders are not byte-repeatable — a DOCX is a zip with timestamps and a PDF carries a creation date — so "equal to a second, separate render" cannot hold.)* |
| EX-10 | Export opens no file for writing and creates no temporary file |
| EX-11 | Export changes no session state: no stale flag, no ID, no item, no step |
| EX-12 | `export_preview` equals the lines the renderers draw: one function, three consumers |
