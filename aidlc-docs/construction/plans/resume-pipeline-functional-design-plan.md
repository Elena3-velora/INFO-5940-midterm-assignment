# Functional Design Plan — Unit 5: Resume Pipeline

**Stage**: CONSTRUCTION — Functional Design (Part 1: Planning)
**Unit**: Resume Pipeline (unit number 5, **build 2 of 6**)
**Owner**: Linghui Zhou
**Created**: 2026-12-16T18:58:12Z
**Depends on**: Unit 1 Foundation — complete and approved 2026-12-16T18:58:12Z

---

## 1. Unit context

**Stories** (2, both Must): US-RESUME-01 (upload or paste), US-RESUME-02 (review and correct).

**Requirements**: FR-110 to FR-115 (intake and validation), FR-120 (parsing), FR-130, FR-131
(correction and its authority over every later step), FR-132, FR-133 (contact panel — the
extraction is Foundation's, the *screen* is this unit's).

**Modules**: `app/services/resume.py`, `app/api/resume.py`; frontend `ResumeUpload` and
`ParsedResumeReview`.

**Definition of done**: both stories' acceptance criteria pass.

This unit is the one every other unit reads from. FR-131 says the corrected item list *is* the
resume for matching, source attribution, verification and export — so a parsing error here is not
a local defect, it is a wrong citation in Unit 3 and a wrong line in Unit 6.

---

## 2. What is already settled — not re-opened here

Standing Rule 4: ask only what the approved documents do not settle. These are settled, with
their source, and the design will follow them without a question.

| Decision | Source |
|---|---|
| `parse_resume()` **is** an LLM call; `extract_text()` is deterministic and precedes it | Team's decision, 2026-12-16 (Unit 1 code review) |
| The LLM groups; code verifies: text copied verbatim, no line lost, unplaceable lines under `other` | Same decision |
| Intake limits: 5 MB, 4 PDF pages, 20,000 pasted chars, 200-char scanned-PDF floor | FR-112, FR-113, FR-114 |
| Extension **and** signature both checked (`%PDF`, ZIP header) | FR-111 |
| Files read into `BytesIO`, never written to disk or a temp file | FR-115, NFR-102 |
| Contact extraction is Foundation's `extract_contact_block()`, deterministic, before any prompt | FR-132, Foundation FD CQ2 |
| Mutation ID rules — merge retires both inputs and mints one; split retires the original and mints one per fragment, in document order | Foundation `business-rules.md` §4 |
| Cross-entry merge and heading/bullet merge are 422s, with the exact user-facing messages | Foundation `business-rules.md` §4 |
| A correction after matching calls `mark_dependents_stale(changed="resume")` | `component-methods.md`, FR-903 |
| Parsing is a mutating flow: per-session lock (P5), commit-after-success (P6) | Foundation `nfr-design-patterns.md` |
| Untrusted resume text is wrapped with `wrap_untrusted("resume", …)` | NFR-206, Foundation Q11 |
| Error envelope, codes, and the 422-message-verbatim rule | Foundation `business-rules.md`, NFR-804 |
| Steps 1 and 2 of the nine-step wizard; the contact panel sits above the item list in step 2 | `frontend-components.md`, US-RESUME-02 AC 4 |
| `effort="medium"` for extraction-shaped calls | NFR-306 |

---

## 3. Plan

### Part 1 — Planning
- [x] Read unit definition (`unit-of-work.md` §Unit 5) and stories US-RESUME-01, US-RESUME-02
- [x] Read the Foundation contracts this unit builds on
- [x] Record what is already settled (§2 above), so no approved decision is re-litigated
- [x] Apply the team's `parse_resume()` decision to `component-methods.md`
- [x] **Answer the questions in §4** — answered 2026-12-16T19:06:02Z (see §7)
- [x] Analyse answers for ambiguity — none found; every answer was a lettered choice with concrete additions
- [x] Obtain approval of this plan — **APPROVED 2026-12-16T19:06:02Z**

### Part 2 — Generation (after approval)
- [x] `business-logic-model.md` — the intake pipeline, the parse call flow, the three
      verification checks, the correction flow, failure handling
- [x] `domain-entities.md` — `ResumeUpload`, the parse response schema, `ResumeItemEdit`,
      and the entry/bullet ID scheme
- [x] `business-rules.md` — validation rules with their exact user-facing messages, the
      section-label rules, the verification-failure rules
- [x] `frontend-components.md` — `ResumeUpload` and `ParsedResumeReview`, their props, state,
      interactions, and the endpoints each one calls
- [x] Testable properties for each artifact (PBT-01)
- [x] Extension compliance review against the enabled rules
- [x] Update `aidlc-state.md` and `audit.md`

---

## 4. Questions

Six questions. Each carries a recommendation; "Other" is available on every one. Please replace
each `[Answer]:` tag with your choice and any notes.

> **Note (2026-12-17):** the six `[Answer]:` tags below had been left blank; §7 held only a
> summary. The answers were copied word for word on 2026-12-17 from the team's message in
> `audit.md`, entry "Unit 1 Approval Confirmed + Phone Bug Fix", timestamp 2026-12-16T19:06:02Z
> (section "Unit 5 answers"). Nothing was changed or added.

---

### Q1. What does the LLM return from the parse call?

Check 1 says every item's text must be copied verbatim from a line of the resume. There are two
ways to get that, and they differ in whether the check can ever fail.

**A) Line indices.** Code numbers the lines and sends them numbered. The model returns, per item,
a list of line numbers plus a section and a heading/bullet flag — **no text at all**. Code builds
the text by joining those lines. Verbatim copying becomes structurally impossible to violate, and
"no line lost" becomes a set comparison over integers.

**B) Full text.** The model returns each item's text, and code then checks each one against the
input by string comparison.

**C) Both** — text and the line numbers it came from, checked against each other.

**D) Other** — please describe.

**Recommendation: A.** It converts check 1 from a test into an invariant. A model that cannot
emit text cannot paraphrase, cannot silently fix a typo, and cannot merge two bullets into a
smoother sentence — the three failures that would quietly corrupt every downstream citation. It
also shrinks the output enough to make `max_tokens` a non-issue on a four-page resume. The cost
is that the model cannot clean up genuine extraction noise (a mid-sentence page break), which B
would allow — but silently rewriting the user's resume is exactly what PR-1 forbids, so that
"cost" looks more like the rule working.

**[Answer]:** A, with additions. Each line number is used once at most, and an item's lines must be consecutive. Code strips leading bullet marks and joins wrapped lines. Section titles such as EDUCATION should not become items, so the model returns those line numbers separately. Code accepts a line as a section title only if it looks like one (short, no digits). Otherwise it is kept under "other", so no content can be lost that way.

---

### Q2. What happens when parsing fails?

Three distinct failures: the LLM call fails (NFR-303), the model returns output that fails one of
the three checks, or the model loses lines. What should the user see?

**A) Deterministic fallback.** Every non-empty line becomes its own `ResumeItem` under section
`other`, with no entry grouping. The user lands on the review screen and fixes the grouping by
hand using the FR-130 tools they already have. No error, no dead end.

**B) Error, with retry.** Show the NFR-303 message and a Retry button. Nothing is parsed until a
call succeeds.

**C) Fallback after one retry.** Retry once inside the 120-second deadline; if it fails again,
fall back as in A.

**D) Other** — please describe.

**Recommendation: C.** A is right about the destination — a student with a deadline must never be
stuck on an upload screen because a model call failed — but a single transient failure is worth
one retry before handing them a flat list of 40 ungrouped lines to fix manually. The fallback must
be clearly signposted rather than silent: the review screen should say the grouping could not be
determined and needs checking. Note that A and C both depend on FR-130 being genuinely sufficient
to rebuild grouping by hand, which is what Q4 is about.

**[Answer]:** A. structured() already retries transient failures, and a second LLM call would break NFR-405. Lines the model misses go under "other" and are not a failure. If the call fails or the output is unusable, show every line as an item with the message "We could not group your resume automatically. Please check each line, or go back and submit it again."

---

### Q3. How are entry and item IDs shaped?

Foundation provides `session.next_id(prefix)` and `session.next_bullet_id(entry_id)`. The tests
use `exp1.h` and `exp1.b1`, but no approved document fixes the prefix scheme.

**A) Section-based prefixes**: `edu1`, `exp1`, `prj1`, `skl1`, with headings `exp1.h` and bullets
`exp1.b1`, `exp1.b2`.

**B) Uniform prefix**: `entry1`, `entry2`, with `entry1.h` and `entry1.b1`.

**C) Opaque**: `e1`, `e2` — no meaning encoded.

**D) Other** — please describe.

**Recommendation: A.** The IDs appear in suggestion rationales and in verification failure
messages that the team will read while debugging Units 3 and 6. `exp2.b3` tells you where you are;
`entry7.b3` makes you go and look. The risk is that an ID implies a section that the user later
changes — an item whose label moves from `experience` to `project` keeps the ID `exp2.b3`. That is
acceptable because IDs are immutable and never reused by design (Foundation Q1), so the prefix is
a birth certificate, not a current address. The design will say so explicitly rather than leave
someone to discover it.

**[Answer]:** A. This is already settled in domain-entities.md section 7, including entry-less IDs such as skl1. Please search all approved documents before asking a question.

---

### Q4. Can the user move a bullet to a different entry?

FR-130 lists editing text, changing the section label, merging, splitting, and deleting. It does
not list moving a bullet from one entry to another. But Foundation's own cross-entry merge
rejection message says *"edit them separately, or **move one first**"* — which promises an
operation FR-130 does not define. And if Q2's fallback ships, moving is how a user rebuilds
grouping after a failed parse.

**A) Yes — add a move operation.** Changes a bullet's `entry_id`, mints a new bullet ID under the
destination entry, retires the old one.

**B) No.** Correct the Foundation message to stop promising it. Grouping mistakes are fixed by
deleting and re-adding — which means FR-130 also needs an *add* operation it does not currently
have.

**C) Yes, and also allow re-parenting a whole entry** (changing a heading's section).

**D) Other** — please describe.

**Recommendation: A.** The message already promises it, the fallback in Q2 needs it, and B's
alternative is worse: "delete and re-add" requires an add operation, and a re-added bullet has a
brand-new ID with no relationship to the text the user actually wrote. A is one new operation that
reuses the retire-and-mint rule Foundation already specified. This would be a new FR in §5.1 and a
new acceptance criterion on US-RESUME-02 — Standing Rule 1 applies, so it needs your explicit
agreement before `requirements.md` and `stories.md` change.

**[Answer]:** A. Users must be able to fix a bullet that was grouped wrongly. Use a simple "Move to" list of existing headings. We approve the changes to requirements.md and stories.md. Creating new headings by hand is out of scope for the MVP, so record it as a known limitation.

---

### Q5. Who assigns the section label, and what if the model invents one?

FR-120 fixes the five labels: `education`, `experience`, `project`, `skills`, `other`.

**A) The model assigns it, constrained by the schema.** The output schema types the field as the
five-value enum, so the API rejects anything else before it reaches our code.

**B) The model assigns it as free text; code maps it**, with anything unrecognised becoming
`other`.

**C) Code assigns it** from the section headings it found while numbering the lines; the model only
groups within a section.

**D) Other** — please describe.

**Recommendation: A.** The enum is in the schema either way, so B's mapping layer only exists to
handle a case the schema already prevents. C is tempting — heading detection is the same logic
Foundation just built for the contact window — but resumes label sections inconsistently enough
("Relevant Experience", "Selected Projects", "Technical Toolkit") that a closed vocabulary would
file too much under `other`, and the review screen would then be full of corrections the user has
to make before doing anything useful.

**[Answer]:** A.

---

### Q6. Does an empty or near-empty parse result count as a failure?

A resume that validates (over 200 characters, under the limits) can still parse to almost nothing
— a one-page CV in a layout the model reads as a single block.

**A) No special case.** Whatever comes back goes to the review screen; the user corrects it.

**B) Treat "fewer than N items" as a parse failure** and take the Q2 failure path.

**C) No special case, but warn** on the review screen when the parse looks thin, naming what to
check.

**D) Other** — please describe.

**Recommendation: C.** B needs a threshold nobody can justify — a genuine two-job resume might be
six items — and getting it wrong means rejecting a correct parse. A is right that the user decides,
but says nothing when the screen shows three items for a two-page resume, which is the moment they
most need to be told to look. C is A plus a sentence.

**[Answer]:** A. Do not add a threshold. Always show one line on the review screen: "Please check that every line is correct and in the right place."

---

## 5. Open items carried into this stage

| Item | Status |
|---|---|
| `parse_resume()` LLM parameter | **CLOSED** by the team's decision, 2026-12-16. Applied to `component-methods.md` |
| `execution-plan.md` prose says "the 8-step wizard" while FR-902, `components.md` and US-FOUNDATION-01 all say nine | **Still open.** Flagged three times, never fixed. A one-word documentation error in a plan document, with no code consequence — it will be corrected in the Build and Test pass unless you want it done sooner |

---

## 6. Impact assessment (Standing Rule 1)

Only Q4 = A would change an approved requirements or stories document:

- `requirements.md` §5.1 — a new FR for the move operation, and FR-130 amended to list it
- `stories.md` US-RESUME-02 — a new acceptance criterion
- `requirements.md` §14 counts and §15 revision history

Nothing else in §4 touches either document. **No document will be changed until you approve this
plan**, per the rule.


---

## 7. Answers received 2026-12-16T19:06:02Z — plan APPROVED

| Q | Answer | Additions the team specified |
|---|---|---|
| Q1 | **A** — line indices | Each line number used at most once; an item's lines must be consecutive; code strips leading bullet marks and joins wrapped lines; section titles returned separately and accepted only if they look like one (short, no digits), otherwise kept under `other` so no content is lost |
| Q2 | **A** — deterministic fallback, **no retry** | `structured()` already retries transients (NFR-307) and a second call would break NFR-405. Missed lines go under `other` and are **not** a failure. Failure message fixed verbatim |
| Q3 | **A** | **Already settled** in Foundation `domain-entities.md` §7, including entry-less `skl1`. This question should not have been asked — see §8 |
| Q4 | **A** — add move | A "Move to" list of existing headings. `requirements.md` and `stories.md` changes approved. Creating new headings by hand is out of MVP scope, recorded as a known limitation |
| Q5 | **A** | — |
| Q6 | **A** — no threshold | One line, always: "Please check that every line is correct and in the right place." |

**Correction to my Q2 recommendation.** I recommended C (one retry, then fall back). The team chose
A and gave the reason I had missed: `LLMClient.structured()` already retries transient failures
once (NFR-307), so an application-level retry would be a *second* LLM call for one flow, which
NFR-405 forbids. My recommendation would have shipped a requirement violation.

## 8. Q3 should not have been asked

The ID scheme was fully settled in `construction/foundation/functional-design/domain-entities.md`
§7 — the allocation table, the prefixes `edu/exp/prj/skl/oth`, and the entry-less `skl1` form. I
checked `inception/application-design/` and stopped when no file by that name existed there,
rather than searching for the content. This is the second needless question of the project (the
first was session-ID generation at NFR Design Q1). The rule now in force: grep every approved
document, including the per-unit ones under `construction/`, before writing any question.

## 9. Documents changed under Q4 = A (approved)

| Document | Change |
|---|---|
| `requirements.md` §5.1 | **FR-134 added**; FR-130 amended to list the move |
| `requirements.md` §10 | Heading creation recorded as out of scope |
| `requirements.md` §14 | Active functional count 73 → **74** |
| `requirements.md` §15 | Sixth revision entry of the day |
| `stories.md` US-RESUME-02 | **AC 8** (move) and **AC 9** (rebuild grouping after fallback); Covers list gains FR-134 |


---

## 10. Extension compliance (Functional Design scope)

Enabled extensions only. **Resiliency Baseline is opted out** and its rules file was never loaded.
Property-Based Testing is in **Partial** mode: PBT-02, 03, 07, 08, 09 enforced; the rest advisory.

| Rule | Status | Note |
|---|---|---|
| SECURITY-05 Input validation | **Compliant** | `business-rules.md` §1 specifies all six intake checks with their messages; `ParsedGrouping` constrains the model's output by schema |
| SECURITY-04 HTTP security headers | **N/A at this stage** | Applied process-wide by Foundation's `SecurityHeadersMiddleware`; this unit adds no new response path |
| SECURITY-06 Least-privilege access | **N/A** | No cloud resources; local-only app |
| SECURITY-01 Secrets management | **Compliant** | This unit introduces no credential; the key stays in `backend/.env` |
| SECURITY-09 to 15 | **N/A at this stage** | No logging, transport, crypto or dependency decisions are taken in Functional Design; all inherited from Foundation |
| PBT-02 Round-trip properties | **Compliant** | P-RP-2 is a round-trip: item text must be derivable from its source lines by bullet-strip and whitespace-collapse alone |
| PBT-03 Invariant properties | **Compliant** | P-RP-1 (no line lost), P-RP-3 (no line reused), P-RP-4 (lines consecutive), P-RP-6 (move preserves text) |
| PBT-07 Generator design | **Deferred to Code Generation** | Generators for arbitrary resume text and arbitrary model output are specified there, not here |
| PBT-08 Shrinking | **Deferred to Code Generation** | — |
| PBT-09 Framework selection | **Compliant** | Hypothesis, already chosen project-wide; no CI in this project (NFR-508 is out of scope) |

No blocking findings.

---

## 11. Corrections from the team's review — APPROVED 2026-12-16T19:06:02Z

Stage approved with seven corrections. Each was checked against the approved documents first; none
conflicts, and two are required consequences of invariants Foundation already specified.

| # | Correction | Verdict |
|---|---|---|
| 1 | C4 still loses content — `Python, SQL` and `Analyst Intern, Example Co` both pass "≤5 words, no digit" | **Right, and the worse bug of the two reviews.** C4 now requires every word to be in a closed vocabulary. Both examples are required tests |
| 2 | A moved bullet must take the destination's section; a heading's section change applies to its whole entry; a bullet cannot change section alone | **Right — RI-4.** `domain-entities.md` §7 enforces it with a model-list validator and property P-ID-5, so my version would have failed validation the moment a move committed |
| 3 | State how entries are built | **Added** — §2.2: nearest heading above; an entry ends at the next heading, a section title, or a change of section |
| 4 | AC 9 promises moving, but a fallback produces no headings | **Right.** Rewritten to edit/merge/split/delete or re-submit. The Move control is now hidden when `entries` is empty |
| 5 | Specify resume replacement and the contact endpoint | **Added** — §5. Replacement retires every old ID (RI-3); saving contact marks nothing stale. **One ownership conflict raised, below** |
| 6 | V6 talks about a file; a short paste needs its own message | **Right.** Split into V6a/V6b; FR-114 amended |
| 7 | The upload file stays a `BytesIO`, never in the Pydantic model | **Agreed** — carried to the code plan, §12 |

### Open question — RESOLVED 2026-12-16 (team's decision)

Foundation's `business-logic-model.md` §7 declared two routes that Unit 1 **never implemented and
never recorded as gaps**. Both are now owned by the unit whose screen calls them; Foundation keeps
the models and services unchanged.

| Route | Now owned by | Rationale |
|---|---|---|
| `PATCH /api/sessions/{sid}/contact` | **Unit 5** (`app/api/resume.py`) | Only the step 2 review screen uses it |
| `POST /api/sessions/{sid}/facts` | **Unit 2** (`app/api/facts.py`) | Unit 2's definition already listed `app/api/facts.py`; the §7 row was simply wrong |

Both are recorded as known Unit 1 gaps in `foundation/code/code-summary.md`. A third omission was
found while applying this: `PUT /api/sessions/{sid}/step` **was** built and tested but had never
been added to the §7 table either — so the table was wrong in both directions.

## 12. Carried to the Unit 5 code plan — not started

| Item | Constraint |
|---|---|
| Upload transport (correction 7) | The file arrives as a multipart `UploadFile` and stays a `BytesIO`. **It never enters `ResumeUpload` or any other Pydantic model** (FR-115, NFR-102). To be stated plainly in the code plan so nobody "tidies" it into the model |
| Required tests | `Python, SQL` and `Analyst Intern, Example Co` are not section titles (correction 1) |
| Generators and shrinking | PBT-07 and PBT-08, deferred from §10 |
