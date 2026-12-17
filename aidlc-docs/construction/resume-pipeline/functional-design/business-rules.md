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
| V6a | **Uploaded file**: extracted text at least 200 characters | "We couldn't read any text from that file — it may be a scanned image. Please paste your resume text instead." |
| V6b | **Pasted text**: at least 200 characters | "That's too short to be a resume. Please paste your full resume text." |

**V6 split in two, 2026-12-16 (team review).** V6a is the scanned-PDF case (FR-114) and names the
remedy, because the user cannot tell from the file itself what went wrong. V6b is the same floor
applied to a paste, and it needs its own message: telling someone who just pasted 40 characters to
"paste your resume text instead" is advice they have already taken. FR-114 is amended to cover
both wordings.

**Never written to disk.** Content is read into `BytesIO` and stays in memory (FR-115, NFR-102).

---

## 2. Section titles (Q1 addition, C4 — CORRECTED 2026-12-16)

A line the model reports as a section title is accepted **only if every one of its words is in the
closed vocabulary**, and at least one is a section word. Comparison is on the lowercased,
punctuation-stripped form.

The first version tested "at most 5 words and no digit". The team named two lines that pass it and
must not be titles:

| Required test | Why it exists |
|---|---|
| **`Python, SQL`** is **not** a title | 2 words, no digit — the old test accepted it, and a wrong guess would have deleted the user's skills line |
| **`Analyst Intern, Example Co`** is **not** a title | 4 words, no digit — the old test accepted it, and a wrong guess would have deleted a job heading |
| `EDUCATION` is a title | — |
| `Relevant Coursework` is a title | qualifier + section word |
| `Awards and Honors` is a title | two section words joined by a qualifier |
| `TECHNICAL SKILLS` is a title | — |

Vocabulary in `business-logic-model.md` §2.1.

A rejected title becomes an `other` item. **No line is ever dropped for failing this test** — the
whole point of C4 is that a wrong guess costs a mis-sectioned item, never lost content.

Section titles themselves are not `ResumeItem`s: they are the resume's own scaffolding, and
re-emitting them would print each section header twice on export (FR-803 supplies its own).

## 2a. Heading continuation (ADDED 2026-12-16, team review)

A heading item that contains **only a date range** or **only a location** is absorbed into the
heading directly above it, when both are headings in the same section with nothing between them.

| Required test | Why it exists |
|---|---|
| `Data Analyst Intern, Acme` + `June 2026 - August 2026` → **one** heading | The real model split these on 4 of 5 calls, making one job into two entries |
| `Cornell University, Ithaca, NY` + `Ithaca, NY` → **one** heading | Same shape, location instead of dates |
| `BS in Information Science, 2027` + `MS in Statistics, 2029` → **two** headings | **Two degrees with no bullets are two entries.** Merging them would be worse than the bug |

All three are **required tests**. Rules and reasoning in `business-logic-model.md` §2.3.

**Heading text joins its lines with ` | `** *(added 2026-12-17, team approval of Unit 6)*. The
merged heading in the first row reads `Data Analyst Intern, Acme | June 2026 - August 2026`, and a
heading the model itself returns as two lines is joined the same way. Bullets keep the single
space: a wrapped bullet is one sentence. Required test: the merged heading's text, exactly, and a
two-line bullet's text, exactly. See `business-logic-model.md` §2.1.

**Date and location lines are not bullets.** A bullet is rewritable by Unit 3 and prints with a
bullet mark (FR-803); a date range is neither a claim to verify nor a line to restyle.

---

## 3. Section labels (Q5 = A)

The five labels in FR-120 are the output schema's enum, so the API rejects anything else before it
reaches our code. There is no mapping layer, because there is nothing left to map.

**Changing a label is constrained by RI-4** (every item sharing an `entry_id` shares a `section`),
added 2026-12-16 at the team's direction:

| Target | Behaviour |
|---|---|
| A heading | Changes the whole entry's section — the heading and all its bullets |
| A bullet inside an entry | **Rejected 422** — "A bullet takes its section from its heading. Change the heading instead." The control is not offered either |
| An entry-less item | Changes its own section; it shares an `entry_id` with nothing |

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
| `text` unchanged by the move | A move relocates; it does not edit |
| **`section` becomes the destination entry's section** | **RI-4.** Keeping the old section would break the model-list validator and P-ID-5 the moment the move committed (corrected 2026-12-16) |

### One rule added during code generation (2026-12-16)

| Rule | Outcome |
|---|---|
| A merge must not name the same item twice | 422 — "Select two different bullets to merge." |

Foundation's `business-rules.md` §4 table is silent on this, and the first implementation crashed
with an `IndexError` on `["skl1", "skl1"]` — a 500 from a request the schema accepts. Found by
property `test_ri_1_every_heading_still_has_an_entry_id`, not by any example test. This **adds** to
Foundation's table rather than contradicting it, so it is recorded here rather than by editing an
approved Foundation document; **flagged for the team's confirmation.**

---

## 5. Review screen notice (Q6 = A)

The review screen always shows exactly one line, with no threshold and no conditional:

> Please check that every line is correct and in the right place.

No "thin parse" detection. Any threshold would be a number nobody can justify, and getting it wrong
means rejecting a correct parse — a two-job resume legitimately has few items.

When the Q2 fallback fired, the fallback message is shown **in addition**, not instead.

---

## 6. Endpoints (ADDED 2026-12-16, team review)

**All three return `SessionStateResponse`** (corrected 2026-12-16 — see `domain-entities.md` §3).

| Method | Path | Effect on staleness |
|---|---|---|
| POST | `/api/sessions/{sid}/resume` | **Replaces** all items, retires every old ID, `mark_dependents_stale(changed="resume")` |
| PATCH | `/api/sessions/{sid}/items` | Corrections (FR-130, FR-134) — `mark_dependents_stale(changed="resume")` |
| PATCH | `/api/sessions/{sid}/contact` | **Nothing.** `ContactInfo` never reaches the LLM (NFR-106), so no generated result depends on it |

A second upload is a replacement, not an append. Retiring the old IDs is what makes a stale
citation from Units 2 or 3 fail FR-423 **loudly** rather than silently resolve to a bullet from a
different resume.

**Ownership — RESOLVED 2026-12-16 (team's decision).** All three routes above belong to **Unit 5**,
in `app/api/resume.py`. `PATCH .../contact` was previously declared Foundation-owned in
Foundation's `business-logic-model.md` §7 but never implemented; the team transferred it here
because only the step 2 screen uses it. Foundation's `ContactInfo` model and
`extract_contact_block()` are used unchanged.

The companion transfer does not touch this unit: `POST /api/sessions/{sid}/facts`, also declared
in that table and also unimplemented, went to **Unit 2**, whose definition already listed
`app/api/facts.py`.
