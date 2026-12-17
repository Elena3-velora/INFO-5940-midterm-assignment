# User Stories: Storywell

**Stage**: INCEPTION — User Stories
**Date**: 2026-11-22; **amended 2026-12-16**
**Basis**: `requirements.md` (approved 2026-11-22), per the approved
`story-generation-plan.md`

> **Amendment 2026-12-16**: US-SUGGEST-06 and US-SUGGEST-07 (bullet reordering) were **cut from
> the MVP** by team decision, together with FR-501 to FR-505. Both were Could-priority; no Must
> or Should story was affected. Totals after that cut were 24 stories (22 Must, 2 Should, 0 Could);
> the second 2026-12-16 cut removed US-SUGGEST-08, so the **active total is 23 stories (22 Must,
> 1 Should, 0 Could)**. See
> `requirements.md` §15 for the full change record. The group order below already matches the
> 2026-12-16 build order (Foundation → Resume Pipeline → JD & Matching → Suggestions &
> Verification → Cover Letter → Export).

## How to Read This Document

- **Grouping**: one group per `requirements.md` §11 unit of work — the Foundation unit, then
  the five vertical feature slices (Resume Pipeline, JD & Matching, Suggestions &
  Verification, Cover Letter, Export) — in the 2026-12-16 build order. Stories within a group
  are ordered by wizard step (FR-902).
- **IDs**: slice-prefixed (`US-FOUNDATION-`, `US-RESUME-`, `US-MATCH-`, `US-SUGGEST-`,
  `US-COVER-`, `US-EXPORT-`), numbered sequentially within the slice; numbers are never reused.
- **Persona**: the one primary persona the story most directly serves (see `personas.md`).
- **Priority**: MoSCoW. Must = needed for one complete, truthful flow from upload to export.
  Should = valuable, but the flow still works without it. Could = first to cut if time is
  short. No story is labeled Won't — out-of-scope items stay in `requirements.md` §10.
- **Covers**: the requirement ID(s) this story is built from, so traceability does not depend
  on the story ID.
- **Cross-ref**: a note pointing to another story that already covers shared behavior, instead
  of duplicating it (used for the LLM-refusal and staleness/export-block stories).
- **Acceptance criteria**: Given/When/Then, 2–4 per story, using the exact status and flag
  names from `requirements.md` (`found`, `needs_confirmation`, `not_found`,
  `unsupported_number`, `verb_inflation`, `invalid_source_ids`).

Internal-only requirements with no direct user action of their own (FR-101, FR-102, FR-103,
FR-115, FR-120's raw parsing step, the data models, the in-memory session store, the LLM
client wrapper, and the API contract shape) are not stories here — they are implemented as
part of the Foundation unit of work and remain specified only in `requirements.md`.

---

## Foundation Unit

### US-FOUNDATION-01 — Navigate the wizard with a sense of progress
**As a** user tailoring my resume, **I want** a single step visible at a time with a progress
indicator and the ability to go back, **so that** I always know where I am and can revisit an
earlier step without losing my place.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-901, FR-902

**Acceptance Criteria**
1. Given I am anywhere in the flow, When the screen loads, Then I see a visible progress
   indicator showing which of the 9 wizard steps I'm on.
2. Given I am on any step, When I choose to go back, Then I return to the previous step with
   my prior inputs preserved.
3. Given the full flow, When I move forward normally, Then the steps occur in this order:
   resume upload → parsed resume review → JD input → requirement list review → requirement
   checklist → follow-up questions → suggestions → cover letter → export.

---

### US-FOUNDATION-02 — Know when my results are out of date
**As a** user, **I want** to be told when going back and changing an earlier answer makes my
later results stale, and to be stopped from exporting stale results, **so that** I never submit
a resume or cover letter built from an answer I've since changed.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-903, FR-903.1, FR-903.2, FR-904

**Acceptance Criteria**
1. Given I have already generated matches, suggestions, or a cover letter draft, When I go
   back and change my resume or the requirement list, Then those dependent results are marked
   out of date.
2. Given a dependent result is marked out of date, When I reach the export step, Then export
   is blocked until I regenerate that result.
3. Given I regenerate the out-of-date result, When regeneration completes, Then the block is
   lifted and export becomes available again.
4. Given I have already generated a cover letter draft, When I change a suggestion decision or
   add a confirmed fact, Then the cover letter — and only the cover letter — is marked out of
   date, so the letter can never contain text I have since rejected. *(FR-903.1, added
   2026-12-16)*
5. Given I never generated a particular result, When I reach the export step, Then that result
   does not block my export. *(FR-903.2, added 2026-12-16)*

---

### US-FOUNDATION-03 — Know my data stays private
**As a** user, **I want** to be told how my resume data is handled and know nothing is saved
after my session, **so that** I feel safe uploading personal information.

- **Persona**: Student Seeking an Internship
- **Priority**: Must
- **Covers**: NFR-104, NFR-101, NFR-105

**Acceptance Criteria**
1. Given I am using the app, When I view the resume upload screen, Then the UI states that my
   resume text is sent to the Anthropic API for processing — before I submit it.
2. Given I finish or abandon my session, When the session ends, Then no resume content, JD
   text, or confirmed facts are retained anywhere.
3. Given I return to the app later, When I look for a saved history or account, Then none
   exists — there are no user accounts and no saved history.

---

### US-FOUNDATION-04 — Get a clear message if generation fails
**As a** user, **I want** a plain, consistent message when the assistant can't generate a
result, **so that** I know to retry instead of seeing a broken or partial result.

- **Persona**: Student Seeking an Internship
- **Priority**: Must *(see note below)*
- **Covers**: NFR-303, NFR-301
- **Cross-referenced by**: US-MATCH-01 (requirement extraction/matching), US-SUGGEST-01
  (suggestion generation), US-COVER-01 (cover letter draft) — resolved via the
  `story-generation-clarification-questions.md` answer: one dedicated Foundation-unit story,
  not duplicated per slice, because every LLM call goes through the single client wrapper
  (NFR-301) and the failure message is identical regardless of which step triggered it.

**Acceptance Criteria**
1. Given the LLM refuses to respond or hits the max-token limit, When that call returns, Then
   I see "could not generate, please retry" and nothing partial is shown.
2. Given this failure happens during requirement extraction, matching, suggestion generation,
   or cover letter drafting, When it occurs, Then the same message and behavior apply
   regardless of which step triggered the call.

> **Note (priority, flagged for confirmation)**: `story-generation-plan.md` Q8 enumerated
> Must-priority FR groups and "the privacy and security NFRs" but did not explicitly name
> NFR-3xx (Reliability and LLM Handling). This story is labeled **Must** because a working
> upload-to-export flow cannot tolerate an unhandled LLM failure — consistent with Q8's own
> definition of Must ("needed for one complete flow... with the truthfulness and privacy
> rules intact"). Flagged here for explicit confirmation during story review, the same way
> `requirements.md` assumption A-1 was flagged during Requirements Analysis.

---

## Resume Pipeline

### US-RESUME-01 — Upload or paste my resume
**As a** user, **I want** to provide my resume as a PDF, DOCX, or pasted text, with clear
rejection messages when my input can't be used, **so that** I can get started without
confusion.

- **Persona**: Student Seeking an Internship
- **Priority**: Must
- **Covers**: FR-110, FR-111, FR-112, FR-113, FR-114

**Acceptance Criteria**
1. Given a valid PDF, DOCX, or pasted plain text resume, When I submit it, Then it is accepted
   for parsing.
2. Given a file with the wrong extension, a mismatched file signature, or a file over the size
   or page limit, When I submit it, Then it is rejected with a clear reason before parsing.
3. Given pasted resume text over 20,000 characters, When I submit it, Then it is rejected.
4. Given a PDF whose extracted text is under 200 characters, When I submit it, Then it is
   rejected as a likely scanned PDF and I'm told to paste my resume text instead.

---

### US-RESUME-02 — Review and correct my parsed resume
**As a** user, **I want** to see how my resume was broken into items and fix any mistakes
before anything else happens, **so that** every later step works from a resume that's actually
correct.

- **Persona**: International Student
- **Priority**: Must
- **Covers**: FR-120, FR-130, FR-131, FR-132, FR-133, FR-134

**Acceptance Criteria**
1. Given my resume has been parsed, When I view the review screen, Then I see each item with a
   stable ID, a section label (education/experience/project/skills/other), and its text,
   **with each experience or project heading shown above its own bullets**.
2. Given a parsing mistake, When I edit text, change a section label, merge items, split an
   item, or delete an item, Then my correction is applied.
3. Given I confirm my corrections, When I move to the JD step, Then the corrected item list
   — not the original parse — is used for matching, source attribution, verification, and
   export.
4. Given my resume has been parsed, When I view the review screen, Then my contact details
   (name, email, phone, location, links) are shown in an editable panel above the item list,
   pre-filled wherever the parser found them. *(FR-132, FR-133, added 2026-12-16)*
5. Given the parser could not find a contact field, When I view the panel, Then the field is
   empty and I can type it in. *(FR-133, added 2026-12-16)*
6. Given my name is empty, When I reach the export step, Then export is blocked with a clear
   message telling me the name is required; every other contact field is optional.
   *(FR-133, added 2026-12-16)*
7. Given I try to merge two items that belong to different entries, When I confirm the merge,
   Then it is rejected with a clear message explaining that a merged item must belong to one
   entry. *(Foundation Functional Design, 2026-12-16)*
8. Given a bullet was grouped under the wrong heading, When I choose another heading from the
   "Move to" list, Then the bullet moves to that entry and the item list shows it there.
   *(FR-134, Resume Pipeline Functional Design, 2026-12-16)*
9. Given automatic grouping failed and every line is listed under "other", When I review the
   list, Then I can edit, merge, split or delete every line, or go back and submit my resume
   again. *(FR-120 fallback, Resume Pipeline Functional Design, 2026-12-16; corrected at the
   team's review the same day — the first wording promised moving, but a fallback produces no
   headings, so there is nothing to move to)*

---

## JD & Matching

### US-MATCH-01 — Paste a job description and extract its requirements
**As a** user, **I want** to paste a job description and have its requirements pulled out
automatically, **so that** I don't have to manually list what the job is asking for.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-201, FR-210, FR-113
- **Cross-ref**: see US-FOUNDATION-04 for what happens if this LLM call fails.

**Acceptance Criteria**
1. Given a job description, When I paste it as text, Then it is accepted (scraping job sites
   is out of scope).
2. Given the pasted JD, When extraction runs, Then I receive a list of discrete requirements as
   a validated, structured list.
3. Given pasted JD text over 15,000 characters, When I submit it, Then it is rejected.

---

### US-MATCH-02 — Review and edit the extracted requirements
**As a** user, **I want** to add, fix, or remove requirements the system extracted from the
JD, **so that** matching runs against a requirement list I trust.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-211, FR-212

**Acceptance Criteria**
1. Given the extracted requirement list, When I add, edit, or delete a requirement, Then my
   change is applied to the list used for matching.
2. Given matching has already run, When I change the requirement list afterward, Then matching
   runs again on the updated list.

---

### US-MATCH-03 — See every JD requirement checked against my resume
**As a** user, **I want** every requirement from the JD labeled against my resume with its
supporting evidence, **so that** I can see exactly where I match and where the real gaps are.

- **Persona**: Student Seeking an Internship
- **Priority**: Must
- **Covers**: FR-220, FR-221, FR-222, FR-223, FR-224
- **Note**: FR-222/FR-223 updated by the change request of 2026-11-22 after User Stories
  review — see `requirements.md` §15.

**Acceptance Criteria**
1. Given the requirement list, When matching completes, Then every requirement appears exactly
   once with one of three statuses — `found`, `needs_confirmation`, or `not_found` — and none
   are silently omitted.
2. Given a requirement with only partial evidence in my resume, When it is matched, Then it is
   labeled `needs_confirmation` (not `found`) and triggers a follow-up question about the
   depth of that experience.
3. Given a requirement's status, When I view the checklist, Then `found` always shows **at
   least one** supporting evidence ID labeled "evidence" (a `found` match can never have zero
   evidence); `needs_confirmation` may show partial evidence labeled "partial evidence"; and
   `not_found` always shows no evidence. Both invariants — `found` implies non-empty
   `evidence_ids`, and `not_found` implies empty `evidence_ids` — are property-tested per
   FR-223.

---

### US-MATCH-04 — Answer follow-up questions in manageable rounds
**As a** user, **I want** to be asked about JD requirements my resume doesn't clearly show,
in small rounds ordered by importance, **so that** I'm not overwhelmed and the most important
gaps get addressed first.

- **Persona**: Student Seeking an Internship
- **Priority**: Must
- **Covers**: FR-301, FR-310, FR-311, FR-312

**Acceptance Criteria**
1. Given requirements lacking sufficient evidence, When the system determines which need a
   question, Then it generates a follow-up question for each.
2. Given multiple follow-up questions, When they're presented, Then they come in rounds of 3,
   ordered by how strongly the JD emphasizes each requirement.
3. Given I finish a round, When I'm prompted, Then I can choose "answer more" or "continue to
   suggestions."
4. Given a requirement's question is skipped or never reached because I moved on, When I
   proceed, Then that requirement stays unconfirmed and is not used in the resume or cover
   letter.

---

### US-MATCH-05 — Confirm a fact by answering a follow-up question
**As a** user, **I want** my answer to a follow-up question to become a fact the system can
use later, in my own words, **so that** my real experience can be used without putting words
in my mouth.

- **Persona**: Student Seeking an Internship
- **Priority**: Must
- **Covers**: FR-320, FR-321

**Acceptance Criteria**
1. Given I answer a follow-up question, When I submit my answer, Then it is stored as a
   confirmed fact containing the question asked and my answer verbatim, in my own words.
2. Given I answer "no" to a question, When I submit that answer, Then it is recorded but
   creates no usable source material.

---

## Suggestions & Verification

### US-SUGGEST-01 — See rewrite suggestions grouped by why they exist
**As a** user, **I want** to see suggested rewrites next to my original lines, with their
source shown, and grouped by whether they're JD-driven or just weakly worded, **so that** I
can focus on what matters most to the job I'm applying for.

- **Persona**: International Student
- **Priority**: Must
- **Covers**: FR-401, FR-410, FR-411, FR-413, PR-2.1, PR-2.2, PR-2.3, NFR-505
- **Cross-ref**: see US-FOUNDATION-04 for what happens if this LLM call fails.

**Acceptance Criteria**
1. Given a resume line with a suggestion, When I view it, Then the suggestion is shown next to
   the original line with its source displayed.
2. Given my resume and the JD, When I press the button to generate suggestions, Then every
   **bullet** that is evidence for a JD requirement is offered for a rewrite, and bullets judged
   weakly worded may also get one; **a bullet the model leaves alone shows no suggestion and
   keeps its original text**, and no bullet gets more than one. **Entry headings are excluded** — my company names, job titles, degrees and
   dates are never rewritten, though they may still be cited as evidence for a requirement and
   as the source of a bullet's rewrite. *(FR-410 as amended 2026-12-16, twice)*
3. Given both kinds of suggestions exist, When I view the suggestions screen, Then JD-driven
   and weakly-worded suggestions appear as two separate, visually distinct groups, and a
   suggestion is JD-driven exactly when its bullet is evidence for a requirement (set by code,
   not by the model).
4. Given a generated suggestion, When it is produced, Then it avoids empty phrases and
   repeated JD-keyword stuffing and preserves my real seniority level and tone (PR-2.1–PR-2.3);
   this is checked manually during the truthfulness evaluation set (NFR-505).

---

### US-SUGGEST-02 — Trust that suggestions are checked before I see them
**As a** user, **I want** every suggestion checked by code before it reaches me, **so that** I
never see an invented number or an exaggerated verb presented as a clean suggestion.

- **Persona**: International Student
- **Priority**: Must
- **Covers**: FR-420, FR-421, FR-422, FR-423, FR-424, NFR-504

**Acceptance Criteria**
1. Given a proposed suggestion, When it is generated, Then it passes through `verify_suggestion`
   before ever reaching the UI.
2. Given a proposed suggestion contains a number not present in any of its sources, When it is
   verified, Then it is flagged `unsupported_number`.
3. Given a proposed suggestion uses a verb implying more seniority than any source verb, When
   it is verified, Then it is flagged `verb_inflation`.
4. Given a proposed suggestion has empty `source_ids`, or a `source_id` not present in my
   session, When it is verified, Then it is flagged `invalid_source_ids`.
5. Given a proposed suggestion names a tool or skill from the JD or requirements (for example
   "AWS") that none of its sources mention, When it is verified, Then it is flagged
   `unsupported_term`; an ordinary word capitalised only because it starts a sentence is never
   flagged. A common tool name (for example "pandas" or "Kubernetes") is flagged in any case
   even if the JD never mentions it. *(Added 2026-12-16, FR-424)*
6. Given a bullet from one job, When its rewrite cites a line from another job, Then that source
   is removed before checking, so a number or role borrowed from the other job is flagged.
   *(Added 2026-12-16, FR-413)*

---

### US-SUGGEST-03 — See only traceable suggestions, with flagged ones clearly marked
**As a** user, **I want** suggestions that can't be traced to my resume to be hidden, and
suggestions with a specific problem to be clearly marked and require a fix, **so that** I'm
never shown something untraceable, and I know exactly what to fix before accepting something
flagged.

- **Persona**: International Student
- **Priority**: Must
- **Covers**: FR-430, FR-431
- **Note**: what happens once a flag is cleared by re-verification is covered in
  US-SUGGEST-05 (FR-432), not here — moved per the 2026-11-22 story review, so that cutting
  the Should-priority US-SUGGEST-05 can never leave this Must story depending on it.

**Acceptance Criteria**
1. Given a suggestion flagged `invalid_source_ids`, When the suggestion list is shown, Then it
   is dropped from the list, and I instead see a count of withheld suggestions (e.g. "2
   suggestions were withheld because they could not be traced to your resume") without
   exposing the untraceable text.
2. Given a suggestion flagged `unsupported_number`, `verb_inflation` or `unsupported_term`, When
   I view it, Then it shows a warning badge naming the flag, and I cannot accept it as-is — I must edit it first.

---

### US-SUGGEST-04 — Accept, reject, or edit each suggestion
**As a** user, **I want** to decide line by line whether to accept, reject, or edit each
suggestion, **so that** the final resume is one I actually agree with.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-440, FR-441, FR-412, FR-444

**Acceptance Criteria**
1. Given a suggestion, When I accept, reject, or edit it, Then its status is tracked as
   `pending`, `accepted`, `rejected`, or `edited` accordingly.
2. Given I edit a suggestion's text myself, When I save my edit, Then that text is treated as
   confirmed by my own authorship.
3. Given a line whose suggestion I rejected, left pending, or that never received a suggestion,
   When the final resume content is assembled, Then that line's original text is used — it is
   never deleted.
4. Given a flagged suggestion, When I save its text unchanged as an edit, Then the save is
   rejected; When I save changed text, Then it is my own words and its warnings are cleared.
   *(Added 2026-12-16, FR-441)*
5. Given I have already decided on a suggestion, When I change my mind, Then I can choose again,
   and only the cover letter is marked out of date. Given I regenerate suggestions, Then all
   suggestions are replaced and every decision starts again as pending. *(Added 2026-12-16,
   FR-440)*
6. Given suggestions have been generated and are current, When some are still pending, Then I
   can still continue to the cover letter. *(Added 2026-12-16, FR-444)*

---

### US-SUGGEST-05 — Confirm a flagged suggestion is actually true
**As a** user, **I want** to tell the system a flagged claim is true and back it up in my own
words, **so that** I don't lose a suggestion just because the system couldn't verify it on its
own.

- **Persona**: Student Seeking an Internship
- **Priority**: Should
- **Covers**: FR-330, FR-331, FR-332, FR-333, FR-334, FR-432
- **Note (cross-slice ownership)**: per `requirements.md` §11, the
  `POST /api/sessions/{sid}/facts` endpoint this story uses belongs to the JD/Matching unit of
  work even though the user takes this action from the Suggestions screen; Units Generation
  will assign the explicit cross-slice owner.
- **Note (moved criterion)**: criterion 4 moved here from US-SUGGEST-03 per the 2026-11-22
  story review, so a Must-priority story never depends on a Should-priority one.

**Acceptance Criteria**
1. Given a flagged suggestion I know is true, When I use the "this is true, let me confirm it"
   control and type the supporting detail in my own words, Then a new confirmed fact is
   created via `POST /api/sessions/{sid}/facts`.
2. Given that new fact, When the originating suggestion is re-verified, Then only that
   suggestion is re-verified — no other suggestion is regenerated, so my existing accept/reject
   decisions are preserved — and the new fact's ID is added to that suggestion's `source_ids`
   before `verify_suggestion` runs.
3. Given the new fact exists, When I later reach the cover letter step, Then it is available as
   ordinary confirmed source material.
4. Given a flagged suggestion is cleared of all flags by this re-verification, When
   re-verification completes, Then it becomes an ordinary suggestion, acceptable without
   further editing.
5. Given the confirm form, When I type my detail, Then I see the hint "Include the tool, number
   or role itself.", and a plain "yes" does not clear the warning. *(Added 2026-12-16)*
6. Given any suggestion that cites one of my confirmed answers, When I view it, Then it shows
   "Uses your answer. Check that it belongs here." *(Added 2026-12-16, FR-334)*

---

### ~~US-SUGGEST-06 — Reorder bullets to highlight relevant experience~~ — **CUT 2026-12-16**
### ~~US-SUGGEST-07 — Trust that a reorder never loses or duplicates a bullet~~ — **CUT 2026-12-16**

Both stories were **cut from the MVP on 2026-12-16** by team decision, together with FR-501 to
FR-505 (`requirements.md` §5.5 and §15). They were the two **Could**-priority stories in this
document — the tier defined above as "first to cut if time is short" — and the cut was
pre-agreed in `unit-of-work-plan.md` Question 1 and recorded in Unit 3's tiered definition of
done in `unit-of-work.md`.

The story IDs are **retired, not reused** (per the ID rule in "How to Read This Document"), so
later story numbers were kept and all existing cross-references stay resolvable. Their full
text is preserved in git history at commit `87642b0` and in `requirements.md` §5.5.

Nothing else in this document depended on them: no other story cross-references either one, and
neither contributed an acceptance criterion to the truthfulness rule (PR-1), because reordering
was deliberately routed outside `verify_suggestion`.

---

### ~~US-SUGGEST-08 — Choose a writing style, including keeping my own voice~~ — **CUT 2026-12-16**

Cut from the MVP on 2026-12-16 by team decision, together with FR-601 to FR-604
(`requirements.md` §5.6 and §15). Team's reason: "it is a Should story, time is limited, and the
full flow works without it." All writing now uses **one natural, clear style**, which PR-2
already describes. The ID is retired, not reused. US-COVER-01 referred to this story for the
style; that note is updated. No acceptance criterion of PR-1 depended on it.

---

## Cover Letter

### US-COVER-01 — Get a cover letter draft built only from confirmed content
**As a** user, **I want** a cover letter draft built from my settled resume content and
confirmed facts, **so that** I get a useful starting draft without anything made up.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-701, FR-702, PR-2.1, PR-2.2, PR-2.3, NFR-505
- **Note**: written in the one natural, clear style (US-SUGGEST-08 was cut 2026-12-16); see
  US-FOUNDATION-04 for what happens if this LLM call fails.

**Acceptance Criteria**
1. Given my final resume content (accepted/edited suggestions, original text for rejected,
   pending, or unsuggested lines, and accepted bullet order) plus any confirmed facts, When the
   draft is generated, Then it uses only that material — no other source.
2. Given the draft is generated, When I view it, Then it is three to four short paragraphs on
   one page: opening, why this role, relevant evidence, closing.
3. Given the draft is generated, When it is produced, Then it avoids empty phrases and
   repeated JD-keyword stuffing and preserves my real seniority level and tone (PR-2.1–PR-2.3);
   this is checked manually during the truthfulness evaluation set (NFR-505).
4. *(Added 2026-12-16, Unit 4 FD)* Given a paragraph states a number, a higher verb level or a
   tool that none of its cited sources (or my typed company and role) supports, When the draft is
   shown, Then that paragraph shows a warning naming it, and I cannot continue with the letter
   until I edit it or regenerate (FR-707, FR-708).
5. *(Added 2026-12-16, Unit 4 FD)* Given I do not want a letter, When I reach the cover letter
   step, Then I can continue to export without one (FR-708).

---

### US-COVER-02 — Personalize the letter without the system guessing
**As a** user, **I want** to optionally supply a company name and role title, and have the
assistant never guess them on its own, **so that** the letter is only ever personalized with
details I actually gave it.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-703, FR-704

**Acceptance Criteria**
1. Given I provide or confirm a company name and role title (up to 100 characters each), When
   the letter is drafted, Then those details are used; if I don't, Then the assistant does not
   infer them from the JD.
2. Given the letter is drafted, When it opens, Then it uses the generic opening "Dear Hiring
   Manager," whether or not I supplied a company or role (FR-704 as amended 2026-12-16).

---

### US-COVER-03 — Edit the draft and see it formatted consistently
**As a** user, **I want** to edit the cover letter draft and have it formatted like a plain
business letter, **so that** it looks professional and consistent with my resume.

- **Persona**: International Student
- **Priority**: Must
- **Covers**: FR-705, FR-706

**Acceptance Criteria**
1. Given the draft, When I review it, Then I can edit it before export, paragraph by paragraph;
   an edit clears that paragraph's warnings, and saving a flagged paragraph unchanged is refused
   (FR-706 as amended 2026-12-16).
2. Given the draft is ready for export, When it is rendered, Then my name and contact details
   from the resume appear at the top, with no recipient address block and no placeholders.

---

## Export

### US-EXPORT-01 — Choose what to export and in what format
**As a** user, **I want** to choose whether to export my resume, my cover letter, or both, and
in DOCX or PDF, **so that** I get exactly the files I need for a given application.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-801, FR-802, FR-810, FR-811

**Acceptance Criteria**
1. Given the export step, When I choose, Then I can select resume, cover letter, or both, and
   DOCX or PDF.
2. Given I select both resume and cover letter, When they are exported, Then I receive two
   separate files in one `.zip`.
3. *(2026-12-17)* Given I have not written a cover letter, When I open the export step, Then
   the cover letter options are disabled and I can still export my resume.
4. *(2026-12-17)* Given my name is empty or my matches or suggestions are out of date, When I
   try to export, Then I see the exact reasons and nothing is exported; Given only my cover
   letter is out of date or has warnings, Then only exports that include the letter are
   refused.

---

### US-EXPORT-02 — Export a clean, ATS-friendly resume
**As a** user, **I want** my exported resume to use a plain, applicant-tracking-system-friendly
layout, **so that** it reads correctly wherever I submit it.

- **Persona**: Student Seeking an Internship
- **Priority**: Must
- **Covers**: FR-803, FR-806, FR-807, FR-809

**Acceptance Criteria**
1. Given my exported resume, When I open it, Then it is single-column and plain: name and
   contact at the top, a fixed section order (Education, Experience, Projects, Skills, then
   "Additional" for anything else, so no line is lost; empty sections left out), one font, bold
   section headers, and no color, tables, or icons. *(Amended 2026-12-17.)*
2. Given the export format I chose, When the file is generated, Then DOCX is written with
   `python-docx` and PDF with `fpdf2` — preserving my original upload's layout is out of scope.
3. Given the fixed section order, When I export, Then section reordering is not available
   (out of MVP scope).
4. *(2026-12-17)* Given my text holds a character the PDF font cannot show, When I export a
   PDF, Then I get a message naming that character and suggesting DOCX, and never a PDF with
   the character missing.

---

### US-EXPORT-03 — Export only content I've confirmed
**As a** user, **I want** my exported files to contain only my final resume content and
cover letter, in a consistent format, **so that** nothing unconfirmed or inconsistently
formatted ends up in what I submit.

- **Persona**: International Student
- **Priority**: Must
- **Covers**: FR-805, FR-804

**Acceptance Criteria**
1. Given my final resume content (accepted/edited suggestion text, original text for rejected,
   pending, or unsuggested lines, bullets in their original parsed order) and, if selected, the
   cover letter, When I export, Then the files contain exactly that — nothing else.
   *(The "accepted reordering" clause was removed by the 2026-12-16 scope cut.)*
2. Given both files are exported, When I open the cover letter, Then it uses the same font and
   plain business-letter layout as the resume (per US-COVER-03 / FR-705) — the two are one
   specification, not two conflicting ones.

---

### US-EXPORT-04 — Know if anything hasn't been reviewed before I export
**As a** user, **I want** a heads-up if I still have unreviewed suggestions when I reach
export, **so that** I know what I'm submitting without being blocked from exporting if that's
what I want.

- **Persona**: New Graduate
- **Priority**: Must
- **Covers**: FR-808, FR-412
- **Note**: this notice is informational and non-blocking, distinct from the blocking
  staleness check in US-FOUNDATION-02 (FR-904).

**Acceptance Criteria**
1. Given one or more suggestions are still `pending` when I reach export, When the export
   screen loads, Then I see a notice such as "N suggestions have not been reviewed."
2. Given that notice is shown, When I proceed to export anyway, Then export is not blocked, and
   the still-pending lines export with their original text.

---

## Story Count Summary

**As amended 2026-12-16** (US-SUGGEST-06 and US-SUGGEST-07 cut; then US-SUGGEST-08 cut). Groups are listed in the
2026-12-16 build order.

| Group | Stories | Must | Should | Could |
|---|---|---|---|---|
| Foundation Unit | 4 | 4 | 0 | 0 |
| Resume Pipeline | 2 | 2 | 0 | 0 |
| JD & Matching | 5 | 5 | 0 | 0 |
| Suggestions & Verification | 5 | 4 | 1 | 0 |
| Cover Letter | 3 | 3 | 0 | 0 |
| Export | 4 | 4 | 0 | 0 |
| **Total** | **23** | **22** | **1** | **0** |

Before the 2026-12-16 cut the totals were 26 stories (22 Must, 2 Should, 2 Could). **No Must or
Should story was affected** — the cut removed exactly the two Could-priority stories, so every
story remaining in this document is one the flow needs or materially benefits from.

The second 2026-12-16 cut removed **US-SUGGEST-08** (Should, writing style), leaving 23 stories
(22 Must, 1 Should). No Must story was affected.

Every functional and relevant non-functional requirement group in `requirements.md` §5–§6 is
covered by at least one story above, or is explicitly named in "How to Read This Document" as
internal-only and therefore out of scope for stories — with the exceptions of §5.5
(FR-501 to FR-505) and §5.6 (FR-601 to FR-604), which are no longer covered because they were cut
from the MVP.
