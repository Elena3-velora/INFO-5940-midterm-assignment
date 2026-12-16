# Business Rules — Unit 5: Resume Pipeline

Short by design. The error taxonomy, the envelope, the 422-verbatim rule (NFR-804) and the FR-130
mutation rules all live in Foundation's `business-rules.md` and are **not restated**.

---

## 1. Intake validation (FR-111 to FR-114)

Checked in this order; the first failure wins, so a user gets one clear reason rather than a list.
All are `InvalidInputError` → **422**, and the message is shown verbatim (NFR-804).

| # | Rule | Message |
|---|---|---|
| V1 | Extension is `.pdf`, `.docx`, or the input is pasted text | "Please upload a PDF or DOCX file, or paste your resume text." |
| V2 | Signature matches the extension — `%PDF` for PDF, `PK` ZIP header for DOCX | "That file isn't a valid {PDF/DOCX}. Please re-save it and try again." |
| V3 | Upload at most 5 MB | "That file is over 5 MB. Please upload a smaller file." |
| V4 | PDF at most 4 pages | "That PDF is {n} pages. Please upload a resume of 4 pages or fewer." |
| V5 | Pasted text at most 20,000 characters | "That's {n} characters, over the 20,000 limit. Please shorten it." |
| V6 | Extracted text at least 200 characters | "We couldn't read any text from that file — it may be a scanned image. Please paste your resume text instead." |

V6 is the scanned-PDF case (FR-114) and names the remedy, because the user cannot tell from the
file itself what went wrong.

**Never written to disk.** Content is read into `BytesIO` and stays in memory (FR-115, NFR-102).

---

## 2. Section titles (Q1 addition, C4)

A line the model reports as a section title is accepted as one **only if it looks like one**:

| Test | Reason |
|---|---|
| At most 5 words | A title is a label, not a sentence |
| No digit | "2021 - 2025" and "Analyst, 2024" are content |
| Not empty after stripping punctuation | — |

A rejected title becomes an `other` item. **No line is ever dropped for failing this test** — the
whole point of C4 is that a wrong guess costs a mis-sectioned item, never lost content.

Section titles themselves are not `ResumeItem`s: they are the resume's own scaffolding, and
re-emitting them would print each section header twice on export (FR-803 supplies its own).

---

## 3. Section labels (Q5 = A)

The five labels in FR-120 are the output schema's enum, so the API rejects anything else before it
reaches our code. There is no mapping layer, because there is nothing left to map.

An item's label is **independent of its ID prefix**. An item born `exp2.b3` whose label the user
changes to `project` keeps that ID: IDs are immutable and never reused (Foundation Q1), so the
prefix records where an item was born, not where it is now. Anyone debugging Units 3 or 6 from an
ID needs to know this.

---

## 4. Move (FR-134)

| Rule | Outcome |
|---|---|
| The item must be a bullet | 422 — "A heading can't be moved on its own." |
| The destination must be a live entry | 422 — "That heading no longer exists." |
| Destination list contains only existing headings | Creating a heading is out of MVP scope |
| Old ID retired, one new ID minted under the destination | Foundation `business-rules.md` §4 |
| `text` and `section` unchanged by the move | A move relocates; it does not edit |

---

## 5. Review screen notice (Q6 = A)

The review screen always shows exactly one line, with no threshold and no conditional:

> Please check that every line is correct and in the right place.

No "thin parse" detection. Any threshold would be a number nobody can justify, and getting it wrong
means rejecting a correct parse — a two-job resume legitimately has few items.

When the Q2 fallback fired, the fallback message is shown **in addition**, not instead.
