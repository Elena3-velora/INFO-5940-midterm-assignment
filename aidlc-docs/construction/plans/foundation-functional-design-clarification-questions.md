# Functional Design Clarification Questions: Unit 1 — Foundation

**Stage**: CONSTRUCTION — Functional Design (Part 1: Planning, Step 5 — ambiguity resolution)
**Unit**: Unit 1 — Foundation (build position 1 of 6)
**Date**: 2026-12-16
**Source**: the team's answers to `foundation-functional-design-plan.md`, recorded the same day
**Rule file**: `.aidlc-rule-details/construction/functional-design.md` Step 5

---

## Why this file exists

The team answered all eleven live questions, and **no answer was vague and no two answers
contradict each other**. Nine answers were accepted and recorded directly. Three answers
corrected the plan's own option text (Q4's verb tiers, Q5's matching rule, Q12's 502) and were
recorded as corrections. Two of the three gaps the team raised are signature fixes that need no
decision.

Three matters remain. Two are genuine conflicts with an **approved** requirement, which the team
asked to be raised before the design is written; the third is the Standing Rule 1 approval
prompt for the requirements and stories edits the answers imply.

Per Step 5 of `functional-design.md`, the design artifacts are **not** written until these are
answered.

---

## Question 1 — Where does contact review live in the wizard?

The team asked for "a separate contact model on the session that the user can review and edit".
Review needs a screen, and **FR-901 mandates one step per screen** while **FR-902 fixes the step
order at exactly nine steps**: resume upload → parsed resume review → JD input → requirement
list review → requirement checklist → follow-up questions → suggestions → cover letter → export.
**US-FOUNDATION-01 AC1** counts those nine steps in its acceptance criteria. Adding a screen
without deciding where it goes would silently break an approved requirement with a test behind
it.

A) **Fold contact review into step 2, the parsed resume review.** The FR-130 correction screen
gains a contact panel above the item list: name, email, phone, location, links — each editable,
each pre-filled from the parse where the parser found it. **FR-902 and US-FOUNDATION-01 are
unchanged; the step count stays nine.** The requirement text that changes is US-RESUME-02's
acceptance criteria, which already covers "review and correct my parsed resume".

B) **Add a tenth step** between parsed resume review and JD input, dedicated to contact details.
FR-901, FR-902 and US-FOUNDATION-01 AC1 are all amended from nine steps to ten.

C) **Put contact review on the export step (step 9)**, immediately before the details are
printed. Step count stays nine; FR-902 unchanged; US-EXPORT-02's acceptance criteria gain the
contact panel.

D) Other (please describe after the [Answer]: tag below)

**Recommendation: A.** The contact block is parsed from the resume (FR-705 says "from the
resume"), so step 2 is already the screen where the user is checking what the parser got right —
putting a mis-parsed phone number next to a mis-parsed bullet is one review task, not two.
Option B costs an amendment to three approved artifacts plus a new story, for a screen holding
five fields. Option C has a real argument — the details only matter at export, and reviewing
them eight steps earlier risks the user forgetting — but it splits the "check the parser's
work" task across the first and last screens, and it means a user who exports the cover letter
alone still meets a resume-shaped review screen. If the team prefers C, the design will
additionally show the contact block read-only in step 2 so nothing parsed goes unseen.

[Answer]:

---

## Question 2 — Where does contact information come from, and does it stay in the item list?

**FR-705** says the name and contact details come "from the resume", but `ResumeItem.section`
has no `contact` value, so a parsed contact block currently has nowhere to go except
`section="other"`. Whether those lines **also** remain as `ResumeItem`s decides two things the
later units build against: whether the export prints the contact block twice, and whether
`generate_suggestions()` can offer to rewrite the user's own phone number.

A) **The parser lifts the contact block out.** `parse_resume()` returns
`tuple[ContactInfo, list[ResumeItem]]`; the contact lines are **removed** from the item list.
`ContactInfo` holds `name: str`, `email: str | None`, `phone: str | None`,
`location: str | None`, `links: list[str]` — every field editable, and an empty `ContactInfo`
when the parser finds nothing, which the user fills in by hand.

B) **The contact lines stay as `ResumeItem`s** with `section="other"` **and** are copied into
`ContactInfo`.

C) **No parsing at all** — `ContactInfo` always starts empty and the user types their details.

D) Other (please describe after the [Answer]: tag below)

**Recommendation: A.** Option B duplicates the contact block in the export — once from
`ContactInfo` at the top per FR-803, once more inside the "other" section — and leaves the
contact lines visible to `generate_suggestions()` as ordinary rewritable text, which the team's
own instruction ("do not include it in matching, rewriting or cover letter prompts") forbids.
Option C contradicts FR-705's "from the resume" and makes the user retype what they just
uploaded. Note that option A changes `parse_resume()`'s return type, which is Unit 5's
signature — a frozen-interface change, which is why it is being decided now rather than at
Unit 5.

[Answer]:

---

## Question 3 — Approval for the requirements and stories edits (Standing Rule 1)

Standing Rule 1 requires a prompt before any document change that reaches `requirements.md` or
`stories.md`. The answers imply the edits below. Items marked **approved** were authorized in
the team's own answers and are listed only for completeness.

| # | Document | Edit | Status |
|---|---|---|---|
| 1 | requirements.md §7.3 / new §7 subsection | `ResumeItem` moves out of "Unchanged"; records `entry_id` and `kind` | **Approved** (Q2) |
| 2 | requirements.md §15 | Revision entry for the `ResumeItem` change | **Approved** (Q2) |
| 3 | requirements.md FR-903 | Extended: a suggestion decision change, or a new confirmed fact, marks the cover letter out of date | **Approved** (Q6) |
| 4 | stories.md US-FOUNDATION-02 | Acceptance criteria extended to match FR-903 | **Approved** (Q6) |
| 5 | requirements.md new §7 subsection | New `ContactInfo` model | **Needs approval** |
| 6 | requirements.md §5.1, new FR-132 | The parser shall extract the contact block into `ContactInfo` | **Needs approval** |
| 7 | requirements.md §5.1, new FR-133 | The user shall be able to review and edit every contact field before export | **Needs approval** |
| 8 | requirements.md §6.1 (Privacy, NFR-1xx), new NFR-106 | Contact details shall never be included in any LLM prompt — not matching, not rewriting, not the cover letter | **Needs approval** |
| 9 | requirements.md FR-705, FR-803, FR-804 | Cross-reference `ContactInfo` instead of leaving "from the resume" undefined | **Needs approval** |
| 10 | stories.md US-RESUME-02 **or** US-EXPORT-02 | Acceptance criteria for the contact panel — which story depends on Question 1 | **Needs approval** |
| 11 | requirements.md FR-901, FR-902; stories.md US-FOUNDATION-01 | Nine steps → ten — **only if Question 1 is answered B** | **Conditional** |

Two things deliberately **not** on this list:

- **FR-421 is not amended.** Q5's value-and-unit rule is how "appear in no source" is
  implemented, not a change to what FR-421 requires. It is recorded in `business-rules.md` and
  in the plan's "Departures from `technical-environment.md` §9" table.
- **FR-430 is not amended.** It already requires the withheld count; only
  `component-methods.md`'s return type was wrong.

A) **Approve every edit above**, with item 11 applied only if Question 1 is answered B.

B) **Approve every edit, but number the contact requirements inside §5.8 (Export)** rather than
§5.1 (Resume Pipeline), on the grounds that FR-705 and FR-803 are the consumers.

C) **Approve only items 1 to 4** (those already authorized) and defer the contact requirements
until after the design is written, accepting that the design will reference requirements that do
not yet exist.

D) Other (please describe after the [Answer]: tag below)

**Recommendation: A**, with the contact requirements in §5.1 as listed. The work happens in the
resume pipeline — the parser extracts the block and the user reviews it there — and FR-131
already establishes §5.1 as the place where "the corrected item list is treated as the original
resume for all later steps". Option C would leave the design citing FR-132, FR-133 and NFR-106
before they exist, which is exactly the undocumented-decision situation Standing Rule 2 was
adopted to prevent.

[Answer]:

---

## How to answer

Fill in a letter after each of the three `[Answer]:` tags. If you agree with every
recommendation, replying "all recommended" is enough — **A** for all three will be recorded,
and noted in `audit.md`.

Answering Question 1 as **A** or **C** keeps the nine-step wizard and leaves FR-901, FR-902 and
US-FOUNDATION-01 untouched. Answering **B** amends all three.

Once these are answered, Steps F to J of `foundation-functional-design-plan.md` proceed without
further questions: `domain-entities.md`, `business-logic-model.md`, `business-rules.md` and
`frontend-components.md` will be written, each with its Testable Properties section.
