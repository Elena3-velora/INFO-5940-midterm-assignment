# Code Generation Plan — Unit 2: JD & Matching

**Stage**: CONSTRUCTION — Code Generation (Part 1: Planning)
**Unit**: JD & Matching (unit number 2, **build 3 of 6**) · **Owner**: Xinyi Wang
**Created**: 2026-12-16T21:05:02Z
**Functional Design**: approved 2026-12-16T21:00:30Z with F1–F5 and 8 corrections
**Depends on**: Unit 1 Foundation (approved) and Unit 5 Resume Pipeline (approved) —
696 backend tests, 131 frontend tests passing

> **This plan is the single source of truth for Unit 2 Code Generation.** Part 2 executes it
> step by step; no file is created that is not listed here.

---

## 1. Unit context

**Stories**: US-MATCH-01 … US-MATCH-05 (5, all Must).

**Requirements**: FR-113, FR-201, FR-210–212, FR-220–224, FR-301, FR-310–312, FR-320–321,
FR-330, FR-902 (steps 3–6), FR-903 (staleness).

**Depends on, and does not change**: `SessionState`/`SessionStore`, `ResumeItem`,
`LLMClient.structured()`/`FakeLLMClient`, `extract_contact_block()`, `create_confirmed_fact()`
(gains one keyword-only parameter — see Step 0), the `StorywellError` hierarchy, `log_event()`,
`mutating_session`/`readable_session`, the `request()` helper and `WizardShell`. **If a
Foundation contract looks wrong during generation, stop and report it — do not edit it.**

**Routes owned**:

| Method | Path | File | Staleness |
|---|---|---|---|
| POST | `/api/sessions/{sid}/jd` | `api/requirements.py` | marks `requirements` changed |
| PATCH | `/api/sessions/{sid}/requirements` | `api/requirements.py` | marks `requirements` changed |
| POST | `/api/sessions/{sid}/requirements/match` | `api/requirements.py` | clears `matches`, marks `suggestions` + `cover_letter` (team addition) |
| POST | `/api/sessions/{sid}/questions` | `api/requirements.py` | none |
| POST | `/api/sessions/{sid}/questions/{qid}/answer` | `api/requirements.py` | `confirmed_fact` on a real answer |
| POST | `/api/sessions/{sid}/facts` | `api/facts.py` | `confirmed_fact` |

**Screens owned**: steps 3–6 — `JDInput`, `RequirementListReview`, `RequirementChecklist`,
`FollowUpQuestions`. **Real screens, not placeholders** (the team's instruction).

**Out of scope**: suggestions (Unit 3), cover letter (Unit 4), export (Unit 6). Steps 7–9 keep
the placeholder.

---

## 2. Standing rules for this build

1. **`backend/.env` is never opened, and no key is ever printed, logged or committed.**
2. `audit.md` is appended to, never overwritten. Timestamps come from `date -u`.
3. Application code at the workspace root; `aidlc-docs/` holds documentation only.
4. Every step ends with the six gates clean: `pytest`, `ruff check`, `ruff format --check`,
   `mypy`, `tsc --noEmit`, `eslint`.
5. Commit and push after each major step.
6. **Stop only on a conflict with an approved document.** Otherwise run through.
7. Every new test asserts the **contract**, not the code. Equality and round-trips over
   `is not None`. One property per invariant, ticked off the MI-1…MI-12 table.
8. `print()` is prohibited (NFR-103). Logs carry counts and timings, never JD or resume content.

---

# PART 2 — The steps

### Step 0 — Foundation model changes *(team-approved: F1, F2, F3, F5)*

- [x] `app/models/matching.py`: `FollowUpQuestion` gains `state: QuestionState = "unanswered"`
      and `fact_id: str | None = None`, with a `model_validator` enforcing MI-6
      (`state == "answered"` iff `fact_id is not None`)
- [x] `app/models/matching.py`: `ConfirmedFact` gains `requirement: str | None = None`
- [x] `app/models/api.py`: `SessionStateResponse` gains
      `questions: list[FollowUpQuestion] = Field(default_factory=list)`
- [x] `app/store.py`: `to_response()` returns `questions=list(self.questions)`
- [x] `app/services/shared.py`: `create_confirmed_fact()` gains keyword-only
      `requirement: str | None = None`, defaulted so Unit 3's future call site is unaffected
- [x] `app/llm/prompts/__init__.py`: `UntrustedTag` gains `"requirements"` and
      `"confirmed_facts"`; `SIZE_LIMITS` gains 8,000 and 25,000; `_LIMIT_MESSAGE` gains both
- [x] **No tag for contact details** — assert this stays true
- [x] Tests: the MI-6 validator both ways; `to_response()` round-trips `questions`;
      `create_confirmed_fact(requirement=...)` stores it and the default stays `None`;
      `wrap_untrusted` neutralises markup in both new tags; `validate_size` rejects over-cap
- [x] **Contract test**: every `SessionState` field a screen reads appears in
      `SessionStateResponse`. This is the test that would have caught F1 — and Unit 5's
      `entries` bug before it
- [x] Gates, commit, push

### Step 1 — Models for this unit

- [x] `app/models/matching.py`: `QuestionState` literal
- [x] **`app/models/jd.py`** *(new file, the team's instruction)*:
      `ProposedRequirements`, `ProposedMatch`, `ProposedMatches`, `ProposedQuestion`,
      `ProposedQuestions`
- [x] **No requirement text field in any Proposed\* model** — a number only. Assert by test that
      the field set is exactly as designed, so a later edit cannot quietly add one
- [x] **No validator on `ProposedMatch`** — it must be able to hold `found` + `[]` so M4 can see
      and normalise it
- [x] `app/models/api.py`: `JDInput`, `AnswerInput` (with `max_length=1_000`), and
      `RequirementEdit` gains `max_length=300` plus a `_shape_matches_op` validator (R1–R3)
- [x] Tests: each shape validator accepts the valid combinations and rejects the rest
- [x] Gates, commit, push

### Step 2 — JD intake and extraction (FR-113, FR-201, FR-210; US-MATCH-01)

- [x] `app/services/matching.py`: `validate_jd_text()` (J1–J3, delegating to `validate_size`)
- [x] `extract_requirements(llm, jd_text) -> list[str]` with checks **E1–E5**
- [x] `app/llm/prompts/matching.py`: `EXTRACT_SYSTEM`, `extract_prompt()` — most-emphasised-first
      is stated explicitly and is the only ordering the slice has
- [x] `set_jd(session, jd_text, requirements)` (§4) — replaces requirements, clears and
      **retires** matches and questions, marks dependents stale, never touches `facts`
- [x] Tests: each of E1–E5; the 15,001-character rejection message; empty and whitespace-only;
      truncation at 20 logs `truncated=True`; E5 truncates at 300 rather than dropping
- [x] **P-JD-8** (≤20, each ≤300) and **P-JD-15** (`set_jd` never touches `facts`)
- [x] Gates, commit, push

### Step 3 — Requirement edits (FR-211, FR-212; US-MATCH-02)

- [x] `apply_requirement_edits(session, edits) -> list[str]` with R1–R9
- [x] **R9**: resolve every index against the pre-batch list, collect deletes as a set of
      original positions, apply in one pass, append adds last
- [x] `_all_or_nothing` context manager restoring `requirements`, `matches`, `questions`,
      `_counters` and `_retired`
- [x] **Required test (correction 4)**: `[delete(0), delete(1)]` on
      `["Python", "SQL", "Docker"]` gives `["Docker"]`, not `["SQL"]`
- [x] Tests: R8 duplicate rejection by both doors (add and edit); R5 at 20; R6 on the last row;
      R7 at 301 characters; R4 out of range; a failing edit mid-batch restores everything
- [x] **P-JD-12** (no duplicate text survives) and **P-JD-16** (indices resolve pre-batch)
- [x] Gates, commit, push

### Step 4 — The matching checks M1–M5 (pure, no LLM)

- [x] `app/services/matching.py`: `apply_match_checks(proposed, requirements, known_ids)`
      implementing M1 → M2 → M3 → M4 → M5 **in that order**
- [x] M3 composes `verification/matching.py::find_invalid_evidence()`
- [x] M4 ends with `verify_match_evidence()` as the final gate before any `RequirementMatch` is
      constructed
- [x] Tests: all six **required tests** from `business-rules.md` §4, by name
- [x] **P-JD-1** (MI-1, no requirement lost whatever the model returns), **P-JD-2** (MI-2),
      **P-JD-3** (MI-3), **P-JD-4** (MI-4), **P-JD-13** (M1/M2 hand off to M5, never lose a
      requirement)
- [x] **Mutation check**: remove M5 and confirm P-JD-1 fails; restore and confirm it passes
- [x] Gates, commit, push

### Step 5 — `match_requirements()` (FR-220–224; US-MATCH-03)

- [x] `match_requirements(llm, items, facts, requirements, jd_text)` — one call, then
      `apply_match_checks`
- [x] `app/llm/prompts/matching.py`: `MATCH_SYSTEM`, `match_prompt()` wrapping `resume`,
      `job_description`, `requirements` and `confirmed_facts` (§6.1)
- [x] `run_matching(session, *, llm)` — §4.1: on **success** retire and clear questions, replace
      matches, `clear_stale("matches")`, then `mark_dependents_stale(changed="matches")`
      (team addition); on failure leave everything untouched
- [x] **Foundation change (team-approved addition)**: `ChangeKind` gains `"matches"`, with
      `_MATCH_TARGETS = {"suggestions", "cover_letter"}` — deliberately not `matches` itself
- [x] `known_ids` computed from the live session: item IDs ∪ fact IDs
- [x] Tests: a 502 leaves a previous good run intact; a success clears questions and retires
      their IDs; headings are accepted as evidence; a fact ID is accepted as evidence
- [x] **P-JD-15** extended to the re-run path (facts never touched); **P-JD-17** (MI-13: marks
      only results that exist, and never re-marks `matches`)
- [x] Tests: a re-run with suggestions generated marks them stale; a re-run with **nothing**
      generated marks nothing; a re-run never leaves `matches` stale
- [x] Gates, commit, push

### Step 6 — The question checks Q1–Q5 and `generate_follow_up_questions()` (FR-301, FR-310)

- [x] `app/services/follow_up.py`: `gaps_for(session)` using `already_confirmed()` (correction 2)
- [x] `apply_question_checks(proposed, gaps)` implementing Q1 → Q2 → Q3 → Q4 → Q5
- [x] **Q5's default is written in code**: `f"Do you have experience with this: {requirement}?"`
- [x] `generate_follow_up_questions(llm, gaps)` — **returns `[]` with no LLM call when `gaps` is
      empty** (correction 3); logs `skipped_call=True`
- [x] `app/llm/prompts/matching.py`: `QUESTIONS_SYSTEM`, `questions_prompt()` wrapping
      `requirements` only — not the resume, not the facts (§6.1)
- [x] Tests: each of Q1–Q4 drops exactly what it should; Q5 supplies the default for a gap the
      model skipped; a `found` requirement never receives a question; **the no-gaps path asserts
      the LLM was not called at all**, not merely that the result was empty
- [x] **P-JD-5** (MI-5), **P-JD-10** (MI-10, Q1–Q4 never lose a gap), **P-JD-11** (MI-11, never
      re-asked once confirmed), **P-JD-7** (MI-7, question order = requirement order)
- [x] Gates, commit, push

### Step 7 — Answering (FR-320, FR-321; US-MATCH-05)

- [x] `app/services/follow_up.py`: `record_answer(session, qid, outcome, answer)` with A1–A6
- [x] Sets `question.state` and, for a real answer only, calls `create_confirmed_fact(...,
      requirement=question.requirement)` and stores `fact_id`
- [x] **Synchronous, not async** — a documented deviation from `component-methods.md`, which
      declares `async def record_answer`. Nothing in it awaits; the same deviation Foundation
      already took for `create_confirmed_fact()`
- [x] Tests: an answer creates exactly one fact, verbatim and byte-identical, with the
      requirement set; `no` and `skip` create none and set the right state; A2 rejects a
      re-answer; A1 rejects a retired `qid`; A6 rejects 1,001 characters
- [x] **P-JD-6** (MI-6), **P-JD-9** (MI-9, a retired ID is never accepted), **P-JD-14** (a match
      status is never changed by recording an answer)
- [x] Gates, commit, push

### Step 8 — API layer

- [x] `app/api/requirements.py`: five routes, all `mutating_session`, all returning
      `SessionStateResponse`
- [x] `app/api/facts.py`: `POST /facts` (FR-330), calling Foundation's service unchanged
- [x] `app/main.py`: include both routers
- [x] `app/log.py`: four new `LogEvent` members (`requirements_extracted`,
      `requirements_edited`, `matching_completed`, `questions_generated`)
- [x] Tests: each route's happy path and its 422s; 404 on an unknown `sid`; the exact user-facing
      message for every rule in `business-rules.md`; **a round-trip test feeding each response's
      own `questions` and `requirements` back in**
- [x] Gates, commit, push

### Step 9 — Frontend API layer

- [x] `src/api/types.ts`: `FollowUpQuestion` **written from scratch** (no interface exists),
      `QuestionState`, `AnswerOutcome`, `AnswerInput`, `JDInput`; `questions` on
      `SessionStateResponse`; `requirement` on `ConfirmedFact`
- [x] `src/api/client.ts`: `submitJd`, `patchRequirements`, `runMatching`, `generateQuestions`,
      `answerQuestion`, `createFact`
- [x] Tests: each sends the right method, path and body, and returns the parsed session
- [x] Gates, commit, push

### Step 10 — Step 3 screen: `JDInput` *(real, not a placeholder)*

- [x] `JDInput.tsx` + `.module.css` — textarea, live character count, Submit
- [x] The replace warning when `requirements.length > 0` (decision 6)
- [x] Tests: the count warns past 15,000 and disables Submit; the warning appears only when
      requirements exist; submitting calls `submitJd` once; the textarea is seeded from `jd_text`
      on back-navigation
- [x] Gates, commit, push

### Step 11 — Step 4 screen: `RequirementListReview` *(real)*

- [x] `RequirementListReview.tsx`, `RequirementRow.tsx` + CSS
- [x] The order explanation; the `N of 20` counter; the 300-character cap; the duplicate outline;
      the "matching will run again" notice
- [x] **One batch, pre-batch indices** (R9) — the screen does not renumber after a delete
- [x] Tests: two deletes in one batch send indices 0 and 1; Add disabled at 20; Delete disabled
      on the last row; a duplicate disables Save; the row cap is enforced
- [x] Gates, commit, push

### Step 12 — Step 5 screen: `RequirementChecklist` *(real)*

- [x] `RequirementChecklist.tsx`, `ChecklistRow.tsx` + CSS
- [x] **Match my resume button** — no screen-open effect (correction 6)
- [x] The three badges with their FR-222 evidence labels; evidence IDs **resolved to their text**
- [x] **"You confirmed" read from `facts`, by `fact.requirement === match.requirement`**
      (correction 1)
- [x] `StaleBanner` and the Re-run button when `stale.matches`
- [x] Tests: each status renders its own label; "evidence" and "partial evidence" are not
      interchangeable; **a confirmation still renders after the questions are cleared** — the
      test that proves correction 1; an unresolvable evidence ID is not shown; **no fetch fires
      on mount**
- [x] Gates, commit, push

### Step 13 — Step 6 screen: `FollowUpQuestions` *(real)*

- [x] `FollowUpQuestions.tsx`, `QuestionCard.tsx` + CSS
- [x] **Find my gaps button** (correction 6); `ROUND_SIZE = 3` as a named constant
- [x] Answer / No / Skip; the once-per-screen "cannot be changed" warning (correction 8); the
      button reads **Save answer**
- [x] "Answer more" and "Continue to suggestions" (FR-311); the progress footer
- [x] **"No follow-up questions."** when the server returns an empty list (correction 3)
- [x] The opening round on return is **computed**: the first round holding an `unanswered`
      question
- [x] Tests: rounds of exactly 3; a settled question renders disabled; the warning shows once,
      not per card; the 1,000-character cap; **no fetch on mount**; the computed opening round
      after a reload with 4 of 11 answered
- [x] Gates, commit, push

### Step 14 — Wire into the wizard and the step gates

- [x] `WizardShell.tsx`: real bodies for steps 3–6, `STEP_TITLES` rows, the six new calls
- [x] `state/reducer.ts`: `STEP_GATES` rows 3, 4, 5, 6 — **step 5 reads `!stale.matches`**, step
      6 never gates (FR-311/312)
- [x] Tests: `canAdvance` for each of steps 3–6, including the stale case; the existing
      Foundation and Unit 5 tests still pass unchanged
- [x] Gates, commit, push

### Step 15 — Documentation

- [x] `backend/README.md`: the six routes added to the table with their owners and the caps
- [x] `aidlc-docs/construction/jd-matching/code/code-summary.md`: measured results, defects
      found and fixed, requirements implemented, extension compliance, known gaps — **including
      correction 8's limitation**
- [x] Gates, commit, push

### Step 16 — Manual walkthrough in the running app *(the team's instruction)*

- [x] Start backend and frontend; go through steps 1–6 once by hand
- [x] Paste the sample resume (step 1–2), then the made-up JD (step 3)
- [x] Edit the requirement list: one add, one edit, **two deletes in one batch** (R9 in the real
      app), and one rejected duplicate (R8)
- [x] Run matching from the button; read every status and its evidence
- [x] Generate questions from the button; answer one, say no to one, skip one; advance a round
- [x] Return to step 5 and confirm **"You confirmed"** is still shown
- [x] **Re-run matching** and confirm: the questions are cleared, the facts survive, the
      confirmation still renders, and the answered requirement is **not asked again**
- [x] Record what did and did not work, honestly

### Step 17 — Real API check, three runs *(the team's instruction)*

- [x] `backend/tests/eval/sample_jd.py` — a made-up JD, entirely fictional like the resume, that
      **asks for at least one skill the resume does not show**. `sample_resume.py` lists
      *Python, SQL, R, Tableau, pandas, scikit-learn, Git* and nothing else, so the planned
      clean gaps are **AWS** and **Docker** — neither word appears anywhere in the resume. The
      JD will also carry requirements the resume clearly *does* evidence (Python, SQL,
      dashboards) so all three statuses are exercised, and one the resume evidences only partly
      (presenting to senior stakeholders — the resume says "a committee of 9 staff"), which is
      the `needs_confirmation` shape
- [x] `backend/tests/eval/test_matching_smoke.py`, `pytestmark = pytest.mark.eval`
- [x] Runs **extraction → matching → questions** end to end, three times, reporting per run:
      elapsed ms per flow and total; requirement count; the status counts; the question count;
      the number defaulted by Q5; `dropped_evidence`
- [x] Asserts, on genuine model output: every requirement appears exactly once (MI-1); every
      `found` has evidence and every `not_found` has none (MI-2, MI-3); every evidence ID
      resolves (MI-4); **at least one requirement is not `found`**, so the gap is real; a
      question exists for every gap (MI-10); no question for a `found` requirement (MI-5)
- [x] **The assertion that makes this test able to fail**: at least one status is not `found`
      *and* at least one question was generated. Without it the test would pass on a model that
      marked everything `found` and asked nothing — the same "a test that cannot fail" trap that
      the Unit 5 eval hit on a 401
- [x] Report the three runs as a table, with the real times
- [x] Gates, commit, push

---

## 3. Deviations from the approved design, declared up front

| Deviation | Why |
|---|---|
| `record_answer()` is **sync**, not `async` as `component-methods.md` declares | nothing in it awaits; Foundation took the same deviation for `create_confirmed_fact()` |
| `generate_follow_up_questions()` takes **gaps**, not `matches` | correction 3's no-call rule needs the gap list computed before the call is considered |
| Four routes beyond the two in `components.md` | the endpoint sketch has no JD, edit or question routes; the Foundation precedent permits refinement |
| `Proposed*` models live in a **new `app/models/jd.py`** | `parsing.py` is Unit 5's file; `unit-of-work.md` forbids two owners editing one file. **Confirmed by the team** |

---

## 4. What this plan will NOT do

- Not touch `app/services/resume.py`, `app/services/grouping.py` or Unit 5's screens
- Not implement suggestions, cover letter or export
- Not add a retry around `structured()` (NFR-405)
- Not satisfy NFR-505 — three runs on one JD is a smoke check, and will be reported as one
- Not add a fallback for extraction (§6 of `business-logic-model.md`)
- Not delete or mutate a `ConfirmedFact` (correction 8's limitation stands)

---

## 5. Approval

- [x] Team approves this plan before Part 2 begins
