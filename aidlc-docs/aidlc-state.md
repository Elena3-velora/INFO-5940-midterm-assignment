# AI-DLC State Tracking

## Project Information
- **Project Name**: Storywell
- **Project Type**: Greenfield
- **Start Date**: 2026-11-22T23:06:02Z
- **Active counts** (2026-12-17): **80 functional requirements** (FR-709 added at the Build and Test change request), **51 non-functional**, **23 stories**
  (22 Must, 1 Should) — US-SUGGEST-06/07 and US-SUGGEST-08 cut
- **Current Stage**: CONSTRUCTION PHASE — resumed 2026-12-16. INCEPTION is complete and
  approved (mid-semester milestone delivered 2026-11-22). The Milestone Boundary has been
  released: the user explicitly started Construction for the final project on 2026-12-16.
  **Current stage** (updated 2026-12-16T23:55:54Z): **Unit 4 (Cover Letter)**, build 5 of 6 — Functional Design
  and Code Generation plan **APPROVED 2026-12-16T23:32:38Z**; **Code Generation APPROVED 2026-12-17T00:09:44Z** with 3 changes
  (prompt rules, L3a skills-line sources for tools, 5 real runs: 5 of 5 letters with no flags). **Unit 4 COMPLETE.**
  Units 1, 5, 2 and 3 are complete and approved.
  **Current stage** (updated 2026-12-17T01:03:48Z): **Unit 6 (Export)**, build 6 of 6 — Code Generation Steps 0–13
  **complete, awaiting team approval**. Build and Test not started.
  **Current stage** (updated 2026-12-17T01:12:58Z): **Unit 6 Code Generation APPROVED with 3 fixes (applied).
  All six units complete.** **Build and Test IN PROGRESS.**
  **Current stage** (updated at Part 4): **Build and Test — all four parts done, AWAITING TEAM APPROVAL.**
  **Current stage** (updated 2026-12-17T03:01:56Z): **Build and Test COMPLETE AND APPROVED. CONSTRUCTION PHASE
  COMPLETE. Operations not started, and not required for this project. Workflow finished.**
- **Workflow amendment 2026-12-16 (a)**: NFR Requirements and NFR Design run **once**, inside
  Unit 1; Units 2 to 6 run only Functional Design and Code Generation. See the CONSTRUCTION
  PHASE checklist below and `execution-plan.md` → "Revision History".
- **Scope amendment 2026-12-16 (b)**: **bullet reordering cut from the MVP** — US-SUGGEST-06,
  US-SUGGEST-07 and FR-501 to FR-505, with `ReorderSuggestion`, `verify_reorder()`,
  `services/reordering.py`, `api/reordering.py`, `ReorderReview` and their tests. Active totals
  are now **68 functional requirements** (from 73) and **24 stories** (from 26; **23** after amendment (d) below); both cut
  stories were Could-priority, so no Must or Should story was affected. `app/verification/`
  ships 2 modules, not 3.
- **Construction-mode amendment 2026-12-16 (c)**: units are built **one at a time by a single
  driver**, in the order **Foundation → Resume Pipeline → JD & Matching → Suggestions &
  Verification → Cover Letter → Export** — not in parallel by three developers. Unit *numbers*
  are unchanged identities; build *order* is separate (Resume Pipeline is Unit 5, built 2nd).
- **Scope amendment 2026-12-16 (d)**: **writing style choice cut from the MVP** — US-SUGGEST-08 and
  FR-601 to FR-604, with `StyleChoice`, `writing_sample`, `get_style_context()` and the
  `writing_sample` prompt tag, removed from code and tests (856 backend tests after the cut).
  All writing uses one natural, clear style. Stories **24 → 23** (22 Must, 1 Should).
  Functional requirements stay at **74**: four cut, four added by Unit 3 (FR-334, FR-413, FR-424,
  FR-444). **Unit 4 FD (2026-12-16) adds FR-707 and FR-708: 76 active.**
- **Rule Details Directory**: `.aidlc-rule-details/`

## Standing Rules (Construction Phase)
Adopted 2026-12-16T16:03:51Z at the user's instruction. These apply to **every stage of
CONSTRUCTION**, in addition to the rules in CLAUDE.md and the stage rule files.

1. **Document-change impact check**: Every time a document is updated, check whether the change
   impacts `aidlc-docs/inception/requirements/requirements.md` and/or
   `aidlc-docs/inception/user-stories/stories.md`. If it does, **prompt the user** before
   proceeding. Record the assessment (impact / no impact, with rationale) in `audit.md`.
2. **Design-decision documentation**: When a design decision is made during Code Generation,
   the documentation must be updated to reflect that decision **before proceeding** with
   further code. No undocumented design decisions may be carried forward.
3. **Audit timestamps are read, never assumed** (adopted 2026-12-16T17:05:39Z after every
   timestamp on that day's first seven entries was found to be fabricated). Run `date -u`
   immediately before writing **each** `audit.md` entry and use that value verbatim. Never
   estimate a timestamp, never advance one to simulate elapsed time, and never carry one over
   from a previous entry. Note that `git log` renders commit times in the repository's local
   timezone (UTC−5) unless `TZ=UTC` is set — compare like with like before concluding a
   timestamp is sound. See `audit.md` → "CORRECTION NOTE — Fabricated Timestamps".
4. **Ask only what the approved documents do not settle** (adopted 2026-12-16T17:07:53Z). Before
   asking anything, check `requirements.md`, `technical-environment.md`, `vision.md`, the
   Application Design artifacts and `execution-plan.md`. If a decision is already made there,
   **record where it is made instead of asking**. Every question that survives that filter must
   carry a **Recommendation**. This narrows *what is asked* — it does **not** reduce the artifact
   set or remove any approval gate defined in the stage rule files.

## Workspace State
- **Existing Code**: No
- **Programming Languages**: None found (Markdown documents only)
- **Build System**: None found
- **Project Structure**: Empty (documentation and AI-DLC rules only)
- **Reverse Engineering Needed**: No
- **Workspace Root**: `/Users/janniejane/Desktop/INFO-5940-midterm-assignment`

## Team
Per `README.md` "Team Members". All three use Claude Code.

| Name | NetID | Role |
|---|---|---|
| Xinyi Wang | xw785 | Project Planning & Requirements |
| Linghui Zhou | lz633 | Application Development — owns the foundation unit and final integration |
| Yunzhu Qiu | yq337 | AI Development Tools, Collaboration Plan & Documentation |

Ownership of the five feature slices is deferred to Units Generation.

## Course Deadlines and Milestone Boundary
- **Mid-semester milestone (Nov 24, 2026)**: INCEPTION phase only, through Units Generation.
- **Final project (Dec 16, 2026)**: CONSTRUCTION phase (per-unit Functional Design → Code
  Generation, then Build and Test).
- **Milestone Boundary — RELEASED 2026-12-16**: The boundary required this workflow to stop
  after Units Generation was approved and not automatically enter CONSTRUCTION. That condition
  has been satisfied: Units Generation was approved 2026-11-22, the session stopped there, and
  the user deliberately started Construction in a new session on 2026-12-16 for the final
  project. See `aidlc-docs/inception/plans/execution-plan.md` "Milestone Boundary" section.
- ~~Units Generation must size the five feature slices so three developers can each build
  their slice in about three weeks.~~ **VOID as of 2026-12-16** — Construction started on the
  deadline date itself, and the team moved to sequential single-driver construction, so the
  three-developer / three-week sizing basis no longer applies.

## Input Documents
- `vision.md` — product vision for Storywell (problem, users, MVP scope in/out, product rules, risks)
- `technical-environment.md` — mandated stack, constraints, prohibited libraries, code patterns

## Code Location Rules
- **Application Code**: Workspace root (NEVER in aidlc-docs/)
- **Documentation**: aidlc-docs/ only
- **Structure patterns**: See code-generation.md Critical Rules
- **Planned layout** (per technical-environment.md Section 5): `backend/app/...`, `backend/tests/...`, `frontend/src/...`

## Extension Configuration

| Extension | Enabled | Mode | Decided At | Rules File Loaded |
|---|---|---|---|---|
| Security Baseline | Yes | Scoped to local single-user deployment | Requirements Analysis | Yes |
| Resiliency Baseline | No | — | Requirements Analysis | No (never loaded — opted out) |
| Property-Based Testing | Yes | Partial | Requirements Analysis | Yes |

**Enforcement after the 2026-12-16 amendment**: both enabled extensions remain **fully
enforced**. Their rules attach to stages that still run per unit (Functional Design, Code
Generation, Build and Test), so Units 2 to 6 keep two enforcement gates each instead of four.
Only PBT-09 (framework selection) attaches to a now-once-only stage, and it is a project-level
decision (Hypothesis with pytest) already fixed in `requirements.md` §8.2. Per-rule mapping:
`execution-plan.md` → "Extension Enforcement Map After the 2026-12-16 Amendment".

### Security Baseline — Rule Scope
User opted in with per-rule scoping for a local-only, single-user app bound to `127.0.0.1`
with no accounts, no database, and no persistent storage.

**Enforced**: SECURITY-03 (structured logging; never log resume/JD content), SECURITY-04,
SECURITY-05, SECURITY-09, SECURITY-10 (dependency pinning via lock files), SECURITY-11
(secure design, excluding rate limiting), SECURITY-12 (no hardcoded credentials), SECURITY-13
(safe deserialization), SECURITY-15.

**N/A**: SECURITY-01 (no data stores), SECURITY-02 and SECURITY-07 (no cloud network),
SECURITY-06 (no IAM), SECURITY-12 password/MFA/login rules (no authentication), SECURITY-11
rate limiting (no public endpoints), SECURITY-10 vulnerability scanning and SBOM,
SECURITY-14 (no production deployment).

**SECURITY-08 — RESOLVED** (Clarification Question 2 = B): Partially applicable. CORS bullet
enforced (`http://localhost:5173` only); unknown/mismatched session ID returns 404; session ID
treated as the session's capability token, documented as an accepted risk given `127.0.0.1`
binding and `secrets.token_urlsafe(16)` IDs. Authentication, token-validation, and role-check
bullets are N/A (no accounts).

### Property-Based Testing — Partial Mode
Per `property-based-testing.md`, Partial mode enforces exactly **PBT-02, PBT-03, PBT-07,
PBT-08, PBT-09**; all other PBT rules are advisory (non-blocking). Framework: Hypothesis with
pytest (matches PBT-09's recommended Python framework).

**PBT-08 — RESOLVED** (Clarification Question 1 = A): Shrinking never disabled; Hypothesis
prints the seed on every failure for replay. The CI sub-requirement is **waived with
documented justification** — no CI service in the MVP, per `technical-environment.md`
Section 6. PBT-08's own verification criteria permit exclusion from CI with documented
justification.

### Resiliency Baseline — Skipped
Opted out. Full rules file never loaded. Resiliency rules are skipped at every subsequent
stage; each skip is logged in `audit.md` per the conditional-enforcement requirement.

## Stage Progress

### INCEPTION PHASE
- [x] Workspace Detection — COMPLETED 2026-11-22T23:06:02Z (Greenfield)
- [ ] Reverse Engineering — SKIPPED (greenfield; no existing codebase)
- [x] Requirements Analysis — COMPLETE, APPROVED 2026-11-22 (change request applied, see requirements.md §15)
  - [x] Intent analysis (clear / new project / system-wide / complex)
  - [x] Depth determination (comprehensive)
  - [x] Completeness analysis across all 6 mandated areas
  - [x] Extension opt-in prompts presented (Step 5.1)
  - [x] `requirement-verification-questions.md` — 15 questions, all answered
  - [x] Contradiction/ambiguity validation — 5 conflicts found
  - [x] `requirements-clarification-questions.md` — 5 questions, all answered
  - [x] Re-validation after clarifications — no new conflicts
  - [x] `requirements.md` — 73 FRs, 39 NFRs, 11 product-rule clauses, 5 assumptions *(68 FRs active after the 2026-12-16 cut of FR-501 to FR-505)*
  - [x] Change request from team review (5 changes) applied 2026-11-22 — see requirements.md §15
- [x] User Stories — COMPLETE, APPROVED 2026-11-22
  - [x] Planning (Part 1): 8 questions answered, 1 clarification resolved, plan approved
  - [x] Generation (Part 2): `personas.md` (3 personas) and `stories.md` (26 stories) created *(24 active after the 2026-12-16 cut of US-SUGGEST-06/07)*
  - [x] Change request (6 items) applied 2026-11-22 — personas broadened with named scenarios;
        US-SUGGEST-03/05 AC moved; FR-222/FR-223 evidence invariant added (requirements.md §15);
        PR-2 criteria added to US-SUGGEST-01/US-COVER-01; US-FOUNDATION-03 and US-MATCH-01
        wording/criteria fixes
- [x] Workflow Planning — COMPLETE, APPROVED 2026-11-22
  - [x] `aidlc-docs/inception/plans/execution-plan.md` created (risk: Medium; Mermaid +
        text-alternative workflow visualization validated per content-validation.md)
  - [x] Change request applied 2026-11-22 — Course Deadlines table (mid-semester milestone
        Nov 24, 2026; final project Dec 16, 2026) and Milestone Boundary section added
- [x] Application Design — COMPLETE, APPROVED 2026-11-22
  - [x] `application-design-plan.md` — 6 questions answered, no ambiguity, no separate plan
        approval gate (per application-design.md's process)
  - [x] `components.md`, `component-methods.md`, `services.md`, `component-dependency.md`,
        `application-design.md` created in `aidlc-docs/inception/application-design/`
  - [x] FR-330 cross-slice dependency resolved: `services/shared.py::create_confirmed_fact()`,
        owned by the Foundation unit
- [x] Units Generation — COMPLETE, APPROVED 2026-11-22
  - [x] Planning (Part 1): 2 questions answered, no blocking ambiguity, plan approved
  - [x] Generation (Part 2): `unit-of-work.md`, `unit-of-work-dependency.md`,
        `unit-of-work-story-map.md` created in `aidlc-docs/inception/application-design/`
  - [x] 6 units defined — Foundation (Linghui Zhou, first), JD & Matching + Suggestions &
        Verification (Xinyi Wang), Cover Letter + Resume Pipeline (Linghui Zhou), Export
        (Yunzhu Qiu); workload asymmetry confirmed intentional/team-agreed
  - [x] All 26 stories assigned, 1 unit each, no duplicates *(re-checked 2026-12-16: 24 active stories, all still assigned to exactly one unit; **23 active** after the US-SUGGEST-08 cut)*
  - [x] Change request (2 corrections) applied 2026-11-22 — Unit 2's facts.py cross-reference
        fixed to Unit 3 (was mislabeled Unit 4); Unit 6's definition of done trimmed to remove
        a clause duplicated in unit-of-work-dependency.md

**INCEPTION PHASE: ALL STAGES COMPLETE.** Mid-semester milestone delivered 2026-11-22.

### CONSTRUCTION PHASE
**COMPLETE — entered 2026-12-16, completed 2026-12-17T03:01:56Z** (final project). Stage structure **amended 2026-12-16**:
NFR Requirements and NFR Design execute **once, inside Unit 1 (Foundation)**; Units 2 to 6 run
only Functional Design and Code Generation, reusing Unit 1's NFR artifacts. See
`execution-plan.md` → "Revision History" → 2026-12-16 for the full impact assessment, the
mandatory "Cross-Unit NFR Constraints", and the "Extension Enforcement Map".

#### Unit 1: Foundation (owner: Linghui Zhou) — build 1 of 6; NFR stages run here, once
- [x] Functional Design — **COMPLETE AND APPROVED 2026-12-16T17:07:53Z** (4 artifacts,
      49 testable properties; 11 design questions + 3 clarifications answered)
- [x] NFR Requirements — **COMPLETE AND APPROVED 2026-12-16T17:39:19Z** (executed once for all six
      units; 9 new NFRs, all three Cross-Unit NFR Constraints stated, 40 inherited NFRs
      re-validated, 6 SDK/model claims verified against primary sources). At the gate the team
      **adopted NFR-309** (server-side refusal fallback) and directed that all nine new NFRs be
      added to `requirements.md` §6.
- [x] NFR Design — **COMPLETE AND APPROVED 2026-12-16T17:56:34Z** (approved with four team
      corrections, all applied; executed once for all six units; 10 patterns, P5 per-session mutation lock and P6 commit-after-success new in this
      stage; 7 logical components, C2 session dependency and C7 `log_event()` new; 7 new
      properties; 9-item inherited-constraints checklist binding Units 2 to 6)
- [ ] Infrastructure Design — **SKIP** (no cloud/infra; local-only per
      technical-environment.md)
- [x] Code Generation — **COMPLETE 2026-12-16T18:32:14Z**. Plan approved with 7 team additions;
      all 13 steps executed; **422 tests pass (370 backend + 52 frontend), 0 failures**; ruff,
      mypy and tsc clean; coverage 98% overall against an 80% floor. All 121 plan checkboxes
      marked.

#### Units 2 to 6 — Functional Design and Code Generation only
*(NFR Requirements and NFR Design: **SKIPPED per the 2026-12-16 amendment** — these units read
`aidlc-docs/construction/foundation/nfr-requirements/` and
`aidlc-docs/construction/foundation/nfr-design/`. Infrastructure Design: SKIP, as above.)*

Listed in the **2026-12-16 build order**. Unit numbers are identities, not positions.

- [x] *(build 2)* **Unit 5 — Resume Pipeline** (Linghui Zhou): Functional Design, Code Generation — **COMPLETE**
  *(Marker corrected 2026-12-17 at the Build and Test final check: it had stayed `[~]` after the
  explicit approval of 2026-12-16T20:30:51Z. The fourth-round heading fix that followed was the
  team's own request; their next message started Unit 2, and no separate approval message was
  given for that fix.)*
  - [x] Functional Design — **APPROVED 2026-12-16T19:06:02Z** with 7 team corrections applied.
        4 documents, deliberately short — Foundation's rules are referenced, not restated.
        **FR-134 added** (move a bullet between existing headings); **FR-114 amended** (a short
        paste gets its own message); US-RESUME-02 AC 9 rewritten. The team caught a repeat of the
        Unit 1 contact-extractor bug class: C4's "≤5 words, no digit" title test would have
        deleted `Python, SQL` and `Analyst Intern, Example Co`. C4 now requires a closed
        vocabulary, and both lines are required tests
  - [x] Code Generation
    - [x] **Part 1 (plan) COMPLETE 2026-12-16T19:27:55Z** — 14 steps, 31 new files, 8 modified,
          ordered by dependency depth so the suite runs from Step 2. Includes the real step 1 and
          step 2 screens (no placeholders), the transferred contact endpoint, and one real API
          call against a made-up resume as Step 14. **APPROVED 2026-12-16T19:30Z with 3 team
          additions**: `SessionStateResponse` gains `entries` and `grouping_failed` and all three
          routes return it; `request()` omits `Content-Type` for a `FormData` body; the Continue
          gate lives in one place
    - [x] **Part 2 (generation) COMPLETE 2026-12-16T20:16:05Z** — all 14 steps executed without
          stopping, committed and pushed after each. **660 backend tests** (+224 since Unit 1),
          **127 frontend tests**; `ruff`, `ruff format`, `mypy app`, `tsc --noEmit` and
          `eslint src` all clean. See
          `construction/resume-pipeline/code/code-summary.md`.

          **Eleven defects found and fixed**, the three most serious being: `EntryRef.id`
          returned the heading item's ID so **every "Move to" would have 422'd** (FR-134 dead on
          arrival, with a Step 0 test that asserted the wrong value and so passed); an
          `AuthenticationError` escaped `structured()` as a bare 500, making the FR-120 fallback
          unreachable for a whole class of failure; and `apply_corrections` was not
          transactional, so a rejected batch left edits applied and IDs consumed.

          **Step 13.5 walkthrough**: steps 1 and 2 walked by hand through the running backend and
          Vite proxy with pasted text, a PDF and a DOCX — all three byte-identical, contact
          extraction exact, C5 confirmed from the outside on every input.

          **Step 14 — the one thing that does not work.** The real API call fails. The key in
          `backend/.env` is rejected by `api.anthropic.com` with `401 Invalid bearer token`. The
          key is well-formed and does reach the client, so it is expired, revoked, or from
          another account. The model's own grouping quality is therefore **unverified**;
          everything around it is verified through real HTTP. `uv run pytest -m eval` fails
          today, deliberately, and will pass once a working key is in place.
  - [x] **APPROVED 2026-12-16T20:30:51Z** with 3 fixes, all applied. The team confirmed the
        duplicate-item merge rule and all four documented deviations.
        **(1)** Splitting a heading broke RI-2 — two headings in one entry. Now 422, and the
        Split button is hidden on headings. The missing **RI-2 property** is the real lesson:
        the suite had properties for RI-1 and RI-4 but not RI-2, and the strategy was already
        generating the offending call.
        **(2)** The step 1 message said "Select Next" while the button says "Continue".
        **(3)** NFR-403 — `load_dotenv` does not override the shell, and the SDK was reading
        `ANTHROPIC_BASE_URL` / `ANTHROPIC_AUTH_TOKEN` from it. Now `override=True`, with
        `api_key` and the official `base_url` passed explicitly.

        **669 backend tests, 131 frontend tests**, all six gates clean.

        **Step 14 now PASSES against the real API** with the team's new workspace key:
        `parse_resume()` in **3.6–4.1 s**, end to end through the Vite proxy in **3.8–4.7 s** —
        about 3 % of the NFR-404 budget. All three team rules held on genuine model output.

        **One quality finding, reported and deliberately not fixed at approval**: across three
        real runs the model produced 7, 4 and 7 entries where a human would say 4, making date
        lines into headings and splitting one job into two entries. Safe (no text altered or
        lost, all checks pass) but the user would have to fix roughly two resumes in three.
  - [x] **HEADING CONTINUATION FIX — 2026-12-16T20:46:22Z**, the team's fourth round, on their
        instruction to fix the quality finding above **but not by turning date lines into
        bullets** (a bullet is rewritable by Unit 3 and prints with a bullet mark, FR-803).
        **Design updated first, as instructed**: `business-logic-model.md` **§2.3**,
        `business-rules.md` **§2a** with three required tests, properties **P-RP-13** and
        **P-RP-14**.
        **(1) Prompt** — `PARSE_SYSTEM` now says one heading may span several lines (company, job
        title, degree, dates, location) with one short worked example.
        **(2) Code** — `_merge_heading_continuations` absorbs a heading carrying *only* a date
        range or *only* a location into the heading directly above it in the same section with
        nothing between. Runs inside `apply_checks`, after C1–C5 and before `build_entries`, so
        no ID is minted and then retired. It only ever reduces the item count, which is why C5
        still holds.
        **(3) The guard matters as much as the fix** — only the *following* heading is tested.
        Two degrees without bullets are two entries; merging them would be worse than the bug.
        **(4) Five real API runs, as asked: 4, 4, 4, 4, 4 entries** (expected 4), against
        **7, 4, 7** before. `parse_resume()` 2.9–3.6 s. `grouping_failed: False` every run.
        `exp1.h` is now the real job title carrying its dates, with all three bullets under it.

        **702 backend tests** (+33), **131 frontend**, all six gates clean. The 33 new tests were
        **mutation-proved in both directions**: merging any two headings fails required test 3 and
        P-RP-14; never merging fails 5 named tests.

        Reused Foundation's closed-set location vocabulary (`US_STATES`, `COUNTRIES`,
        `LOCATION_RE` in `app/services/shared.py`, renamed from private) rather than duplicating
        a 51-entry list — this is what separates "Ithaca, NY" from "Analyst Intern, Example Co",
        which have the same shape.

**Route ownership RESOLVED 2026-12-16T19:22:30Z** (team's decision). Foundation's
`business-logic-model.md` §7 declared two routes that Unit 1 **never implemented and never
recorded as gaps**: `PATCH /api/sessions/{sid}/contact` (FR-133) → **transferred to Unit 5**,
and `POST /api/sessions/{sid}/facts` (FR-330) → **transferred to Unit 2**, whose definition
already listed `app/api/facts.py`. Both use Foundation models and services unchanged. Both are
now listed as known Unit 1 gaps in `foundation/code/code-summary.md`. The same table also
**omitted `PUT /api/sessions/{sid}/step`**, which was built and tested — so it was wrong in both
directions. Foundation ships **three** routes.
- [x] *(build 3)* **Unit 2 — JD & Matching** (Xinyi Wang): Functional Design, Code Generation
  - [x] Functional Design — **COMPLETE AND APPROVED 2026-12-16T21:00:30Z** with F1-F5 accepted
        and 8 corrections applied.
        4 artifacts in `construction/jd-matching/functional-design/` (789 lines), plan at
        `construction/plans/jd-matching-functional-design-plan.md`.
        **No questions raised**: the team's 6 decisions plus the approved documents settled
        every open item (FR-902 gives Unit 2 wizard steps 3-6; `component-methods.md` already
        settles that an FR-211 edit marks matching stale rather than re-running it; Foundation's
        own models make the requirement chain text-keyed).
        **4 findings need the team's approval**, all from reading the built code against the new
        decisions:
        **(F1)** `SessionStateResponse` omits `questions`, which decision 3 requires — and
        `api/types.ts` never declared a `FollowUpQuestion` interface at all, so the field is
        missing at every layer. Same defect class as Unit 5's `entries`.
        **(F2)** `FollowUpQuestion` cannot record "no" or "skipped" (decision 4) — needs `state`
        and `fact_id`, with a validator tying `answered` to `fact_id`.
        **(F3)** `ConfirmedFact` has no requirement link (decision 4) — needs `requirement`,
        optional because FR-330 facts from the suggestions screen have none.
        **(F4)** Foundation's built `drop_unsupported_matches()` maps a match whose evidence all
        fails to resolve to `not_found`, while decision 2 makes it `needs_confirmation`.
        Resolved in favour of decision 2 (read as an ordered pipeline, and the more specific
        instruction); the safety property Foundation's docstring protects is preserved, and the
        user gets a question instead of a silent "not found". The function is left without a
        Unit 2 caller — flagged so Unit 3 decides deliberately whether it still has one.
        Defines checks **M1-M5** and **Q1-Q5** (the PR-1 analogue of Unit 5's C1-C5),
        invariants **MI-1 to MI-12**, and properties **P-JD-1 to P-JD-16**, one per invariant.

        **APPROVED with 8 corrections, all applied 2026-12-16T21:00:30Z.**
        `drop_unsupported_matches()` and its 5 tests **deleted** on the team's instruction (no
        unit needs it); `component-methods.md` updated with a dated note. **696 backend tests**
        pass, ruff and mypy clean.
        **(C1)** "You confirmed" reads `ConfirmedFact.requirement`, not the question, because
        questions are cleared while facts survive. `fact_id` demoted to an audit link.
        **(C2)** New §4.1 — a successful re-run retires and clears questions, keeps facts;
        `already_confirmed()` prevents re-asking. The questions can be cleared *because* the
        facts carry the answers.
        **(C3)** New §2.2 — checks **Q1-Q5**, the code-written default question, and no LLM call
        at all when there are no gaps.
        **(C4)** Rule **R9** — batch indices resolve against the pre-batch list, with the worked
        example and a required test.
        **(C5)** Rule **R8** — duplicates rejected, same comparison as E2.
        **(C6)** Steps 5 and 6 start from a button; StrictMode's double effect would show
        SESSION_BUSY on a working screen.
        **(C7)** Caps R7 (300) and A6 (1,000). Surfaced **F5**: `UntrustedTag` has no value for
        requirements or confirmed facts, so two are added. Still **no tag for contact details**.
        **(C8)** Known limitation recorded: a submitted answer cannot be changed.
  - [x] **UNIT 2 APPROVED 2026-12-16T22:18:34Z with 2 fixes, both applied** (the team found both
        by clicking through the screens in a real browser, the gap code-summary §2 named).
        The session applying them hit its usage limit mid-fix. The resumed session reviewed the
        uncommitted diff, kept all of it, and finished it.
        **(1) Data loss on step 4**: after a successful save the screen kept its pre-save
        drafts and deletions with Save still enabled, so a second click re-sent the old indices
        against the shorter list and deleted requirements the user never chose. Now all three
        buffers reset from the server's list when a new `session.requirements` array arrives
        (only on success), and Save is disabled again. A failed save keeps the edits for Retry.
        3 tests, including one that saves twice. It failed before the fix (`onSave` called 2 times).
        **(2) Step 6 footer** counted "No" as skipped. Now three separate counts, answered · no ·
        skipped. 2 tests, mutation-checked.
        Design updated: `frontend-components.md` Step 4 and Step 6. `code-summary.md` §3.8, §3.9.
        **No impact on requirements.md or stories.md**: both fixes bring the screens into line
        with FR-211, FR-312 and decision 4 as already written.
        **Gates, all six clean**: 870 backend, 183 frontend, ruff, ruff format (83 files), mypy
        (40 files), tsc, eslint, `npm run build`.
  - [x] Code Generation — **PLAN APPROVED, STEPS 0-17 COMPLETE 2026-12-16T21:48:03Z**, then
        unit approval above. One addition approved with the plan: a successful re-run of matching
        marks existing suggestions and the cover letter stale (`ChangeKind` gained `"matches"`;
        only results that exist are marked, per FR-903.2).
        **Gates, all six clean**: 870 backend tests, 178 frontend tests, ruff, ruff format
        (82 files), mypy (40 files), tsc, eslint, and a clean `npm run build`.
        Unit 2 added **160 backend tests** and **47 frontend tests**.
        **Step 17, six real runs** (three before `dropped_evidence` was added to the output,
        three after), **all six agreeing**: 7 requirements, found=3 needs_confirmation=2
        not_found=2, 4 questions, 0 defaulted by Q5, dropped_evidence=0. AWS and Docker
        `not_found` every run. **SQL came back `needs_confirmation` every run**, which was not
        designed in and is the most useful thing the runs showed: the resume says "Wrote a SQL
        dashboard" while the JD asks for tuning queries against a warehouse, so the model read
        the evidence as real but partial — exactly FR-222's distinction.
        The eval's load-bearing line is `assert gaps`, **mutation-checked against the live
        API**: emptying `GAP_STATUSES` fails run 1 with its own message while matching still
        returns found=3 needs_confirmation=2 not_found=2, so the gap assertion is what catches
        it. Closes the trap that let the Unit 5 eval pass on a 401.
        **Step 16 walkthrough: 56 checks, 56 passed** against a live server.
        **Honest limit**: the screens were NOT clicked — no browser driver is installed and
        adding one was out of scope. Covered instead by 35 RTL tests asserting the exact request
        each control sends. Visual rendering in a browser remains unverified → Build and Test.
        **Defect 3.7, the one the walkthrough found, was mine**: my script sent the edit batch
        as `{"edits": [...]}` where the route takes a bare array, FastAPI returned a generic
        422, and my `status == 422` check PASSED — reporting R8 as working without ever
        reaching it. The frontend was checked at once and sends a bare array, so there was no
        integration defect; but neither side's unit tests could have shown that, because each
        asserts its own shape against itself. The script now asserts the message.
        **Four further design differences found by the final comparison and now recorded** in
        `component-methods.md`: `match_requirements()` also returns M3's dropped count;
        `generate_follow_up_questions()` takes the session (decisions 3 and correction 2 both
        require it); `record_answer()` takes a question ID and an `AnswerInput` (three
        outcomes, and MI-9 needs the lookup); the four screens take the whole
        `SessionStateResponse`. No undocumented difference remains.
        Summary: `construction/jd-matching/code/code-summary.md`.
  - [x] *(superseded)* Code Generation plan — written 2026-12-16T21:08:18Z.
        `construction/plans/jd-matching-code-generation-plan.md`, 18 steps (0-17).
        Step 0 carries the 4 approved Foundation changes plus a **contract test** that every
        `SessionState` field a screen reads appears in `SessionStateResponse` — the test that
        would have caught F1 and Unit 5's `entries` bug.
        Steps 10-13 are the **real** screens for wizard steps 3-6; Step 14 wires them in with
        the four `STEP_GATES` rows.
        Step 16 is a manual walkthrough that exercises the corrections, not just the happy path:
        two deletes in one batch, a rejected duplicate, then a re-run of matching to confirm the
        questions clear, the facts survive and the answered requirement is not re-asked.
        Step 17 runs extraction, matching and questions **3 times** on a made-up JD whose gaps
        are chosen against the real resume text — `sample_resume.py` lists exactly Python, SQL,
        R, Tableau, pandas, scikit-learn and Git, so **AWS** and **Docker** are clean gaps.
        Four deviations from the approved design declared up front.
        Six gates clean at plan time: 696 backend, 131 frontend.
- [x] *(build 4)* **Unit 3 — Suggestions & Verification** (Xinyi Wang): Functional Design, Code
      Generation — **5 stories** after the 2026-12-16 cuts of US-SUGGEST-06/07 and US-SUGGEST-08
  - [x] Functional Design — **APPROVED 2026-12-16T22:36:43Z** with F1–F6 and D-1–D-9 accepted and
        3 corrections applied: in-entry source scope (S5b, SI-13), a 79-name `COMMON_TOOLS` list
        matched case-insensitively (SI-14), and the confirm-form hint. Started with the
        writing-style scope cut (amendment (d)). 4 artifacts in
        `construction/suggestions-verification/functional-design/`, plan at
        `construction/plans/suggestions-verification-functional-design-plan.md`. Built from the
        team's 9 decisions; **no questions raised**. **6 findings** from the built code (F1–F6)
        and **9 design choices** (D-1–D-9) reported for approval. Pipeline S1–S7, term check
        T1–T4 (FR-424), invariants SI-1–SI-12 with properties P-SG-1–P-SG-12.
  - [x] Code Generation — **APPROVED 2026-12-16T23:14:44Z** with 5 changes: less cautious prompt,
        "write" at verb level 2, Sources open by default, E3/C2 length messages removed, a second
        weak-bullet resume in the real API check (summary §5). 1,006 backend + 207 frontend tests.
    - [x] **Part 1 (plan) APPROVED 2026-12-16T22:40:50Z** (written 2026-12-16T22:39:13Z) —
          `construction/plans/suggestions-verification-code-generation-plan.md`, 13 steps (0–12):
          the real step 7 screen (Steps 8–9) and a real API check running generation 3 times on
          the sample resume and JD, with every original line next to its rewrite for one run
          (Step 10)
    - [x] **Part 2 Steps 0–12 COMPLETE 2026-12-16T23:08:46Z**, awaiting team approval. Summary at
          `construction/suggestions-verification/code/code-summary.md`. 999 backend + 206
          frontend tests pass; ruff, format, mypy, tsc, eslint and `npm run build` clean. Real
          API: 3 runs, 4.5–6.5 s, 1–2 suggestions each (all `jd`, all using the confirmed fact),
          0 withheld, 0 flags. Live walkthrough through the Vite proxy: every check passed in at
          least one run except the E3/C2 "under 1,000 characters" message, which the design's own
          `max_length=1_000` makes unreachable — **left for the team**. 7 code-vs-design
          differences listed in the summary §4.
- [x] *(build 5)* **Unit 4 — Cover Letter** (Linghui Zhou): Functional Design, Code Generation —
      3 stories (US-COVER-01 to 03)
  - [x] Functional Design — **APPROVED 2026-12-16T23:32:38Z** as written (D-5 "Remove letter" kept); written 2026-12-16T23:29:48Z (submitted with the Code
        Generation plan, at the team's request). Built from the team's 8 decisions; **no questions
        raised**. 4 artifacts in `construction/cover-letter/functional-design/`, plan at
        `construction/plans/cover-letter-functional-design-plan.md`. 8 findings (F1–F8), 12 design
        choices (D-1–D-12; D-5 "Remove letter" flagged as the likeliest to strike), invariants
        CL-1–CL-11. Requirements FR-702/703/704/706 amended, FR-707/708 added (74 → 76).
        Carried over: Unit 2 A6 unreachable message removed; Unit 3's two verb flags accepted.
  - [x] Code Generation — **APPROVED 2026-12-17T00:09:44Z** with 3 changes (code-summary §5)
    - [x] Part 1 (plan) — **APPROVED 2026-12-16T23:32:38Z** (written 2026-12-16T23:29:48Z) —
          `construction/plans/cover-letter-code-generation-plan.md`, 12 steps (0–11): the real
          step 8 screen (Steps 7–8) and a real API check running the letter 3 times on the weak
          sample resume and printing one full letter (Step 9)
    - [x] Part 2 (generation) — **COMPLETE 2026-12-16T23:55:54Z, awaiting approval**. Steps 0–11, each gated,
          committed and pushed (2269be0 … Step 11). 1,120 backend + 227 frontend tests pass; ruff,
          mypy (47 files), tsc, eslint, build clean. Real API: 3 letter runs on the weak resume,
          4 paragraphs each, 11.3–15.7 s, 0 unknown IDs, run 3 guessed no company; every run had
          1–3 flags (figurative verbs; skills in an uncited closing). Walkthrough through the Vite
          proxy: 24 of 24 checks. 9 code-vs-design differences, none behavioural, in
          `construction/cover-letter/code/code-summary.md` §4.
- [x] *(build 6)* **Unit 6 — Export** (Yunzhu Qiu): Functional Design, Code Generation — 4 of the
      23 active stories (US-EXPORT-01 to 04)
  - [x] Functional Design — **APPROVED 2026-12-17T00:27:43Z** as written; written 2026-12-17T00:20:41Z (submitted with the Code
        Generation plan, at the team's request). Built from the team's 9 decisions; **no questions
        raised**. 4 artifacts in `construction/export/functional-design/`, plan at
        `construction/plans/export-functional-design-plan.md`. 10 findings (F1–F10; F2 a letter
        problem blocked resume-only export, F3 fpdf2 silently drops a missing glyph), 11 design
        choices (D-1–D-11; D-1 Liberation Sans the one to check), invariants EX-1–EX-12.
        Requirements FR-708/801/803/804/806/904 amended, FR-809/810/811 added (76 → 79).
  - [x] Code Generation — **APPROVED 2026-12-17T01:12:58Z with 3 fixes, all applied** (the team clicked
        through all nine steps in a browser and downloaded all six export combinations with no
        errors). (1) `unit6.test.ts` read a Node Blob with jsdom's FileReader (failed on Node 20/22);
        (2) `WizardShell.test.tsx` localStorage check failed on Node 26, now a recording Storage with
        three assertions; (3) multi-line headings joined with ` | ` (Unit 5 §2.1/§2.3, P-RP-15,
        design first). 1,296 backend + 256 frontend tests on Node 20, 22, 24 and 26. Known
        limitation: one phrase wrapped across two heading lines prints with a bar inside it.
        `construction/export/code/code-summary.md` §7. **UNIT 6 COMPLETE.**
    - [x] Part 1 (plan) — **APPROVED 2026-12-17T00:27:43Z** (written 2026-12-17T00:20:41Z) —
          `construction/plans/export-code-generation-plan.md`, 14 steps (0–13): bundled font
          (Step 0), read-back tests for DOCX and PDF (Steps 4–5), the real step 9 screen
          (Steps 9–10), a walkthrough (Step 11), and sample DOCX and PDF from the weak resume
          saved to git-ignored `exports/` (Step 13)
    - [x] Part 2 (generation) — **COMPLETE 2026-12-17T01:03:48Z, awaiting approval**. Steps 0–13, each gated,
          committed and pushed. 1,289 backend + 256 frontend tests pass; coverage 100% on the six
          new modules, 99% overall; ruff, format, mypy, tsc, eslint, build clean. Walkthrough through
          the Vite proxy: 22 of 22 checks. Sample files from the weak resume in git-ignored
          `exports/` (DOCX and 1-page PDF, 20 lines each, read back before saving). 9 code-vs-design
          differences, all recorded in the design with dated notes, none changing a user promise:
          `construction/export/code/code-summary.md` §4.

**UNIT 1 (FOUNDATION) IS COMPLETE AND APPROVED 2026-12-16T18:58:12Z**, after a team code review
that found 6 defects, a full comparison against `component-methods.md` that found 3 more, and 4
stale-document differences. All resolved; **485 tests pass (429 backend + 56 frontend), 0
failures**; ruff, mypy, eslint and tsc clean; coverage 98%. ESLint was never installed before the
review, so NFR-503's frontend half had reported nothing for the whole of code generation.

The contracts five other units build against are frozen:
`SessionState`/`SessionStore`, the Pydantic model set, `LLMClient.structured()`/`FakeLLMClient`,
`wrap_untrusted()`, `verification/`, `services/shared.py`, the `StorywellError` hierarchy and the
error envelope, and `log_event()`. The 9-item inherited-constraints checklist in
`nfr-design/logical-components.md` §4 binds every remaining unit.

#### After all six units
- [x] Build and Test — EXECUTE (always, one shared pass) — **COMPLETE AND APPROVED 2026-12-17T03:01:56Z**
      (started 2026-12-17T01:12:58Z)
  - [x] Part 1 — Unit 6 approval fixes (commit 310da02)
  - [x] Part 2 — README sections 1-5 and current-statement fixes (commit 85d293c)
  - [x] Part 3 — run and documented: fresh clone of `85d293c`, all gates exit 0 (1,296 backend,
        256 frontend, 99% coverage); frontend 256/256 on Node 20, 22, 24, 25, 26; walkthroughs
        56/56, 26/26, 20/22 (2 not reached: no flagged paragraph), 22/22; **truthfulness
        evaluation 8 of 8 pairs**: 21 suggestions, 2 flagged, 0 withheld, 32 letter paragraphs,
        2 flagged. **Open problem, reported not fixed**: cover letters state past dates as
        future or ongoing (6 paragraphs, 3 pairs; no prompt carries today's date). PBT-08 gap
        found and fixed (`print_blob=True`). Seven documents in
        `construction/build-and-test/`, plus `truthfulness-eval.md` (team review section empty).
  - [x] Part 4 — final check: state and audit reviewed (one marker corrected, one undated
        Inception audit entry noted); full-history scan of 129 commits found no API key and no
        committed `.env`; working tree clean and equal to `origin/main`
  - [x] **Change request (2026-12-17T01:49Z, 5 items) applied**:
    1. FR-709: today's local date and rules a–d in the letter prompt; no check changed;
       1,309 backend tests.
    2. Evaluation re-run: 8 pairs, then 3 pairs twice more; rule d strengthened once; 4 pairs
       retried. Tense against dates held in 18 of 18 letters; the AI found one date-order error,
       listed in the README (the team later counted 5 unsupported claims in all, below).
    3. Confirm-path wording in README §2, FR-431, Foundation business-rules and
       truthfulness-eval §1.2. stories.md deliberately unchanged (2026-11-22 decision).
    4. README team roles.
    5. Summary updated.
  - [x] **Restyle change request (2026-12-17T02:42Z) applied**: appearance only, following frontend-components §8.
    Code is in one commit (d2efe49). 256 frontend tests pass; lint, typecheck and build pass.
    The team checked it in a browser and approved it at 2026-12-17T02:49Z, with three appearance fixes, now applied.
  - [x] **Team result** (`truthfulness-eval.md` §1.4): Run 2 for nursing, mechanical, backend and
        finance-intl, and Run 5 for the other four pairs. Claude chat listed 7 possible problems,
        and the three team members agreed on each decision. **5 unsupported claims in 4 of 8
        pairs**, none flagged by the automatic checks. **The vision's target of 0 was not met.**
        This is recorded in the README known limitations and the summary.
  - [x] **Browser check of the restyle**: walked through in a browser by Claude chat, with a fake
        model: all nine steps, a Word upload and PDF downloads, with no page errors.
  - [x] **Laptop check**: Linghui Zhou installed from a fresh clone on her own laptop with the
        README commands, with no errors. Linghui and Xinyi Wang each ran all nine steps on their
        own laptops. Yunzhu Qiu then installed with the README commands and ran all nine steps on
        her own laptop (confirmed 2026-12-17T03:20:12Z). **All three team members have run the
        product on their own laptops.**
  - [x] **Team approval of Build and Test** — **APPROVED 2026-12-17T03:01:56Z**, including the
        restyle and its three fixes.

**Current resume point (updated 2026-12-17T03:20:12Z)**: **Workflow finished.** All six units and
Build and Test are complete and approved. All three team members have run the product on their
own laptops. Operations is not started, and not required for this project. **Nothing is open.**

*(Previous resume point, Part 4 final check, 2026-12-17: Build and Test awaiting team approval.)*

*(Previous resume point, 2026-12-17T01:12:58Z: Build and Test started, Parts 1–4 to run.)*

*(Previous resume point, 2026-12-17T01:03:48Z: Unit 6 Code Generation awaiting approval.)*

*(Previous resume point, 2026-12-17T00:20:41Z: Unit 6 FD and Code Generation plan awaiting approval.)*

*(Previous resume point, 2026-12-17T00:09:44Z: Unit 6 not started.)*

*(Previous resume point, 2026-12-16T23:55:54Z: Unit 4 Code Generation awaiting approval.)*

*(Previous resume point, 2026-12-16T23:29:48Z: Unit 4 FD and Code Generation plan awaiting approval.)*

*(Previous resume point, 2026-12-16T23:14:44Z: Unit 4 not started.)*

*(Previous resume point, 2026-12-16T23:08:46Z: Unit 3 Code Generation awaiting approval.)*

*(Previous resume point, 2026-12-16T22:33:41Z: Unit 3 Code Generation plan awaiting approval.)*

*(Previous resume point, 2026-12-16T22:17:43Z: Unit 3 Functional Design not started.)*
The paragraph below is the historical resume point from after Unit 1.

**Earlier resume point**: **Unit 1 (Foundation) is COMPLETE** — Functional Design, NFR
Requirements, NFR Design and Code Generation all approved and done — Unit 1 **approval confirmed
by the team after re-testing, 2026-12-16T19:06:02Z**, with one further bug fixed on their report
(`(607) 555-0199` lost its leading bracket; 7 tests added). Next: **build 2 of 6, Unit 5
(Resume Pipeline, Linghui Zhou)** — Functional Design, then Code Generation. Units 5, 2, 3, 4 and 6
run Functional Design + Code Generation only; they reuse Foundation's NFR documents.

**Two requirements were added at the code-plan review** (team-approved, both from gaps the team
found by reading the plan against the design):
- **FR-905** — `PUT /api/sessions/{sid}/step`. `current_step` was declared on `SessionState` and
  returned by `GET`, but **nothing ever wrote it**, so a reload on step 7 silently returned the user
  to step 1. Marks nothing stale: navigation is not a content change.
- **NFR-804** — a 422 `INVALID_INPUT` shows the server's own message. The uniform message belongs to
  `LLM_UNAVAILABLE` (502); telling a user to "retry" a rejected upload is useless and wrong.

Counts: **73 functional**, **51 non-functional**, 24 stories (unchanged).

**Four defects were found and fixed during generation**, recorded in
`construction/foundation/code/code-summary.md`: the number tokenizer consumed the first digit of
every number (`10K` read as 0 — caught by the team's own 34-row case table); security headers were
missing on the 500 path because Starlette's `ServerErrorMiddleware` sits outside user middleware;
the LLM test stub ignored its own timeout; and `effort` was typed `str` where the SDK declares a
`Literal`.

**NFR-310 — ADDED** at the team's direction (correction 4). `requirements.md` §6.3; count
49 → **50**. Covers serialization, 409 `SESSION_BUSY`, release on every path, reads never
contend, and commit-after-success with no `await` mid-write.

**Four team corrections applied at the NFR Design gate**, none of which conflicted with an
approved document — each restored what one already said:
1. **`app/store.py`**, not `app/sessions/store.py`. A second invented path was found in the same
   sweep: `app/llm/prompts/__init__.py`, not `_wrap.py`.
2. **Extension compliance §9 rebuilt** against the rule files and `requirements.md` §8. Six
   errors, now recorded in a new §9.4. The worst: **SECURITY-04 (HTTP security headers) was
   filed N/A when the project marks it Enforced** — Unit 1 would have shipped without headers.
   Added component **C8 `SecurityHeadersMiddleware`** and code-plan Step 10.
3. **`log_event()`'s `event` is now a closed `LogEvent` enum**; no parameter accepts free text.
4. NFR-310 added, as above.
`stories.md` is **not** impacted; US-FOUNDATION-04's uniform-message guarantee concerns
`LLM_UNAVAILABLE` (502), a different condition. Story count remains 24.

NFR Design artifacts: `construction/foundation/nfr-design/nfr-design-patterns.md` and
`logical-components.md`. Q1 was asked on a **false premise** — session ID generation was already
settled by FR-101, NFR-204, X-5 and tech-env §8; the team caught it and the plan is corrected in
place. Q2 = A with three additions (distinct `SESSION_BUSY` code, lock always released, commit
after success with no `await` mid-write). Also applied: two backend run commands in
`technical-environment.md` §4 (demo omits `--reload`), `README.md` §3.1, `SessionBusyError` in
`business-logic-model.md` §6, and `ErrorBanner` 409 branching in `frontend-components.md`.

*(Superseded resume note)* NFR Design for Unit 1 — executed once, covering all six units.
NFR Requirements was **APPROVED 2026-12-16T17:39:19Z**; Functional Design was **APPROVED
2026-12-16T17:07:53Z**.

- `construction/plans/foundation-nfr-requirements-plan.md` — Steps A to I complete. Six of the
  rule file's eight NFR categories were already settled by approved documents and were recorded
  with their sources rather than asked (Standing Rule 4); five open questions answered.
- `construction/foundation/nfr-requirements/` — `nfr-requirements.md` (9 new NFRs + the three
  Cross-Unit NFR Constraints + re-validation of all 40 inherited NFRs) and
  `tech-stack-decisions.md`.
- `frontend-components.md` updated: client request timeout **90s → 150s** (NFR-404), approved by
  the team in their Q1 answer.

**NFR-309 — ADOPTED at the approval gate**, with the team's reason: "A student should not be
locked out because of a legitimate security or bioscience background, and retrying the same model
would not help." Requests carry `betas=["server-side-fallback-2026-07-01"]` and
`fallbacks="default"`; the fallback runs **inside** the NFR-404 120-second deadline, and a
fallback that also refuses falls through to NFR-303's uniform message.

**Consequence — NFR-302 amended.** `betas` and `fallbacks` exist on
`client.beta.messages.parse` and **not** on `client.messages.parse` (team-identified, verified
against the SDK source), so NFR-302 now mandates the **beta** `parse` method. Updated for this:
`requirements.md` §6.3, `technical-environment.md` §3 and §9, `tech-stack-decisions.md`,
`nfr-requirements.md` §6/§7, and the LLM call-flow sketch in `business-logic-model.md`.

**`requirements.md` §6 now carries all nine new NFRs** per the team's direction that
"requirements match what we build": NFR-307, 308, 309 in §6.3; NFR-404, 405, 406 in §6.4; and a
**new §6.8 (Usability and Accessibility)** for NFR-801, 802, 803. The non-functional count is
**40 → 49**; §14 and §15 updated.

- `construction/plans/foundation-functional-design-plan.md` — Steps A to L complete. All 11 live
  questions answered; Question 2 was **reinstated** by the team after being withdrawn, because
  FR-803's export template needs the entry/bullet hierarchy independently of the cut reordering
  feature.
- `construction/plans/foundation-functional-design-clarification-questions.md` — all 3 answered
  **A**; the team also reviewed the 3 recorded design decisions and corrected FR-410 so headings
  stay citable as matching evidence while never being rewritten.
- `construction/foundation/functional-design/` — four artifacts generated: `domain-entities.md`,
  `business-logic-model.md`, `business-rules.md`, `frontend-components.md`. **49 testable
  properties** named (PBT-01), 7 required example tests. No blocking extension findings.

**Open item — CLOSED 2026-12-16 by the team's decision.** `execution-plan.md` was right:
`parse_resume()` **is** an LLM call, and the `component-methods.md` signature was the stale side.
Now `parse_resume(session, text, *, llm)` with a deterministic `extract_text()` before it, and
three deterministic checks on the model's output. `extract_contact_block()` was always
deterministic and always ran first, so NFR-106 held either way — which is why this was recorded
rather than treated as blocking.

**Confirmed by the team 2026-12-16** (closes the Standing Rule 2 item): the bare surface form
`found` stays excluded from the extended verb map (`founds`/`founding`/`founded` are in),
because `found` is the past tense of *find* far more often than the present of *found*. See
`business-rules.md` §3.

### OPERATIONS PHASE
- [ ] Operations — PLACEHOLDER — **NOT STARTED, and not required for this project** (team decision
      at the Build and Test approval, 2026-12-17T03:01:56Z).

## User Stories Assessment
**Decision**: EXECUTE. Matches five "ALWAYS Execute" high-priority indicators in CLAUDE.md:
new user-facing features; changes affecting user workflows; three distinct user types
(internship-seeking student, new graduate, international student); complex business
requirements needing acceptance criteria (the truthfulness rule); and cross-functional team
collaboration (three developers owning vertical slices per requirements §11).

## Requirements Artifacts
- `aidlc-docs/inception/requirements/requirement-verification-questions.md` (15 Q&A)
- `aidlc-docs/inception/requirements/requirements-clarification-questions.md` (5 Q&A)
- `aidlc-docs/inception/requirements/requirements.md` (the requirements document)

## Data Model Changes Agreed During Requirements Analysis
These depart from `technical-environment.md` Section 5 as specified:
1. `RequirementMatch.evidence_ids` — relaxed from "empty unless `found`" to "may be non-empty
   for `found` and `needs_confirmation`; must be empty only for `not_found`" (C3 = A).
2. ~~New type `ReorderSuggestion` — separate from `Suggestion`, outside `verify_suggestion`,
   guarded by an exact-permutation check (C5 = A).~~ **WITHDRAWN 2026-12-16** — bullet
   reordering cut from the MVP with FR-501 to FR-505; `ReorderSuggestion` is not implemented.
   See `requirements.md` §7.2 and §15.
3. **`ResumeItem` gains `entry_id` and a heading/bullet discriminator** — agreed 2026-12-16 in
   the team's answer to Foundation Functional Design Question 2, which **reinstated** the
   question after it had been withdrawn with the reordering cut. The hierarchy's surviving
   consumer is **FR-803's export template**, which prints each experience or project heading
   with its own bullets underneath, not the cut `verify_reorder()`. `ResumeItem` is therefore
   **no longer** the three-field model of `technical-environment.md` §5. The team approved the
   `requirements.md` §7 and §15 updates; those edits are **pending**, applied with the rest of
   the Functional Design document updates once the clarification questions are answered.
4. **New type `ContactInfo`** — raised by the team 2026-12-16 as a gap: FR-705 and FR-803 need
   the user's name and contact details and no model stores them. **Resolved the same day**:
   `name` (required before export), `email`, `phone`, `location`, `links`; extracted by
   deterministic code **before any resume text reaches the LLM** and **never included in any LLM
   prompt** (NFR-106); reviewed on the existing parsed-resume-review step, so the wizard stays
   at nine steps. See `requirements.md` §7.4 and FR-132/FR-133.

Both changes are now **applied** to `requirements.md` (§7.3, §7.4, §15). Active requirement
counts: **72 functional** (68 + FR-132, FR-133, FR-903.1, FR-903.2) and **49 non-functional**
(39 + NFR-106 + the 9 added by NFR Requirements: NFR-307, 308, 309, 404, 405, 406, 801, 802,
803). Story count unchanged at 24.
