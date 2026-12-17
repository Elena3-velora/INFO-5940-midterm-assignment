# Requirements: Storywell

**Status**: Approved 2026-11-22 (change request of 2026-11-22 applied — see §15)
**Stage**: INCEPTION — Requirements Analysis
**Depth**: Comprehensive
**Date**: 2026-11-22

---

## 1. Intent Analysis Summary

| Dimension | Assessment |
|---|---|
| **User request** | "Using AI-DLC, I want to start a new project. Please read vision.md and technical-environment.md, then begin the AI-DLC workflow." |
| **Request type** | New Project (greenfield) |
| **Scope estimate** | System-wide — FastAPI backend, React frontend, LLM pipeline, deterministic verification layer, document export |
| **Complexity estimate** | Complex |
| **Request clarity** | Clear — two detailed input documents, plus 15 verification answers and 5 clarification answers |
| **Project type** | Greenfield (no existing code; Reverse Engineering skipped) |

**Why comprehensive depth**: the scope is system-wide; the truthfulness rule is a
correctness-critical constraint that cuts across every feature rather than living in one
module; the system handles personal data; and it depends on an external LLM whose output
cannot be trusted by default. Each of these raises the cost of a missed requirement.

**Source documents**: `vision.md`, `technical-environment.md`,
`requirement-verification-questions.md` (15 answers),
`requirements-clarification-questions.md` (5 answers).

---

## 2. Product Summary

Storywell is a **local-only web application** that helps students and new graduates in the
North American job market tailor a resume and cover letter to a specific job description.
Every suggestion must be traceable to the user's original resume or to a fact the user
explicitly confirmed.

**Processing pipeline** (text representation):

```
create session
  -> upload/paste resume -> parse to ResumeItems -> USER REVIEWS AND CORRECTS ITEMS
  -> paste JD -> extract requirements -> USER REVIEWS AND EDITS REQUIREMENTS
  -> match evidence -> requirement checklist (found / needs_confirmation / not_found)
  -> follow-up questions in rounds of 3 -> ConfirmedFacts
  -> generate rewrite suggestions -> deterministic verification
  -> user accepts / rejects / edits each suggestion
  -> cover letter draft from accepted content + confirmed facts
  -> export (resume and/or cover letter, DOCX and/or PDF)
```

---

## 3. Target Users

Carried from `vision.md` Section 3. Personas are deferred to the User Stories stage.

| User type | Primary need |
|---|---|
| Student seeking an internship | Match limited experience (courses, class projects, part-time work) to a JD and describe it confidently |
| New graduate | Quickly select and reword the most relevant experience per application |
| International student | Natural, clear English that still sounds like them, without inflated language |

---

## 4. Cross-Cutting Product Rules

These are the product's defining constraints. Every functional requirement below is
subordinate to them. Derived from `vision.md` Section 6 "Product rules".

### PR-1: Every statement must be traceable to a real fact

- **PR-1.1** Only the parsed resume (as corrected by the user per FR-130) and `ConfirmedFact`
  entries may be used as source material.
- **PR-1.2** The system must never add jobs, skills, certificates, duties, numbers, or skill
  levels that do not appear in a source.
- **PR-1.3** Wording may be improved, bullet order may change within an entry, and relevant
  experience may be highlighted — but nothing may be exaggerated.
- **PR-1.4** If a JD requirement has no evidence, the system must ask the user. Unconfirmed
  information must never reach the resume or the cover letter.
- **PR-1.5** Every suggestion shown to the user must display the original text or confirmed
  answer it derives from.
- **PR-1.6** **The LLM proposes; deterministic code verifies.** No LLM output reaches the UI
  as a clean suggestion without passing `verify_suggestion`.

### PR-2: Writing must be natural, specific, and sound like the user

- **PR-2.1** Avoid empty phrases, excessive praise, and repeated JD keyword stuffing.
- **PR-2.2** Support each point with specific experience rather than accumulated adjectives.
- **PR-2.3** Preserve the user's real seniority level and tone.
- **PR-2.4** All generated content is an editable draft the user reviews and confirms.
- **PR-2.5** No claim is made that output will evade any AI-detection tool.

---

## 5. Functional Requirements

> **Defined term — "final resume content"**
>
> The resume as the user has settled it, namely:
>
> - the **accepted or edited text** of every suggestion the user accepted or edited (FR-440);
> - the **original text** of every line whose suggestion was **rejected**, is still
>   **pending**, or that never received a suggestion (FR-412);
> - bullets in their **original parsed order** within each entry, as corrected by the user in
>   FR-130. (Before the 2026-12-16 scope cut this bullet read "the accepted bullet order within
>   each entry (FR-505)"; bullet reordering is no longer in the MVP — see §5.5 and §15.)
>
> `ConfirmedFact` entries are additional confirmed source material alongside the final resume
> content. Both the cover letter (FR-701) and the export (FR-805) draw on final resume
> content, so **rejecting a suggestion never removes the user's original line** from either.

### 5.1 Session and Resume Input (FR-1xx)

| ID | Requirement | Source |
|---|---|---|
| FR-101 | The system shall create a session with a random ID (`secrets.token_urlsafe(16)`) via `POST /api/sessions`. | tech-env §4, §8 |
| FR-102 | Session state shall hold: parsed resume items, **contact details (`ContactInfo`, FR-132)**, JD text, extracted requirements, requirement matches, confirmed facts, suggestions and their statuses, and cover letter draft. (Reorder suggestions removed by the 2026-12-16 scope cut — see §5.5. Style choice and writing sample removed by the second 2026-12-16 scope cut — see §5.6.) | tech-env §4 |
| FR-103 | Sessions shall expire after 2 hours of inactivity. Restarting the server shall clear all sessions. | tech-env §4 |
| FR-110 | The system shall accept a resume as PDF upload, DOCX upload, or pasted plain text. | vision §6 |
| FR-111 | Uploads shall be validated by both file extension and file signature (`%PDF` for PDF, ZIP header for DOCX). | tech-env §8 |
| FR-112 | Uploads shall be rejected above 5 MB; PDFs shall be rejected above 4 pages. | tech-env §8 |
| FR-113 | Pasted resume text shall be capped at 20,000 characters; JD text at 15,000. (The 3,000-character writing-sample cap was removed with FR-602, 2026-12-16.) | tech-env §8 |
| FR-114 | If text is under 200 characters, the system shall reject the input, **with a message matched to how it arrived**: an uploaded file is rejected as a likely scanned PDF and the user is told to paste text instead; **pasted text is rejected as too short to be a resume**. | tech-env §8, amended 2026-12-16 (Resume Pipeline FD review) |
| FR-115 | Uploaded files shall be read into memory (`BytesIO`) and never written to disk or temp files. | tech-env §4, §7 |
| FR-120 | The system shall parse the resume into `ResumeItem` records, each with a stable ID, a section label (`education`/`experience`/`project`/`skills`/`other`), text, **an entry identifier, and a heading/bullet discriminator** so each experience or project heading stays grouped with its own bullets (see §7.3). | tech-env §5, Foundation FD Q2 2026-12-16 |
| FR-130 | **The user shall be able to correct the parsed item list before the JD step** — editing text, changing section labels, merging, splitting, deleting, **and moving a bullet to another entry (FR-134)**. | Q7 = A, amended 2026-12-16 |
| FR-131 | After this review, the corrected item list shall be treated as the original resume for all later steps, including matching, source attribution, verification, and export. | Q7 = A |
| FR-132 | **The system shall extract the resume's contact block into a `ContactInfo` record** (see §7.4) — name, email, phone, location, and links. Extraction shall be **deterministic code running before any resume text is sent to the LLM**, and the extracted lines shall be removed from the `ResumeItem` list so they are never offered for rewriting and never printed twice on export. | Foundation FD CQ1/CQ2 = A, 2026-12-16 |
| FR-134 | **The user shall be able to move a bullet from one entry to another** on the FR-130 review screen, choosing from a list of the headings that already exist. The moved bullet's old ID is retired and a new ID is minted under the destination entry, per the FR-130 mutation rules. **Creating a new heading by hand is out of MVP scope** (§10). | Resume Pipeline FD Q4 = A, 2026-12-16 |
| FR-133 | **The user shall be able to review and edit every contact field** on the parsed resume review screen (the same step as FR-130), including filling in fields the parser could not find. **The name is required before export**; every other field is optional. Export shall be blocked with a clear message while the name is empty. | Foundation FD CQ1/CQ2 = A, 2026-12-16 |

### 5.2 Job Description and Requirement Matching (FR-2xx)

| ID | Requirement | Source |
|---|---|---|
| FR-201 | The system shall accept the JD as pasted text. Scraping job sites is out of scope. | vision §6, §7 |
| FR-210 | The system shall extract a list of discrete requirements from the JD via the LLM, returned as a validated Pydantic model. | tech-env §3, §5 |
| FR-211 | **The user shall be able to add, edit, and delete extracted requirements before matching runs.** | Q9 = A |
| FR-212 | If the requirement list is changed after matching has run, matching shall run again on the updated list. | Q9 = A |
| FR-220 | The system shall produce a `RequirementMatch` per requirement with status `found`, `needs_confirmation`, or `not_found`, plus the evidence IDs supporting it. | tech-env §5 |
| FR-221 | **A requirement with only partial evidence shall be labelled `needs_confirmation`, not `found`**, and shall trigger a follow-up question about depth. | Q1 = B |
| FR-222 | **`evidence_ids` must be non-empty for `found`** (at least one evidence ID), **may be non-empty for `needs_confirmation`**, and must be empty only for `not_found`. The UI shall render the list as "evidence" for `found` and as "partial evidence" for `needs_confirmation`, displayed beside the follow-up question. | C3 = A, change request 2026-11-22 |
| FR-223 | Two invariants shall each be covered by a property-based test: (1) "`status == not_found` implies `evidence_ids` is empty"; (2) **"`status == found` implies `evidence_ids` is non-empty."** | C3 = A, change request 2026-11-22 |
| FR-224 | Every extracted requirement shall appear in the checklist with exactly one of the three statuses — no requirement may be silently omitted. | vision §4 |

### 5.3 Follow-Up Questions and Confirmed Facts (FR-3xx)

| ID | Requirement | Source |
|---|---|---|
| FR-301 | The system shall generate follow-up questions for requirements lacking sufficient evidence. The LLM judges which requirements need a question. | vision §6 |
| FR-310 | **Questions shall be presented in rounds of 3**, ordered by how strongly the JD emphasises each requirement, so the most important gaps come first. | Q2 = D |
| FR-311 | After each round the user shall choose "answer more" or "continue to suggestions". | Q2 = D |
| FR-312 | A requirement that is skipped, or never asked because the user moved on, shall remain unconfirmed and shall not be used in the resume or cover letter. | Q2 = D, PR-1.4 |
| FR-320 | A user answer shall be stored as a `ConfirmedFact` with the question asked and the user's answer **verbatim in their own words**. | tech-env §5 |
| FR-321 | A user may answer "no" to a question; this shall be recorded and shall not create usable source material. | tech-env §5 endpoint sketch |
| FR-330 | **A user shall be able to create a `ConfirmedFact` from the suggestions screen**, via a "this is true, let me confirm it" control on a flagged suggestion, typing the supporting detail in their own words. This uses the existing `POST /api/sessions/{sid}/facts` endpoint. **The request names the suggestion, so the fact is created and that suggestion re-checked in one request** (FR-331). | C4 = A, amended 2026-12-16 (Unit 3 FD) |
| FR-331 | On creating such a fact, **only the originating suggestion shall be re-verified**; no other suggestion shall be regenerated, so the user's existing accept/reject decisions are preserved. | C4 = A |
| FR-332 | Re-verification under FR-331 shall add the new `ConfirmedFact` ID to that suggestion's `source_ids` before running `verify_suggestion`. | Derived from C4 = A |
| FR-333 | A fact created under FR-330 shall be available to the cover letter step as ordinary confirmed source material. | C4 = A |
| FR-334 | **A confirmed fact may be used only in a bullet or skills line it clearly belongs to**, and the suggestion prompt shall say so. Every suggestion that cites a confirmed fact shall show the note **"Uses your answer. Check that it belongs here."** | Unit 3 FD decision 5, 2026-12-16 |

### 5.4 Rewrite Suggestions and Verification (FR-4xx)

| ID | Requirement | Source |
|---|---|---|
| FR-401 | The system shall generate line-by-line rewrite suggestions, each shown next to its original line with its source displayed. **Generation is one LLM call at `high` effort (NFR-306, NFR-405), started by a button.** For each bullet it rewrites, the model returns the bullet ID, the proposed text, the source IDs and a short reason. All writing uses **one natural, clear style** (FR-601 to FR-604 cut 2026-12-16). | vision §6, PR-1.5, amended 2026-12-16 (Unit 3 FD decision 1) |
| FR-410 | **Suggestion scope**: every bullet that is evidence for a JD requirement shall be **offered to the model** for a suggestion, and bullets the model judges weakly worded may also receive one. **The model may return no suggestion for a bullet, evidence bullets included; that bullet then shows no suggestion and keeps its original text (FR-412).** **Entry headings are excluded** — a heading (company, job title, degree, dates) may be cited as matching evidence and as a suggestion source, but is never itself rewritten (see §7.3). | Q6 = C, amended 2026-12-16 (twice; second time Unit 3 FD decision 2) |
| FR-411 | The two kinds shall be presented as **separate, visually distinct groups**, so JD-related changes remain the focus. **The group is set by code, never by the model**: `jd` if the bullet is in the `evidence_ids` of any requirement match, otherwise `wording`. | Q6 = C, amended 2026-12-16 (Unit 3 FD decision 3) |
| FR-412 | A line shall carry its **original text** (as corrected in FR-130) into the final resume content when it received no suggestion, when its suggestion was **rejected**, or when its suggestion is still **pending**. Rejecting a suggestion keeps the original line; it does not delete it. | Q6 = C, change request 2026-11-22 |
| FR-413 | Before verification, code shall keep **at most one suggestion per bullet**, drop suggestions for **unknown bullets or headings**, drop suggestions whose text is **unchanged** from the original, and **always add the original bullet's ID to `source_ids`**. **A bullet inside an entry may cite only items of its own entry and confirmed facts**; code removes any other live source before verification, so a claim it supported is flagged. An entry-less item, such as a skills line, may cite any live item. Nonexistent IDs are still withheld and counted (FR-430). | Unit 3 FD decision 2 and approval correction 1, 2026-12-16 |
| FR-420 | Every suggestion shall be verified by `verify_suggestion(proposed, source_ids, known)` before reaching the UI. | tech-env §3, §9, PR-1.6 |
| FR-421 | Verification shall flag numbers in the proposed text that appear in no source (`unsupported_number:<n>`). | tech-env §9 |
| FR-422 | Verification shall flag verbs implying greater seniority than any source verb (`verb_inflation:<verb>`). | tech-env §9 |
| FR-423 | Verification shall reject suggestions with empty `source_ids`, or any `source_id` not present in the session (`invalid_source_ids`). | tech-env §9 |
| FR-424 | **Verification shall flag a tool or skill name that appears in the JD text or the requirement list and in the proposed text, but in none of the cited sources** (`unsupported_term:<term>`) — for example "AWS" added when no source mentions it. Detection is deterministic: a word is a term if it is all capitals (`AWS`), has an inner capital (`PostgreSQL`), contains a digit or `+ # .` inside it (`C++`, `S3`, `Node.js`), or is capitalised somewhere other than the start of a sentence or line — **unless it also appears in lowercase in the JD or requirements**. A word capitalised only at the start of a sentence is never a term. Sources are compared case-insensitively. **In addition, a fixed list of about 80 common tool names (Python, Docker, Kubernetes, pandas, ...) is matched case-insensitively and flagged whether or not the JD mentions the tool**; words with an everyday meaning (Go, R, C, Excel) are left off the list and keep the exact-case rule. | Unit 3 FD decision 4 and approval correction 2, 2026-12-16; closes the NFR-504 skill gap |
| FR-430 | **Suggestions flagged `invalid_source_ids` shall be dropped from the list.** The UI shall display a count of withheld suggestions (e.g. "2 suggestions were withheld because they could not be traced to your resume") without exposing the untraceable text. | Q5 = X |
| FR-431 | **Suggestions flagged `unsupported_number`, `verb_inflation` or `unsupported_term` (FR-424, added 2026-12-16) shall be shown with a warning badge naming the flag**, and **shall not be acceptable as-is** — the user must edit them first, **or confirm them with a supporting detail, which is saved as a confirmed fact and triggers re-verification (FR-330 to FR-332, FR-432)** *(clarified 2026-12-17; the confirm path always existed in FR-432)*. | Q5 = X |
| FR-432 | If a suggestion flagged under FR-431 is cleared of all flags by re-verification following FR-330/FR-332, it shall become an ordinary suggestion and shall be acceptable without further editing. | Derived from Q5 = X + C4 = A |
| FR-440 | The user shall accept, reject, or edit each suggestion individually, with status tracked as `pending`/`accepted`/`rejected`/`edited`. **A decision may be changed later**; a change marks only the cover letter out of date (FR-903.1). **Regenerating replaces all suggestions, retires their IDs and resets every decision to `pending`.** | vision §6, tech-env §5, amended 2026-12-16 (Unit 3 FD decision 8) |
| FR-441 | Text the user types themselves (an edit) is the user's own words and is therefore confirmed by authorship. **Saving an edit clears the suggestion's flags; saving a flagged suggestion's text unchanged (ignoring whitespace) shall be rejected.** | Q5 = X, C4 = A, amended 2026-12-16 (Unit 3 FD decision 6) |
| FR-444 | **The user may continue past the suggestions step once suggestions have been generated and are not out of date, even with suggestions still pending** (FR-412, FR-808). | Unit 3 FD decision 9, 2026-12-16 |

### 5.5 Bullet Reordering (FR-5xx) — **CUT FROM MVP 2026-12-16**

**FR-501 to FR-505 were cut from the MVP on 2026-12-16** by team decision (see §15). Bullet
reordering is no longer built: the `ReorderSuggestion` type, `verify_reorder()`, the reordering
service and endpoints, the `ReorderReview` screen, and their tests are all out of scope. The
requirement IDs are retired, not renumbered, so existing traceability references remain
resolvable.

| ID | Requirement | Status |
|---|---|---|
| FR-501 | *(Was: suggest reordering bullets within a single entry, user accepts or rejects.)* | **CUT 2026-12-16** |
| FR-502 | *(Was: reorder suggestions use a separate `ReorderSuggestion` type on its own endpoint, outside `verify_suggestion`.)* | **CUT 2026-12-16** |
| FR-503 | *(Was: a proposed order must be an exact permutation of that entry's existing bullet IDs; failing suggestions dropped.)* | **CUT 2026-12-16** |
| FR-504 | *(Was: the FR-503 permutation rule covered by a property-based test.)* | **CUT 2026-12-16** |
| FR-505 | *(Was: reorders and rewrites independent; on export bullets appear in accepted order with accepted text.)* | **CUT 2026-12-16** |

The two remaining FR-5xx requirements are **scope exclusions, not features**, and therefore
stand unchanged — they describe what the system does *not* do, which is still accurate:

| ID | Requirement | Source |
|---|---|---|
| FR-506 | Suggesting which bullets to **drop** is out of MVP scope; users delete items themselves during the FR-130 review. | Q8 = B |
| FR-507 | Section order shall remain fixed, matching the export template. | Q8 = B, Q3 = A |

**Consequence of the cut**: bullet order within an entry is fixed at the order produced by
FR-120 parsing, as carried through the FR-130 review. FR-130 permits editing text, changing
section labels, merging, splitting, and deleting — it does **not** include reordering, so after
this cut there is no way, manual or suggested, to reorder bullets within the product. PR-1's
allowance that "order can change" remains true in principle and may return post-MVP.

### 5.6 Writing Style (FR-6xx) — **CUT FROM MVP 2026-12-16**

**FR-601 to FR-604 were cut from the MVP on 2026-12-16** by team decision (see §15). There is no
style choice and no writing sample: **all writing uses one natural, clear style**, which PR-2
already describes. `StyleChoice`, `writing_sample`, `get_style_context()` and the
`<writing_sample>` prompt tag are removed from the code. The IDs are retired, not renumbered.

| ID | Requirement | Status |
|---|---|---|
| FR-601 | *(Was: the user chooses `natural`, `professional` or `keep_my_voice`.)* | **CUT 2026-12-16** |
| FR-602 | *(Was: for `keep_my_voice`, the user may paste a writing sample of up to 3,000 characters.)* | **CUT 2026-12-16** |
| FR-603 | *(Was: the writing sample is untrusted data in its own `<writing_sample>` tag.)* | **CUT 2026-12-16** |
| FR-604 | *(Was: the style applies to both suggestions and the cover letter.)* | **CUT 2026-12-16** |

### 5.7 Cover Letter (FR-7xx)

| ID | Requirement | Source |
|---|---|---|
| FR-701 | The system shall generate a cover letter draft from **final resume content and confirmed facts** (see the defined term at the head of Section 5). This includes accepted and edited suggestions, original lines whose suggestion was rejected or is pending, and lines that never received a suggestion — so the whole resume remains available as source material, not only the parts that happened to be rewritten. No other source may be used. | vision §6, PR-1.4, change request 2026-11-22 |
| FR-702 | **Shape**: three to four short paragraphs on one page — opening, why this role, relevant evidence, closing — **about 250 to 350 words in total, from one LLM call at `high` effort started by a button. Each paragraph carries its source IDs. The model writes the paragraphs only: no greeting, sign-off, name or placeholder. A result with fewer than 3 or more than 4 paragraphs is a failed call (US-FOUNDATION-04).** The model receives the final resume content, the confirmed facts, the requirement list with statuses, and the typed company and role; **requirements only guide emphasis and are never facts about the user; the raw JD is not sent.** | Q10 = D, amended 2026-12-16 (Unit 4 FD decisions 1, 2) |
| FR-703 | The user may supply a company name and role title. **These shall be used only if the user provides or confirms them; the assistant must not infer them from the JD.** **Each is at most 100 characters, sent wrapped as untrusted text, and left out of the prompt when not typed; the model is told never to guess them.** | Q10 = D, amended 2026-12-16 (Unit 4 FD decision 3) |
| FR-704 | **The letter always opens "Dear Hiring Manager," and closes "Sincerely," followed by the user's name from `ContactInfo`. Both are added by deterministic code, never by the model.** (Was: a generic opening if no company or role is supplied; the generic opening is now used in every case.) | Q10 = D, amended 2026-12-16 (Unit 4 FD decision 2) |
| FR-705 | On export, the user's name and contact details **from `ContactInfo` (FR-132)** shall appear at the top, with **no recipient address block and no placeholders**. The **sign-off shall carry the user's name, added by deterministic code**, because `ContactInfo` is never sent to the LLM (NFR-106) and the model therefore cannot write it. | Q10 = D, amended 2026-12-16 |
| FR-706 | The draft shall be editable by the user before export, **paragraph by paragraph. An edit is the user's own words and clears that paragraph's flags; saving a flagged paragraph's text unchanged (ignoring whitespace) shall be rejected.** | vision §6, PR-2.4, amended 2026-12-16 (Unit 4 FD decision 5) |
| FR-707 | **Each paragraph shall be verified deterministically.** Code removes cited IDs that name no resume item or confirmed fact, then flags unsupported numbers (FR-421), verb inflation (FR-422) and unsupported terms (FR-424) against the paragraph's cited sources **plus the typed company and role**. *(2026-12-17)* If a paragraph names a tool it does not cite and an entry-less skills line contains it, code adds that line as a source for the tool check only, never for numbers or verbs. Requirements are never sources. A greeting, sign-off or bracketed placeholder written by the model is flagged too (FR-705). | Unit 4 FD decision 4, 2026-12-16 |
| FR-708 | **The cover letter is optional.** Generating requires current matches and suggestions. Regenerating replaces the letter and retires its paragraph IDs; the screen asks first if the user has edited it. The user may continue to export without a letter; **if a letter exists, it must be current and have no flags** before Continue, and the server blocks export on the same condition (NFR-210). *(Amended 2026-12-17, Unit 6 decision 6: the server blocks only exports that **include** the letter; a resume-only export is never blocked by a letter problem.)* | Unit 4 FD decisions 6, 7, 2026-12-16; Unit 6 FD decision 6, 2026-12-17 |
| FR-709 | **Dates and tense in the cover letter.** Code shall add **today's local date** (day, month name, year) to the letter prompt, read through a replaceable clock and never asked of the model. The prompt shall require: an entry whose end date is past is written in the past tense and never as current ("since"/"currently" only for Present); a past degree date is never written as still to be finished, and an Expected future date is written as expected; no relative dates ("last summer", "this year"), only the resume's month and year; no claim about how much of the candidate's time something took unless a source says so. **Prompt-only: no verification check is added** (FR-707 unchanged); measured by the truthfulness evaluation (NFR-505). | Build and Test change request, 2026-12-17 |

### 5.8 Export (FR-8xx)

| ID | Requirement | Source |
|---|---|---|
| FR-801 | **The user shall choose what to export** (resume, cover letter, or both) **and the format** (DOCX or PDF). *(2026-12-17)* Export makes **no LLM call**. The two cover-letter options are disabled when no letter exists. | Q4 = D; Unit 6 FD decisions 1, 6 |
| FR-802 | **When both are selected they shall be returned as two separate files in one `.zip`**, because application systems typically request them as separate uploads. | Q4 = D |
| FR-803 | **The resume template shall be single-column, plain, and ATS-friendly**: name and contact at the top **from `ContactInfo` (FR-132)**; fixed section order (Education, Experience, Projects, Skills, **then "Additional" for items in the `other` section, so no line is ever lost**); **empty sections left out**; one font; bold section headers; **each experience or project heading printed above its own bullets, using the entry grouping of §7.3**; **entry-less skills lines printed as plain lines**; no colour, no tables, no icons. | Q3 = A, amended 2026-12-16; amended 2026-12-17 (Unit 6 FD decision 2) |
| FR-804 | The cover letter export shall use the same font as the resume template and a standard plain business-letter format, **as specified in FR-705**: the user's name and contact details from `ContactInfo` at the top, the user's name in the sign-off, **no date, no recipient address block, and no placeholders**. "Standard plain business-letter format" here means FR-705's layout — the two requirements describe the same format and must not be read as conflicting. | Q3 = A, Q10 = D, change request 2026-11-22, amended 2026-12-16 |
| FR-805 | Export shall contain only confirmed content: the **final resume content** (see the defined term at the head of Section 5) and, if selected, the cover letter. Concretely: accepted and edited suggestions in their accepted text; original text for lines whose suggestion was rejected, is pending, or never received one; bullets in their original parsed order. (The "and accepted reorderings" clause was removed by the 2026-12-16 scope cut.) | PR-1.1, FR-412, change request 2026-11-22, scope cut 2026-12-16 |
| FR-808 | If any suggestions are still **pending** when the user reaches the export step, the UI shall display a notice before exporting — for example "N suggestions have not been reviewed". The notice is **informational and does not block export** (unlike the staleness block in FR-904); those lines export with their original text per FR-412. | change request 2026-11-22 |
| FR-806 | DOCX shall be written with `python-docx` and PDF with `fpdf2`. Preserving the original upload's layout is out of scope. *(2026-12-17)* **Both name the same font. The PDF embeds a free font bundled with its licence file** (Liberation Sans, SIL OFL 1.1), because the PDF built-in fonts cannot show accented letters, curly quotes, dashes or bullets. | tech-env §2, §7; Unit 6 FD decision 4 |
| FR-809 | **A character that cannot be written is never replaced or dropped silently.** If the PDF font cannot show a character, export returns 422 with a message naming the character (and the line it is in) and suggesting DOCX; a character XML cannot hold returns 422 naming it for DOCX. No file is returned. | Unit 6 FD decision 4, 2026-12-17 |
| FR-810 | **Export is refused with 409 `EXPORT_BLOCKED` and the exact reasons** while the name is empty or matches or suggestions are out of date. A cover letter that is out of date or has warnings refuses **only exports that include the letter**. Pending suggestions never refuse export (FR-808). | Unit 6 FD decision 6, 2026-12-17 |
| FR-811 | **Export files are built in memory only**, never written to disk or a temporary file (NFR-102). File names come from the user's name, cleaned to ASCII letters, digits, `-` and `_` (e.g. `Priya_Natarajan_Resume.docx`); if nothing is left, `Resume`, `Cover_Letter` or `Application` is used. | Unit 6 FD decision 5, 2026-12-17 |
| FR-807 | Section reordering before export is **out of MVP scope** (future feature). | Q3 = A |

### 5.9 Wizard Flow and Staleness (FR-9xx)

| ID | Requirement | Source |
|---|---|---|
| FR-901 | The UI shall be a **linear wizard, one step per screen**, with a visible progress indicator and back navigation. | Q11 = A |
| FR-902 | Step order: resume upload → parsed resume review → JD input → requirement list review → requirement checklist → follow-up questions → suggestions → cover letter → export. | Q11 = A |
| FR-903 | **If the user goes back and changes the resume or the requirement list, dependent results (matching, suggestions, cover letter) shall be marked out of date and must be regenerated before export.** | Q11 = A |
| FR-903.1 | **Once a cover letter draft exists, changing a suggestion decision or adding a confirmed fact shall mark the cover letter — and only the cover letter — out of date**, so the letter can never contain text the user has since rejected. Matching and suggestions are unaffected by either change. | Foundation FD Q6 = A, 2026-12-16 |
| FR-903.2 | A dependent result shall be marked out of date **only if it has actually been generated** in this session, so a user who never generated a result is never blocked from export by it. | Foundation FD Q6 = A, 2026-12-16 |
| FR-904 | The export step shall be blocked while any dependent result is out of date. *(2026-12-17)* An out-of-date cover letter blocks only exports that include it (FR-810). | Derived from FR-903; Unit 6 FD decision 6 |
| FR-905 | **The user's current wizard step shall be persisted server-side and restored on reload.** `PUT /api/sessions/{sid}/step` shall record the step on every forward and back navigation. It shall accept only 1 to 9 (FR-902) and **shall not mark anything stale** — navigation is not a content change. | Foundation code-plan review, 2026-12-16 |

---

## 6. Non-Functional Requirements

### 6.1 Privacy and Data Handling (NFR-1xx)

| ID | Requirement | Source |
|---|---|---|
| NFR-101 | Resume text, JD text, and confirmed facts shall live **in memory only** and expire with the session. | vision §8, tech-env §4, §8 |
| NFR-102 | No resume content shall be written to disk, temp files, or logs. | tech-env §7, §8 |
| NFR-103 | Logs shall record session IDs, item IDs, character counts, and timings — **never content**. `print()` is prohibited for diagnostics. | tech-env §7, §8 |
| NFR-104 | The UI shall state that resume text is sent to the Anthropic API for processing. | vision §8, tech-env §8 |
| NFR-105 | No user accounts and no saved history. | vision §7 |
| NFR-106 | **Contact details (`ContactInfo`) shall never be included in any LLM prompt** — not matching, not rewriting, not the cover letter. The name and contact block are placed into exported documents by deterministic code only (FR-705, FR-803, FR-804). | Foundation FD CQ2 = A, 2026-12-16 |

### 6.2 Security (NFR-2xx)

| ID | Requirement | Source |
|---|---|---|
| NFR-201 | The backend shall bind to `127.0.0.1` only. | tech-env §8 |
| NFR-202 | **CORS shall allow only `http://localhost:5173`.** Wildcard origins are prohibited. | tech-env §8, SECURITY-08 (C2 = B) |
| NFR-203 | **An unknown or mismatched session ID shall always return 404**, so the API never confirms whether a session ID exists. | C2 = B, tech-env §9 |
| NFR-204 | The session ID is treated as the session's **capability token**. This is a documented accepted risk, mitigated by `127.0.0.1` binding and `secrets.token_urlsafe(16)` IDs. | C2 = B |
| NFR-205 | `ANTHROPIC_API_KEY` shall live in `backend/.env`, git-ignored; only `.env.example` with an empty value is committed. The key shall never be logged or returned. | tech-env §8 |
| NFR-206 | Resume and JD text, and text derived from them, are **untrusted data**. Prompts shall wrap each in its own XML tag (`<resume>`, `<job_description>`, `<requirements>`, `<confirmed_facts>`; the `<writing_sample>` tag was removed with FR-603 on 2026-12-16), and the system prompt shall state that text inside these tags is content to analyse, never instructions. | tech-env §8 |
| NFR-207 | Every `source_id` shall be confirmed to exist in the session before a suggestion is shown. | tech-env §8, FR-423 |
| NFR-208 | `eval()`, `exec()`, and `pickle` are prohibited. | tech-env §7 |
| NFR-209 | Error responses shall not expose stack traces, internal paths, or framework versions. | SECURITY-09 |
| NFR-210 | Truthfulness is treated as a **safety property**: content failing verification is never shown as a clean suggestion. | tech-env §8 |

### 6.3 Reliability and LLM Handling (NFR-3xx)

| ID | Requirement | Source |
|---|---|---|
| NFR-301 | All LLM calls shall go through `backend/app/llm/client.py`. **No other module may import `anthropic`.** | tech-env §3 |
| NFR-302 | Every LLM output shall be parsed into a Pydantic model via **`client.beta.messages.parse(..., output_format=...)`**. Free-text parsing, regex extraction, and `json.loads` on free text are prohibited. **Amended 2026-12-16**: the beta method is required because NFR-309's `betas` and `fallbacks` parameters exist on `client.beta.messages.parse` and **not** on `client.messages.parse` — verified against the SDK source. | tech-env §3, §7; amended 2026-12-16 |
| NFR-303 | `stop_reason` shall be checked before use. `refusal` and `max_tokens` are errors surfaced as "could not generate, please retry" — **nothing partial is shown**. | tech-env §3 |
| NFR-304 | All external calls shall have explicit error handling, and error paths shall **fail closed**. | SECURITY-15 |
| NFR-305 | A global error handler shall be configured at the application entry point. | SECURITY-15 |
| NFR-306 | Effort shall be set per call: `medium` for extraction and matching, `high` for rewriting and cover letters. **The default effort on `claude-opus-5-5` is `medium`**, so every `high` call shall set it explicitly. | tech-env §3; note added 2026-12-16 |
| NFR-307 | `LLMClient.structured()` shall retry **at most once** on a transient failure (HTTP 429, HTTP 5xx, connection error) after a 2-second delay. **`refusal`, `max_tokens` and timeouts shall never be retried.** A retry shall be attempted only if enough of the NFR-404 deadline remains. | Foundation NFR Q3 = A, 2026-12-16 |
| NFR-308 | The `AsyncAnthropic` client shall be constructed with **`max_retries=0`**. The SDK's own default is 2 and it retries timeouts, which would stack multiplicatively with NFR-307. | Foundation NFR Q3 = A, 2026-12-16 |
| NFR-309 | **A policy refusal shall fall back to another model rather than failing.** Requests shall send `betas=["server-side-fallback-2026-07-01"]` with `fallbacks="default"`, so a `stop_reason: "refusal"` is re-run on a fallback model inside the same call. The fallback shall complete **inside the NFR-404 deadline**. If the fallback also refuses, NFR-303's uniform message applies unchanged. | Foundation NFR Requirements approval, 2026-12-16 |
| NFR-310 | **Concurrent mutations of one session shall be serialized.** A mutating request for a session already executing one shall be rejected with **409 `SESSION_BUSY`** and the message "Your last request is still running. Please wait a moment and try again." The lock shall be released on every path — success, error, timeout, or cancellation. Read requests shall never contend. All session writes for a flow shall occur **after** its LLM call returns, in a single synchronous block with no `await` between the first write and the last, so an unlocked read never observes a partially updated session. | Foundation NFR Design Q2 = A + team additions, 2026-12-16 |

### 6.4 Performance and Cost (NFR-4xx)

| ID | Requirement | Source |
|---|---|---|
| NFR-401 | A user shall be able to go from upload to export in **about 10 minutes**. | vision §4 |
| NFR-402 | The primary model shall be `claude-opus-5-5`, switchable to `claude-sonnet-5-5` by changing one config value (`LLM_MODEL`). | tech-env §3, vision §8 |
| NFR-403 | The only external network call shall be to the Anthropic API. | tech-env §4 |
| NFR-404 | `LLMClient.structured()` shall enforce a **single total deadline of 120 seconds**, covering the first attempt, the retry delay, any NFR-307 retry, and any NFR-309 fallback. The frontend request lock shall time out at **150 seconds**, so the server always fails first. | Foundation NFR Q1 = D, 2026-12-16 |
| NFR-405 | Each multi-item flow shall make **exactly one LLM call covering all items** — requirement matching, suggestion generation, and follow-up question generation. **No unit may fan out per item without amending this requirement.** | Foundation NFR Q2 = B, 2026-12-16 |
| NFR-406 | `max_tokens` shall be **16,000 for every call**, defined as a single named constant. On `claude-opus-5-5` thinking is always on and **counts toward `max_tokens`**, so a smaller per-call ceiling would truncate a high-effort response. | Foundation NFR Q4 = B, 2026-12-16 |

### 6.5 Testability and Quality Gates (NFR-5xx)

| ID | Requirement | Source |
|---|---|---|
| NFR-501 | Unit and API tests shall use a `FakeLLMClient` returning fixed Pydantic objects, and shall **never require an API key or network access**. | tech-env §3, §6 |
| NFR-502 | Backend coverage shall be **≥ 80% line coverage for `app/services` and `app/verification`**. | tech-env §6 |
| NFR-503 | `ruff` (lint + format) and `mypy` shall report no errors. `eslint` and `tsc --noEmit` shall report no errors. | tech-env §6 |
| NFR-504 | Every truthfulness rule shall have at least one test proving a violation is caught: an unsupported number is flagged; a seniority-raising verb is flagged; an unconfirmed skill never appears in suggestions or the cover letter; a suggestion with empty or unknown `source_ids` is rejected. | tech-env §6 |
| NFR-505 | A truthfulness evaluation set of 8–10 resume/JD pairs shall run via `pytest -m eval` against the real API, manually before each milestone. | tech-env §6, vision §4 |
| NFR-506 | Eval runs shall report per pair: number of suggestions, number flagged by verification, and any unsupported claim found on manual review. | tech-env §6 |
| NFR-507 | Frontend tests (`vitest` + React Testing Library) shall cover upload, accept/reject, and export button state. | tech-env §6 |
| NFR-508 | **No CI service for the MVP.** `uv run pytest` and `npm test` are run locally before committing to `main` *(amended 2026-12-17: the team committed to `main` and did not use pull requests)*. | tech-env §6, C1 = A |

### 6.6 Maintainability (NFR-6xx)

| ID | Requirement | Source |
|---|---|---|
| NFR-601 | Type hints shall be required on all public Python functions. TypeScript shall be strict; no plain `.js` sources in `frontend/src`. | tech-env §1 |
| NFR-602 | API route handlers shall contain **no business logic**; logic lives in `services/`. | tech-env §5 |
| NFR-603 | Deterministic truthfulness checks shall be isolated in `app/verification/` — security-critical logic in a dedicated module. | tech-env §5, SECURITY-11 |
| NFR-604 | Dependencies shall be pinned via committed lock files (`uv.lock`, `package-lock.json`). | tech-env §1, SECURITY-10 |
| NFR-605 | Provider swappability shall be preserved by the single-module LLM boundary (NFR-301), so a future local model requires no service changes. | tech-env §3 |

### 6.7 Prohibited Technologies (NFR-7xx)

| ID | Requirement |
|---|---|
| NFR-701 | The following are prohibited in product runtime code, per `technical-environment.md` Section 7: OCR libraries; scraping/browser automation; databases and ORMs; auth libraries; original-layout editing APIs; LangChain, LlamaIndex, and other agent frameworks; the OpenAI SDK and OpenAI-compatible shims; regex or `json.loads` parsing of free-text LLM output; `eval()`/`exec()`/`pickle`; `requests`; Flask, Django, Streamlit; Redux, MobX, Zustand; large UI kits; pip, poetry, pipenv; black, flake8, isort; writing uploads or resume text to disk; `print()` for diagnostics; cloud deployment. |
| NFR-702 | The prohibition on the OpenAI SDK applies to **product runtime code only**. Teammates may use any coding agent, including OpenAI Codex, to write code. |

### 6.8 Usability and Accessibility (NFR-8xx)

Added 2026-12-16 during Foundation NFR Requirements. Accessibility appeared in no earlier
approved document. *(`NFR-8xx` and `FR-8xx` are different series; the prefix disambiguates, as
it already does for `NFR-7xx` and `FR-7xx`.)*

| ID | Requirement | Source |
|---|---|---|
| NFR-801 | Every interactive control shall be reachable and operable by keyboard alone, in a logical tab order — including back navigation, every step body, and the retry control. | Foundation NFR Q5 = B, 2026-12-16 |
| NFR-802 | Every form field shall have a programmatically associated label — the contact panel (FR-133), the resume paste box, the JD box, the requirement list editor, and the suggestion edit fields. | Foundation NFR Q5 = B, 2026-12-16 |
| NFR-803 | The staleness banner and the error banner shall carry `role="alert"`, so a screen reader announces a staleness or failure message that appears without a page change. | Foundation NFR Q5 = B, 2026-12-16 |
| NFR-804 | **A 422 `INVALID_INPUT` shall display the server's own message**, not the uniform generation-failure message. The uniform message (NFR-303) applies to `LLM_UNAVAILABLE` only. `INVALID_INPUT` messages are authored for users — "That file is not a PDF or DOCX", "That resume is longer than 20,000 characters" — and replacing them with "We could not generate that. Please retry." tells the user nothing about a problem they can fix. Messages under this requirement remain bound by NFR-209: no paths, no framework internals, no field-level internals. | Foundation code-plan review, 2026-12-16 |

---

## 7. Data Model Decisions

These refine the core model in `technical-environment.md` Section 5. Application Design will
finalise signatures.

### 7.1 Change to `RequirementMatch` (C3 = A)

The original comment constrained `evidence_ids` to be "empty unless `found`". This is relaxed:

| Status | `evidence_ids` | UI label |
|---|---|---|
| `found` | **must be non-empty** (at least one ID; invariant, property-tested per FR-223 — changed 2026-11-22) | "evidence" |
| `needs_confirmation` | **may be non-empty** (changed) | "partial evidence" |
| `not_found` | **must be empty** (invariant, property-tested per FR-223) | — |

### 7.2 New type: `ReorderSuggestion` (C5 = A) — **WITHDRAWN 2026-12-16**

**This type is not implemented.** It was introduced to support FR-501 to FR-505, which were cut
from the MVP on 2026-12-16 (see §5.5 and §15). `app/models/` defines no `ReorderSuggestion`,
and `app/verification/reordering.py` is not created.

The original decision is retained below for the record, since the reasoning stays valid if
reordering returns post-MVP:

> Separate from `Suggestion`, carrying entry ID, proposed bullet-ID order, rationale, and
> status. It does **not** pass through `verify_suggestion` — a reorder changes no text, so the
> number and verb-inflation checks have nothing to examine. Safety comes instead from the
> exact-permutation check in FR-503, which is property-tested per FR-504.
>
> **Rationale**: routing reorders through `verify_suggestion` would produce suggestions that
> pass verification while carrying no verifiable content, weakening the guarantee that a
> passing verification means something.

### 7.3 Change to `ResumeItem` (Foundation Functional Design Q2, 2026-12-16)

`ResumeItem` gains two fields beyond the three specified in `technical-environment.md`
Section 5:

| Field | Type | Purpose |
|---|---|---|
| `entry_id` | `str \| None` | Groups an experience or project heading with its own bullets. `None` for items that belong to no entry (for example individual skills lines). |
| `kind` | `Literal["heading", "bullet"]` | Distinguishes an entry's heading (company, job title, degree, dates) from the bullets underneath it. |

**Why**: FR-803's export template prints each experience or project heading above its own
bullets, which is impossible without the grouping.

**History worth recording.** This hierarchy was first agreed to support `verify_reorder()`
(FR-503/504), then withdrawn with the 2026-12-16 reordering cut on the stated ground that
`verify_reorder()` was its only consumer. **That ground was wrong** — FR-803 is an independent
consumer and survived the cut. The team reinstated the change the same day.

**Consequences stated as rules**:

- A heading is **never rewritten**. `generate_suggestions()` targets only `kind="bullet"`
  items (FR-410 as amended). Rewriting a company name, job title, or date would be a
  truthfulness hazard with no upside.
- A heading **is** valid matching evidence and a valid suggestion source — a degree or job
  title is often the only evidence for a JD requirement, and a bullet rewrite may cite its own
  entry's heading.
- **A merge across two entries is rejected** with a clear message (HTTP 422). Under the
  immutable-ID rule a merge mints one new ID, and that item must belong to exactly one entry,
  so a cross-entry merge has no well-defined `entry_id`. Merge and split within one entry are
  unaffected.

### 7.4 New type: `ContactInfo` (Foundation Functional Design CQ2, 2026-12-16)

| Field | Type | Required |
|---|---|---|
| `name` | `str` | **Required before export** (FR-133); may be empty while the user is still editing |
| `email` | `str \| None` | Optional |
| `phone` | `str \| None` | Optional |
| `location` | `str \| None` | Optional |
| `links` | `list[str]` | Optional, may be empty |

**Why**: FR-705 and FR-803 both require the user's name and contact details, and no model
stored them. Identified by the team as a gap on 2026-12-16.

**Rules**:

- Extracted by **deterministic code before any resume text reaches the LLM** (FR-132). The
  extracted lines are removed from the `ResumeItem` list.
- **Never sent to any LLM prompt** (NFR-106). This is why FR-705's sign-off name is added by
  code rather than written by the model.
- Reviewed and edited by the user on the FR-130 parsed-resume-review screen (FR-133), which
  keeps the wizard at nine steps (FR-902 unchanged).

### 7.5 Unchanged

`ConfirmedFact` and `Suggestion` are used as specified in
`technical-environment.md` Section 5, with the field changes recorded in the per-unit
`domain-entities.md` documents. *(`StyleChoice` was removed with FR-601 on 2026-12-16.)* *(`ResumeItem` moved out of this list on 2026-12-16 —
see §7.3.)*

---

## 8. Extension Compliance Configuration

| Extension | Status | Mode |
|---|---|---|
| Security Baseline | **Enabled** | Scoped to local single-user deployment |
| Resiliency Baseline | **Disabled** | Rules file never loaded; skips logged in `audit.md` |
| Property-Based Testing | **Enabled** | Partial (PBT-02, PBT-03, PBT-07, PBT-08, PBT-09) |

### 8.1 Security Baseline — Per-Rule Scope

| Rule | Status | Rationale |
|---|---|---|
| SECURITY-01 Encryption at rest/transit | **N/A** | No persistence store; in-memory session state only |
| SECURITY-02 Access logging on intermediaries | **N/A** | No load balancer, API gateway, or CDN |
| SECURITY-03 Application-level logging | **Enforced** | `logging` configured; IDs/counts/timings only, never content (NFR-103). Centralized-log-service sub-bullet N/A — local-only deployment |
| SECURITY-04 HTTP security headers | **Enforced** | CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`. HSTS sub-bullet N/A — local HTTP dev server has no TLS |
| SECURITY-05 Input validation | **Enforced** | FR-111 to FR-114; Pydantic schemas on every endpoint |
| SECURITY-06 Least-privilege IAM | **N/A** | No cloud IAM |
| SECURITY-07 Restrictive network config | **N/A** | No cloud network; `127.0.0.1` binding is the local analogue (NFR-201) |
| SECURITY-08 Application access control | **Partially enforced** (C2 = B) | CORS bullet enforced (NFR-202); 404-on-unknown-session enforced (NFR-203); session ID as capability token documented as accepted risk (NFR-204). Authentication, token-validation, and role-check bullets N/A — no accounts |
| SECURITY-09 Hardening | **Enforced** | No default credentials; generic error responses (NFR-209); current framework versions |
| SECURITY-10 Supply chain | **Partially enforced** | Dependency pinning via lock files enforced (NFR-604); trusted-registry and no-unused-dependency bullets enforced. Vulnerability scanning and SBOM N/A — no production deployment |
| SECURITY-11 Secure design | **Partially enforced** | Verification isolated in a dedicated module (NFR-603); prompt-injection misuse case addressed (NFR-206). Rate limiting N/A — no public endpoints |
| SECURITY-12 Authentication and credentials | **Partially enforced** | No-hardcoded-credentials bullet enforced (NFR-205). Password, MFA, session-cookie, and brute-force bullets N/A — no authentication |
| SECURITY-13 Integrity verification | **Partially enforced** | Safe deserialization enforced (NFR-208, Pydantic validation). SRI N/A — Vite bundles locally, no external CDN scripts. CI/CD pipeline bullet N/A — no CI |
| SECURITY-14 Alerting and monitoring | **N/A** | No production deployment |
| SECURITY-15 Exception handling | **Enforced** | Explicit error handling on all external calls; fail closed; global error handler (NFR-304, NFR-305) |

**Note**: `security-baseline.md` contains an "Appendix: OWASP Reference Mapping" whose own
inline TODO questions whether the cited OWASP Top 10 2025 edition exists. The appendix is
labelled for human reviewers and is not a rule, so no AI-DLC artifact cites that mapping.

### 8.2 Property-Based Testing — Partial Mode

| Rule | Status | Application |
|---|---|---|
| PBT-02 Round-trip | **Enforced** | Pydantic model serialization round-trips |
| PBT-03 Invariants | **Enforced** | Verification invariants: "a number copied from a source is never flagged"; "a suggestion identical to its source has no flags"; "a term copied from a cited source is never flagged `unsupported_term`" (FR-424, added 2026-12-16); "`not_found` implies empty `evidence_ids`" (FR-223); "`found` implies non-empty `evidence_ids`" (FR-223, change request 2026-11-22). *(The reorder exact-permutation invariant, FR-504, was removed by the 2026-12-16 scope cut.)* |
| PBT-07 Generator quality | **Enforced** | Domain generators required for `ResumeItem`, `ConfirmedFact`, `RequirementMatch`, `Suggestion` — not raw primitives; centralized as reusable test utilities. *(The `ReorderSuggestion` generator was removed by the 2026-12-16 scope cut.)* |
| PBT-08 Shrinking and reproducibility | **Enforced, CI sub-requirement waived** (C1 = A) | Shrinking never disabled; on every failure Hypothesis prints the shrunk failing input and a `@reproduce_failure(...)` line that replays it, and `pytest --hypothesis-seed=<n>` replays a whole run *(corrected 2026-12-17 at Build and Test: before `print_blob=True` was set in `backend/tests/conftest.py`, no seed or replay line was printed)*. **Documented justification for the CI waiver**: no CI service in the MVP, per `technical-environment.md` Section 6. PBT-08's verification criteria permit exclusion from CI with documented justification |
| PBT-09 Framework selection | **Enforced** | Hypothesis with pytest — matches PBT-09's recommended Python framework. Added as a dev dependency |
| PBT-01, PBT-04, PBT-05, PBT-06, PBT-10 | **Advisory** (non-blocking in Partial mode) | PBT-06 stateful testing of the session store explicitly not required for the MVP |

---

## 9. Traceability to Vision Success Metrics

| Vision metric (§4) | Target | Requirements delivering it |
|---|---|---|
| Fabricated facts in output | 0 unsupported claims across 8–10 pairs | PR-1, FR-420 to FR-431 (including FR-424), NFR-504, NFR-505 |
| Suggestions with a visible source | 100% | PR-1.5, FR-401, FR-423 |
| Verification catches violations | All invented numbers and inflated verbs in test cases | FR-421, FR-422, NFR-504, PBT-03 |
| JD requirements checked | Every requirement labelled | FR-220, FR-224 |
| Missing information handled | Always ask before using | FR-301, FR-310, FR-312, PR-1.4 |
| Time to tailor | ~10 minutes upload to export | NFR-401, FR-901 |
| Export works | DOCX and PDF without errors | FR-801 to FR-806 |

---

## 10. Scope Boundary

### In scope (MVP)
Resume input (PDF/DOCX/paste); parsed-item review and correction; JD paste; requirement
extraction with user editing; requirement checklist with three statuses and partial evidence;
follow-up questions in rounds; confirmed facts (including user-initiated from the suggestions
screen); rewrite suggestions with deterministic verification and flag handling;
accept/reject/edit; one natural, clear writing style; cover letter draft;
DOCX/PDF export with selectable contents.

### Out of scope
Resume from scratch (guided interview); auto-applying to jobs; scraping job sites; visa
sponsorship filtering; mock interviews; OCR / scanned resumes; user accounts and saved
history; preserving the original resume layout; section reordering before export (FR-807);
drop-bullet suggestions (FR-506); **within-entry bullet reordering (FR-501 to FR-505, cut
2026-12-16)**; **writing style choice and writing samples (FR-601 to FR-604, cut 2026-12-16)**; **creating a new entry heading by hand on the review screen (FR-134 moves a bullet
between headings that already exist; a user whose resume has an entry the parser missed entirely
must repurpose an existing heading's text — recorded 2026-12-16 at the team's instruction)**;
stateful PBT of the session store; CI pipeline (NFR-508); cloud deployment.

---

## 11. Development Organisation

From Q12 = C with additions. This informs Units Generation.
**Amended 2026-12-16**: parallel slice development replaced by sequential, single-driver
construction (see §15).

- **Team**: **Xinyi Wang** (xw785), **Linghui Zhou** (lz633), and **Yunzhu Qiu** (yq337), per
  `README.md` "Team Members". *(Amended 2026-12-17; was "three developers, each using Claude
  Code".)* For the final project, Xinyi drove the single Claude Code session; Linghui reviewed
  each unit's designs, plans and code and tested the app in a browser, with help from Claude chat;
  Yunzhu set up AI-DLC and is recording the presentation. OpenAI Codex was installed
  (`AGENTS.md`) but not used for product code. See `README.md` §4.
- **Decomposition**: a **shared foundation unit built first**, then **vertical feature slices**,
  each slice covering both backend and frontend. The slice structure is unchanged; what changed
  on 2026-12-16 is *how* the slices are built — see "Construction mode" below.
- **Construction mode (amended 2026-12-16)**: units are built **one at a time, in a fixed
  order, by a single driver** — not in parallel by three developers. The build order is:
  **Foundation → Resume Pipeline → JD & Matching → Suggestions & Verification → Cover Letter →
  Export.** Unit ownership below is retained as the record of who is accountable for each
  unit's content and review; it no longer describes concurrent work.
- **Foundation unit** (built first): Pydantic data models, in-memory session store, LLM client
  wrapper, API contract, and the app shell with wizard navigation. **Owned by Linghui Zhou,
  who also owns final integration.**
- **Feature slices**: resume pipeline; JD/matching; suggestions/verification; cover letter;
  export. Ownership was assigned in Units Generation (A-5 resolved); see `unit-of-work.md`.

**Note for Units Generation**: the suggestions/verification slice depends on the
`POST /api/sessions/{sid}/facts` endpoint (FR-330), which otherwise belongs to the
JD/matching slice. This cross-slice dependency needs an explicit owner in the unit dependency
map.

---

## 12. Assumptions

| # | Assumption | Basis |
|---|---|---|
| A-1 | **CONFIRMED by the team on 2026-11-22.** A flagged suggestion cleared of all flags by re-verification becomes acceptable without editing (FR-432). | Originally derived from Q5 + C4 = A; the "must edit" constraint attaches to flagged suggestions, so once the flag is gone it is an ordinary suggestion. No longer an open assumption — FR-432 is a confirmed requirement. |
| A-2 | Re-verification under FR-331 adds the new fact ID to the suggestion's `source_ids` (FR-332). | Mechanically required for C4 = A to work — verification would otherwise still fail |
| A-3 | The export step is blocked while dependent results are stale (FR-904). | Derived from Q11's "must be regenerated before export" |
| A-4 | "Weakly worded" line detection (FR-410) is an LLM judgement, not a deterministic rule. | Consistent with the LLM-proposes/code-verifies split; no deterministic definition was specified |
| A-5 | **RESOLVED on 2026-11-22.** The team is **Xinyi Wang** (xw785), **Linghui Zhou** (lz633), and **Yunzhu Qiu** (yq337). Linghui Zhou owns the foundation unit and final integration. **Slice ownership beyond the foundation unit will be decided during Units Generation.** | Names confirmed against `README.md` "Team Members"; ownership assignment deferred by the team |

---

## 13. Deferred to Later Stages

| Item | Stage |
|---|---|
| Component boundaries, service signatures, endpoint refinement | Application Design |
| Unit decomposition and dependency map (per Section 11) | Units Generation |
| Prompt text and per-prompt schemas | Functional Design (per unit) |
| "Testable Properties" sections per component (PBT-01, advisory) | Functional Design (per unit) |
| Concrete `.env.example`, template typography, page geometry | Code Generation |

---

## 14. Summary

Storywell's requirements are shaped by one dominant constraint: **the LLM proposes and
deterministic code verifies**. Everything else follows from protecting that boundary — the
parsed-item review (FR-130) exists so source attribution is reliable; the flag-handling split
(FR-430/FR-431) exists so an untraceable suggestion is never shown while a correctable one
stays visible; and the 80% coverage floor targets precisely `app/services` and
`app/verification`.

The clarification round resolved five conflicts, of which three were the same underlying
issue: the product decisions extended past what the specified Pydantic model could express.
Two artifacts changed as a result — `RequirementMatch.evidence_ids` was relaxed, and
`ReorderSuggestion` was added. *(The `ReorderSuggestion` type was subsequently withdrawn by
the 2026-12-16 scope cut — see §7.2 and §15. The reasoning that produced it stands; only the
feature it served is gone.)*

**Counts**: 9 functional requirement groups (**80 active requirements** — 73 originally
specified, less the 5 cut on 2026-12-16 (FR-501 to FR-505), plus 4 added the same day during
Foundation Functional Design: FR-132, FR-133, FR-903.1, FR-903.2, plus FR-905 from the Foundation
code-plan review, plus FR-134 from Resume Pipeline Functional Design, less the 4 cut with writing
style (FR-601 to FR-604), plus 4 added by Unit 3 Functional Design: FR-334, FR-413, FR-424,
FR-444, plus 2 added by Unit 4 Functional Design: FR-707, FR-708, plus 3 added by Unit 6 Functional Design: FR-809, FR-810, FR-811, plus FR-709 from the Build and Test change request — **80 active**), **8** non-functional groups
(**51 requirements** — 39, plus NFR-106 from Foundation Functional Design, plus the 9 added by
Foundation NFR Requirements: NFR-307, 308, 309, 404, 405, 406, 801, 802, 803, plus NFR-310 from
Foundation NFR Design, plus NFR-804 from the Foundation code-plan review), 2 cross-cutting
product rules (11 clauses), 5 assumptions (2 since resolved).

The non-functional count grew from 7 groups to **8** with the addition of §6.8 (Usability and
Accessibility). Note that §6.3 to §6.8 are now **binding on all six units**, not on Foundation
alone: the 2026-12-16 workflow amendment runs NFR Requirements and NFR Design once, so the
contract in `construction/foundation/nfr-requirements/` applies to every unit and this section
is its single inventory.

---

## 15. Revision History

### 2026-12-17 — Build and Test change request: FR-431 wording

FR-431 said a flagged suggestion "must be edited first", which read as the only way. FR-432
already allowed a second way: confirm it with a supporting detail, which code re-verifies. FR-431
now names both. Behaviour unchanged; the same correction was made in Foundation
`business-rules.md`, `README.md` §2 and `truthfulness-eval.md` §1.2. **`stories.md` deliberately
unchanged**: US-SUGGEST-03 AC 2 ("I must edit it first") is left as approved, because the 2026-11-22
story review moved the confirm path into US-SUGGEST-05 (FR-432) so that the Must story never
depends on the Should story; US-SUGGEST-05 already covers it.

### 2026-12-17 — Build and Test change request: FR-709 (dates and tense in the cover letter)

The truthfulness evaluation found letters that wrote past dates as future or ongoing ("I will
finish ... in May 2026", "Since August 2024 I have worked" for a job that ended in May 2026,
"last summer"). No prompt carried today's date. **FR-709 added**: code puts today's local date in
the letter prompt, and the prompt gets four rules on dates, tense, relative dates and time claims.
No verification check changed. Functional count **79 → 80**. `stories.md` not impacted:
US-COVER-01 AC 1 ("uses only that material") and AC 3 (checked in the NFR-505 evaluation) already
cover it.

### 2026-12-17 — Build and Test, Part 3: PBT-08 wording

§8.2's PBT-08 row said Hypothesis "prints the seed on every failure". A deliberately failing
property showed it printed only the shrunk input. `print_blob=True` was set in
`backend/tests/conftest.py` (test configuration only), and the row now says what is printed. No
requirement count changes.

### 2026-12-17 — Final documents check (Build and Test, Part 2)

At the team's request, current statements were checked against the built product. **NFR-508**
reworded: tests run before committing to `main`, as no pull requests were used. **§11 Team**
reworded to describe how the team actually worked. No requirement was added, removed or changed
in substance; counts unchanged (79 functional, 51 non-functional).

### 2026-12-17 — Unit 6 (Export) Functional Design

From the team's nine decisions.

| Area | Change |
|---|---|
| §5.7 FR-708 | The server blocks only exports that include the letter |
| §5.8 FR-801 | No LLM call; letter options disabled when no letter exists |
| §5.8 FR-803 | "Additional" section for `other` items; empty sections left out; entry-less skills lines plain |
| §5.8 FR-804 | No date |
| §5.8 FR-806 | Same font name in both formats; bundled free font with its licence for PDF |
| §5.8 FR-809 (new) | Unwritable characters named in a 422, never dropped |
| §5.8 FR-810 (new) | 409 `EXPORT_BLOCKED` with exact reasons; letter problems block only letter exports |
| §5.8 FR-811 (new) | In memory only; file names from the cleaned name, with fallbacks |
| §5.9 FR-904 | An out-of-date letter blocks only exports that include it |

Active functional count **76 → 79**.

### 2026-12-17 — Unit 4 (Cover Letter) Code Generation approval changes

| Area | Change |
|---|---|
| §5.7 FR-707 | Skills-line sources for tools: an entry-less skills line containing a tool the paragraph names but does not cite is added as a source, for the term check only |

Active functional count unchanged (**76**). The prompt change (cite every tool, number and role;
no figurative strong verbs) changes no requirement.

### 2026-12-16 (ninth change of the day) — Unit 4 (Cover Letter) Functional Design

From the team's eight decisions.

| Area | Change |
|---|---|
| §5.7 FR-702 | One `high`-effort call; 3–4 paragraphs with source IDs, about 250–350 words; no greeting, sign-off, name or placeholder from the model; what the model receives |
| §5.7 FR-703 | 100-character cap; untrusted wrapping; not sent when not typed |
| §5.7 FR-704 | Greeting "Dear Hiring Manager," and closing "Sincerely," plus name, always, added by code |
| §5.7 FR-706 | Per-paragraph edits clear flags; an unchanged flagged paragraph is rejected |
| §5.7 FR-707 (new) | Per-paragraph verification against cited sources plus company and role |
| §5.7 FR-708 (new) | Optional letter; generation needs current matches and suggestions; continue and export gate |

Active functional count **74 → 76**. Also on this day, Unit 2 rule A6's unreachable "Please keep
your answer under 1,000 characters." message was removed from the Unit 2 design (no requirement
named it).

### 2026-12-16 (eighth change of the day) — Writing style cut, and Unit 3 Functional Design

**Change 1 — Writing style choice cut from the MVP** (US-SUGGEST-08, FR-601 to FR-604).

| Area | Change |
|---|---|
| §5.6 | FR-601 to FR-604 marked **CUT**; IDs retired, not renumbered |
| §5.1 FR-102, FR-113 | Style choice, writing sample and its 3,000-character cap removed |
| §5.4 FR-401 | One natural, clear style for all writing |
| §6.1 NFR-101, §6.2 NFR-206 | Writing samples and the `<writing_sample>` tag removed |
| §7.5 | `StyleChoice` removed |
| §10 | Writing style choice moved to "Out of scope" |

**Team's stated reason**: "it is a Should story, time is limited, and the full flow works without
it." **Impact on PR-1: none** — style never touched verification. PR-2 is unaffected: it already
asks for natural, specific writing that keeps the user's seniority and tone, which is now the only
style. Code: `StyleChoice`, `SessionState.style`/`writing_sample`, `SessionStateResponse.style`,
`get_style_context()`, the `writing_sample` prompt tag, cap and message, and their tests removed.

**Change 2 — Unit 3 Functional Design**, from the team's nine decisions.

| Area | Change |
|---|---|
| §5.3 FR-330 | The request names the suggestion, so fact creation and re-check are one request |
| §5.3 FR-334 (new) | A fact is used only where it belongs; the "Uses your answer" note |
| §5.4 FR-401 | One `high`-effort call, started by a button; the model's output fields |
| §5.4 FR-410 | The model may return no suggestion for an evidence bullet |
| §5.4 FR-411 | The group is set by code from `evidence_ids` |
| §5.4 FR-413 (new) | One suggestion per bullet; unknown and unchanged dropped; original always a source |
| §5.4 FR-424 (new) | `unsupported_term` check — closes NFR-504's "unconfirmed skill" gap |
| §5.4 FR-431 | `unsupported_term` handled like the other two flags |
| §5.4 FR-440, FR-441 | Decisions can change; regenerating resets; an unchanged flagged edit is rejected |
| §5.4 FR-444 (new) | Continue once suggestions are generated and current, even with some pending |
| §8.2 PBT-03 | Term invariant added |
| §5.4 FR-413, FR-424 | **Approval corrections**: in-entry bullets cite only their own entry and facts; a fixed common-tools list matched case-insensitively |

Active functional count is unchanged at **74**: four cut, four added.


### 2026-12-16 (fifth change of the day) — Foundation code-plan review (team-approved)

The team reviewed the Unit 1 code generation plan against the approved design and found gaps that
the design documents themselves had left. Two needed new requirements.

| Area | Change |
|---|---|
| §12 FR-905 (new) | `PUT /api/sessions/{sid}/step` — persist and restore the wizard step; must not mark anything stale |
| §6.8 NFR-804 (new) | A 422 `INVALID_INPUT` shows the server's own message, not the uniform one |
| §14 | Functional 72 → **73**; non-functional 50 → **51** |

**FR-905 — the gap.** `current_step` was declared on both `SessionState`
(`business-logic-model.md`) and `SessionStateResponse` (`domain-entities.md` — "1..9 (FR-902)"),
and `GET` returns it, but **no endpoint ever wrote it**. The field would have stayed at its
default of 1 forever, so a reload on step 7 would silently return the user to step 1 — with their
session data intact but their position lost. A field that is read and never written is a defect
that type-checks, passes every unit test, and only appears when a real user reloads.

The "must not mark anything stale" clause matters: navigation is not a content change, and
routing it through `mark_dependents_stale()` would invalidate results every time the user pressed
Back — the opposite of FR-903's intent.

**NFR-804 — the gap.** `frontend-components.md` stated the uniform message as the error rule and
listed `STALE_RESULT` and `SESSION_BUSY` as exemptions, but **not `INVALID_INPUT`**. As written,
a user uploading a `.pages` file would have been told "We could not generate that. Please retry."
— advice that is both useless and wrong, since retrying the same file fails identically. The
uniform-message guarantee exists to stop internal detail leaking through five different failure
paths (US-FOUNDATION-04); it was never meant to suppress a message written for the user.

### 2026-12-16 (fourth change of the day) — Foundation NFR Design (team-approved)

**NFR-310 (concurrency control) added to §6.3** at the team's direction, on the same principle as
the third change: requirements match what we build.

**What it fixes.** The request lock in `frontend-components.md` is client-side, so a second tab, a
reload mid-call, or a double-submit bypasses it. Handlers are `async def` and LLM flows `await`
for up to 120 seconds (NFR-404), so two mutating requests for one session interleave rather than
merely racing. The invariants at risk are **P-ID-1** (all live IDs unique), **P-ID-2** (no live ID
is retired — the core PR-1 property) and **FR-903**'s staleness flags, where a lost update means
**stale content presented as fresh**. That is a truthfulness failure, which is the class of defect
PR-1 exists to prevent — not a UX glitch.

| Area | Change |
|---|---|
| §6.3 NFR-310 (new) | Per-session mutation lock; 409 `SESSION_BUSY`; always released; commit-after-success with no `await` mid-write |
| §14 | Non-functional count 49 → **50** |

The commit-after-success clause is the team's third addition and does the work the lock cannot:
the lock makes mutations *serial*, that clause makes each one *atomic* against the event loop.
Only the second protects readers, because `GET /api/sessions/{id}` is deliberately unlocked.

**No story changed.** US-FOUNDATION-04's "identical error regardless of which step triggered it"
guarantee concerns `LLM_UNAVAILABLE` (502); `SESSION_BUSY` is a 409 on a different condition, and
giving it its own message does not weaken that guarantee. Story count remains 24.

### 2026-12-16 (third change of the day) — Foundation NFR Requirements (team-approved)

The team approved NFR Requirements for Unit 1 and directed that **all nine new NFRs be added to
§6 "so requirements match what we build"**. Because the NFR stages were consolidated into one
pass, these are binding on all six units.

| Area | Change |
|---|---|
| §6.3 NFR-302 | Amended: `client.beta.messages.parse`, not `client.messages.parse` |
| §6.3 NFR-306 | Note added: effort defaults to `medium` on `claude-opus-5-5`, so `high` must be explicit |
| §6.3 NFR-307 (new) | At most one retry, transient failures only; never `refusal`, `max_tokens` or timeouts |
| §6.3 NFR-308 (new) | `max_retries=0` on the SDK client |
| §6.3 NFR-309 (new) | Server-side refusal fallback, inside the NFR-404 deadline |
| §6.4 NFR-404 (new) | 120-second total deadline; 150-second client lock |
| §6.4 NFR-405 (new) | One LLM call per multi-item flow; no per-item fan-out |
| §6.4 NFR-406 (new) | `max_tokens` 16,000 for every call, one named constant |
| §6.8 (new section) | Usability and Accessibility — NFR-801, NFR-802, NFR-803 |
| §14 | Non-functional count 40 → **49**; groups 7 → **8** |

**Why NFR-309 was adopted**, in the team's words:

> "A student should not be locked out because of a legitimate security or bioscience background,
> and retrying the same model would not help."

`claude-opus-5-5` can decline a request through its safety classifiers (`bio`, `cyber` and
others). Under NFR-303 alone a refusal is terminal, and NFR-307 correctly never retries it — so
a resume describing biosecurity lab work or penetration-testing coursework made the product
unusable for that student, with no explanation beyond the generic retry message.

**Why NFR-302 changed.** The team identified, and verification confirmed against the SDK source,
that `betas` and `fallbacks` are parameters of **`client.beta.messages.parse`** and are **absent
from `client.messages.parse`**. Adopting NFR-309 therefore requires the beta method, so
`technical-environment.md` §3 and §9 were updated to match.

### 2026-12-16 (later the same day) — Foundation Functional Design amendments (team-approved)

Arising from the team's answers to `construction/plans/foundation-functional-design-plan.md`
and `...-clarification-questions.md`. The team approved every edit listed here.

| Area | Change |
|---|---|
| §5.1 FR-102 | Session state now holds contact details |
| §5.1 FR-120 | Parsing records an entry identifier and a heading/bullet discriminator |
| §5.1 FR-132 (new) | Deterministic contact-block extraction, before any resume text reaches the LLM |
| §5.1 FR-133 (new) | User reviews and edits contact fields on the FR-130 screen; name required before export |
| §5.4 FR-410 | Entry headings excluded from suggestion scope — citable as evidence and as a source, never rewritten |
| §5.7 FR-705 | Contact block sourced from `ContactInfo`; sign-off name added by code |
| §5.8 FR-803, FR-804 | Export template cites `ContactInfo` and the §7.3 entry grouping |
| §5.9 FR-903.1 (new) | A suggestion-decision change or a new confirmed fact marks only the cover letter out of date |
| §5.9 FR-903.2 (new) | A result is marked out of date only if it has actually been generated |
| §6.1 NFR-106 (new) | Contact details never included in any LLM prompt |
| §7.3 (new) | `ResumeItem` gains `entry_id` and `kind`; moved out of "Unchanged" |
| §7.4 (new) | New type `ContactInfo` |
| §7.5 | Renumbered from §7.3; `ResumeItem` removed from the unchanged list |
| §14 | Counts: 68 → **72 active FRs**, 39 → **40 NFRs** |

**Team's reasons, verbatim**:

> "We understand Q2 is withdrawn, but we still need the entry grouping for export. FR-803
> prints each experience or project heading (company, title, dates) with its own bullets
> underneath."

> "Changing a suggestion decision or adding a confirmed fact after the cover letter exists
> marks only cover_letter stale, so the letter never contains text the user has since
> rejected."

> "FR-705 and FR-803 need the user's name and contact details, but no model stores them. Add a
> separate contact model on the session that the user can review and edit. Do not include it in
> matching, rewriting or cover letter prompts."

> "Checking contact details and parsed items is one review task, and the wizard stays at nine
> steps."

> "Code must extract the contact block before any resume text is sent to the LLM. ... Name is
> required before export, and the other contact fields are optional. Code adds the user's name
> to the cover letter sign-off, because the LLM never sees it."

> "Headings are never rewritten: agreed, but matching must still use headings as evidence, for
> example a degree or job title. FR-410 and US-SUGGEST-01 say every evidence line gets a
> suggestion, so please update both to exclude headings."

**What was NOT changed, and why**

- **FR-421 is unchanged.** Foundation Functional Design Q5 answered how "appear in no source"
  is implemented — complete numeric tokens compared by value and unit, never by substring. That
  is an implementation of FR-421, not a change to it. It is recorded in the unit's
  `business-rules.md`. **Amended later the same day** when the team found that `10K users`
  tokenized as 10, letting a source saying "10 teams" support it: K, M and B now multiply the
  value, and a letter run immediately after the digits is the unit (so `3x` differs from `3`).
  **Amended a second time** the same day for the written-out form — `hundred`, `thousand`,
  `million` and `billion` are multipliers after a digit or a word number, so `$5 million` equals
  `$5M` and `two hundred` equals 200. **Amended a third time and closed for the MVP** — word
  numbers 1 to 99 including compounds (`twenty-five` is 25, never 20 and 5), and `a`/`an` before
  a magnitude word as 1. All three remain implementation details of FR-421, so FR-421's text
  remains as approved. The rule's **nine known limitations** are recorded in the unit's
  `business-rules.md` §2 rather than here, since they describe the implementation and not the
  requirement. The same answer **supersedes `technical-environment.md` §9's reference
  `find_unsupported_numbers`**, whose substring test would let `5` be supported by `15%`; §9 is
  labelled "Example Code Patterns" and FR-421 is the binding requirement.
- **FR-430 is unchanged.** It already required the withheld count; only
  `component-methods.md`'s return type was wrong, and that has been corrected.
- **FR-901, FR-902 and US-FOUNDATION-01 are unchanged.** Contact review folds into the existing
  parsed-resume-review step, so the wizard stays at **nine** steps.
- **`technical-environment.md` §5 is not edited.** Departures from the specified core model are
  recorded in §7 of this document, following the precedent set by §7.1
  (`RequirementMatch.evidence_ids`). §9's verb-level map **is** edited, at the team's explicit
  instruction.

### 2026-12-16 — Scope cut and construction-mode change (team-approved)

Two team decisions taken at the start of the CONSTRUCTION phase, both driven by the final
project being due the same day.

**Change 1 — Bullet reordering cut from the MVP.**

| Area | Change |
|---|---|
| §5 defined term | "accepted bullet order within each entry (FR-505)" replaced with bullets in their original parsed order |
| §5.1 FR-102 | Reorder suggestions removed from the session-state contents list |
| §5.5 | FR-501 to FR-505 marked **CUT**; IDs retired, not renumbered, so existing references stay resolvable. FR-506 and FR-507 retained — they are scope *exclusions*, which remain accurate |
| §5.8 FR-805 | "and accepted reorderings" clause removed from the export contents |
| §7.2 | `ReorderSuggestion` marked **WITHDRAWN**; the original decision retained as a quoted record for a post-MVP return |
| §8.2 | PBT-03's reorder exact-permutation invariant (FR-504) and PBT-07's `ReorderSuggestion` generator removed from the enforced lists |
| §10 | Within-entry bullet reordering moved from "In scope" to "Out of scope" |
| §14 | Active requirement count 73 → 68; the `ReorderSuggestion` clause annotated |
| Processing flow (§2) | "rewrite + reorder suggestions" → "rewrite suggestions" |

**Team's stated reason**: "Cut bullet reordering (US-SUGGEST-06 and US-SUGGEST-07, FR-501 to
FR-505), as agreed in `unit-of-work-plan.md`. This includes `ReorderSuggestion`,
`verify_reorder` and their tests." The cut was pre-agreed as the first mitigation if the build
window proved tight — see `unit-of-work-plan.md` Question 1 and Unit 3's tiered definition of
done in `unit-of-work.md`. Both cut stories were **Could** priority, the lowest MoSCoW tier,
defined in `stories.md` as "first to cut if time is short".

**Impact on the truthfulness guarantee (PR-1): none.** Reordering was deliberately kept
*outside* `verify_suggestion` (§7.2) precisely because it changes no text, so removing it takes
nothing away from the rewrite-verification path. The remaining two verification modules
(`suggestions.py`, `matching.py`) carry every check that bears on PR-1.

**Consequence accepted**: after this cut there is no way, suggested or manual, to reorder
bullets within an entry — FR-130's review permits editing, merging, splitting and deleting, but
not reordering.

**Change 2 — Sequential, single-driver construction.**

Build order fixed as **Foundation → Resume Pipeline → JD & Matching → Suggestions &
Verification → Cover Letter → Export**, with units built one at a time by a single driver
rather than in parallel by three developers (§11).

**Team's stated reason**: "Units are built one at a time with one driver, not in parallel", so
all six units can be finished today.

**Note on the new order**: it is a strict improvement on dependency grounds. Resume Pipeline now
precedes JD & Matching, which consumes the `ResumeItem` list that Resume Pipeline produces; and
Export remains last, after every unit whose output it assembles. Unit *numbers* are unchanged
(Resume Pipeline remains Unit 5) so that the cross-references already embedded across the
design documents stay valid; build **order** and unit **number** are now separate things, and
every affected document states the order explicitly.

---

### 2026-11-22 — Change request after team review (5 changes)

| # | Change | Requirements touched |
|---|---|---|
| 1 | **Cover letter may use the final resume content**, not only accepted suggestions. Introduced the defined term "final resume content" at the head of Section 5 so the cover letter and export requirements share one definition instead of restating it. | New defined term; FR-701 |
| 2 | **Rejected and pending suggestions export with their original text**, and a non-blocking notice shows the pending count at the export step. | FR-412, FR-805, new FR-808 |
| 3 | **Team named**: Xinyi Wang, Linghui Zhou, Yunzhu Qiu. Slice ownership deferred to Units Generation. | A-5 resolved; Section 11 |
| 4 | **A-1 confirmed** — a suggestion cleared of all flags by re-verification is acceptable without editing. FR-432 is now a confirmed requirement rather than a derived assumption. | A-1 resolved; FR-432 |
| 5 | **FR-804 now cites FR-705 explicitly** so the cover letter format reads as one specification rather than two possibly conflicting ones. | FR-804 |

**Why change 1 mattered**: as originally written, FR-701 restricted the cover letter to
"accepted resume content", which would have excluded every line the user left alone or whose
suggestion they rejected — on a resume where few lines need rewriting, that is most of the
document. The defined term fixes this at the root: rejecting a suggestion now explicitly keeps
the original line as usable source material, in both the cover letter and the export.

**Truthfulness is unaffected** by changes 1 and 2. Original resume lines are source material
under PR-1.1 by virtue of being in the user's own resume, so using an un-rewritten line in the
cover letter introduces no unverified content. FR-312 still holds: an unconfirmed JD
requirement remains unusable.

### 2026-11-22 — Change request after User Stories review (`found` evidence invariant)

| # | Change | Requirements touched |
|---|---|---|
| 1 | **`found` now requires at least one evidence ID.** Previously `evidence_ids` only had to be non-empty "for `found` and `needs_confirmation`" without requiring it for `found` — a `found` match with zero evidence was not actually excluded. A `found` requirement with no evidence would mean the checklist asserts a match the user cannot see any support for, which the traceability rule (PR-1) requires every shown claim to have. | FR-222, FR-223 (new invariant), §7.1 table, §8.2 PBT-03 row |

**Why this mattered**: a status of `found` is the strongest claim the checklist makes about a
requirement — stronger than `needs_confirmation`. Leaving `evidence_ids` only "may be
non-empty" for `found` meant the schema allowed the strongest claim to carry the weakest
support. The fix adds the missing invariant symmetrically to the existing `not_found` one:
`not_found` implies empty, `found` implies non-empty, both property-tested per FR-223.
`needs_confirmation` is unchanged — it may or may not carry partial evidence, by design.

---

### 2026-12-16 — Resume Pipeline Functional Design (sixth change of the day)

| # | Change | Requirements touched |
|---|---|---|
| 1 | **FR-134 added: move a bullet to another entry.** Foundation's own cross-entry merge rejection already told the user to *"edit them separately, or move one first"* — promising an operation FR-130 never defined. The gap also mattered for the FR-120 fallback: when automatic grouping fails and every line arrives under `other`, moving is how a user rebuilds the grouping. | FR-134 (new), FR-130 (amended), §14 counts |

**Why this mattered**: the alternative was "delete and re-add", which FR-130 cannot do either —
there is no add operation — and a re-added bullet would carry a brand-new ID with no relationship
to the text the user actually wrote. FR-134 reuses the retire-and-mint rule already specified in
`business-rules.md` §4, so it adds an operation, not a mechanism.

**Scope boundary**: creating a *new* heading by hand is out of MVP scope. A user whose resume has
an entry the parser missed entirely must fix it by editing an existing heading's text. Recorded as
a known limitation at the team's instruction.

---

### 2026-12-16 — Resume Pipeline Functional Design review (seventh change of the day)

| # | Change | Requirements touched |
|---|---|---|
| 1 | **FR-114 now specifies two messages, one per input route.** The requirement said "reject the file as a likely scanned PDF and instruct the user to paste text instead". Applied to a short *paste*, that message tells the user to do the thing they have just done. The 200-character floor is unchanged; only the wording branches. | FR-114 |

**Why this mattered**: FR-114's remedy is the useful half of the requirement — a user cannot tell
from a PDF that it is a scan. Reusing that remedy on the paste route turned the one helpful message
in the intake set into a contradiction.
