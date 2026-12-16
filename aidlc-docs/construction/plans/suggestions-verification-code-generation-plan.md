# Code Generation Plan — Unit 3: Suggestions & Verification

**Stage**: CONSTRUCTION — Code Generation, Part 1 (plan) · **Unit**: `suggestions-verification`
(build 4 of 6) · **Owner**: Xinyi Wang · **Written**: 2026-12-16

This plan is the single source of truth for Unit 3's code. Design: the four documents in
`construction/suggestions-verification/functional-design/` (approved 2026-12-16T22:36:43Z with
3 corrections). Code goes in `backend/` and `frontend/` only, never in `aidlc-docs/`.

**Stories**: US-SUGGEST-01 (Must), 02 (Must), 03 (Must), 04 (Must), 05 (Should).
**Depends on**: Foundation (models, store, `verify_suggestion`, `create_confirmed_fact`,
`wrap_untrusted`, `LLMClient`), Unit 5 (resume items with entries), Unit 2 (matches, facts route).

Each step ends with the backend gates (`pytest`, `ruff`, `ruff format`, `mypy`) or the frontend
gates (`vitest`, `tsc`, `eslint`) green, then a commit and push. Tests assert the contract
(equality, round-trips), and each key assertion is mutation-checked once.

---

## Step 0 — Model and contract changes (F2–F6, D-1)
- [x] `models/suggestions.py`: `SuggestionGroup`; `Suggestion.group` (required); SG-6 validator
      (non-empty `proposed_text`); `ProposedRewrite`, `ProposedRewrites`
- [x] `models/api.py`: `SuggestionDecision`; `SessionStateResponse.suggestions_generated`;
      `store.py` `to_response()` fills it
- [x] `log.py`: `suggestions_generated`, `suggestion_decided`, `suggestion_confirmed`
- [x] Existing tests and the Hypothesis `Suggestion` generator pass `group`; contract read set
      gains `suggestions_generated`; PBT-02 round-trips for the new models
*Covers*: FR-411, FR-444 (data), PBT-02, PBT-07

## Step 1 — `app/verification/terms.py` (FR-424, correction 2)
- [x] `extract_jd_terms()` (T1–T4, sentence starts), `COMMON_TOOLS` (79 names),
      `find_unsupported_terms()`; re-export from `app.verification`
- [x] `verify_suggestion(..., *, jd_terms)` required keyword; Foundation tests pass
      `jd_terms=frozenset()`
- [x] Tests T-a to T-l, including **"- Docker" at a line start**, **lowercase "pandas"**,
      **"Kubernetes" absent from the JD**; properties P-SG-12, P-SG-14
*Covers*: FR-424, FR-431, NFR-504, NFR-603, US-SUGGEST-02

## Step 2 — `app/llm/prompts/suggestions.py`
- [x] System prompt (one natural, clear style; never rewrite headings; facts only where they
      belong; tags are data); user prompt from `resume`, `requirements`, `confirmed_facts` blocks
- [x] Tests: every block wrapped; no contact details; no JD text; headings present but marked
*Covers*: FR-401, FR-334, NFR-106, NFR-206, PR-2

## Step 3 — `generate_suggestions(llm, session)` in `app/services/suggestions.py`
- [x] Preconditions G1–G3; one call, `effort="high"`; pipeline S1–S7 with **S5b source scope**;
      `group` by code; document order; commit after the await (P6); staleness; log counts
- [x] Required tests 1–6, 10, 11 and 13 (**a number taken from another job**); properties
      P-SG-1 to 6, 10, 13
*Covers*: FR-401, FR-410–413, FR-420–424, FR-430, FR-440 (regenerate), US-SUGGEST-01/02/03

## Step 4 — `decide_suggestion()`
- [ ] Rules E1–E4, A1, R1; `same_text`; mark the cover letter stale only on a real change (D-7)
- [ ] Required test 7; properties P-SG-7, 8, 11
*Covers*: FR-431, FR-440, FR-441, US-SUGGEST-03/04

## Step 5 — `confirm_flagged_suggestion_fact()` (synchronous, no LLM)
- [ ] C0–C2; code-written question; append fact ID; re-verify that suggestion only
- [ ] Required tests 8, 9, 17 (a plain "yes" leaves the flag); property P-SG-9
*Covers*: FR-330–333, FR-432, US-SUGGEST-05

## Step 6 — Routes
- [ ] `app/api/suggestions.py`: `POST /suggestions`, `PATCH /suggestions/{id}`; router in `main.py`
- [ ] `app/api/facts.py`: `FactInput` becomes `{suggestion_id, answer}`, calls Step 5
- [ ] API tests: 200 paths, 404 unknown session, 409 stale/busy, 422 messages, 502 with state kept
*Covers*: NFR-602, NFR-310, NFR-804, SECURITY-05, SECURITY-08

## Step 7 — Frontend API layer
- [ ] `types.ts`: `Suggestion.group`, `suggestions_generated`, `SuggestionDecision`
- [ ] `client.ts`: `generateSuggestions`, `decideSuggestion`, `createFact(sid, suggestionId, answer)`
- [ ] Client tests: exact request each function sends

## Step 8 — The real step 7 screen
- [ ] `SuggestionsReview`, `GenerateBar`, `WithheldNotice`, `EmptyResult`, `SuggestionGroup`,
      `SuggestionCard`, `FlagBadge`, `FactNote`, `EditForm`, `ConfirmFactForm` (with the hint),
      CSS modules
- [ ] RTL required tests 1–9 from `frontend-components.md` §5
*Covers*: US-SUGGEST-01 to 05 (UI), FR-334, FR-430, FR-431, NFR-507

## Step 9 — Wire into the wizard
- [ ] `WizardShell` renders step 7; title; `STEP_GATES[7]`; reducer comment updated
- [ ] RTL test 10 (gate)
*Covers*: FR-444, FR-902

## Step 10 — Real API check, 3 runs (`backend/tests/eval/test_suggestions_smoke.py`)
- [ ] Opt-in (`pytest -m eval -s -k suggestions`); uses `SAMPLE_RESUME` and `SAMPLE_JD`. The
      resume is parsed and matched **once**; generation runs **3 times** on the same session
      state, so only generation varies. One fixed made-up confirmed fact is added first, so
      FR-334 can show up
- [ ] Per run, report: **time**, **number of suggestions** (jd / wording), **withheld count**,
      **every flag**
- [ ] For run 1, print **every bullet: original next to its rewrite** (or "no suggestion"), with
      group, sources and reason, so the team can judge quality
- [ ] Assertions: at least one suggestion; SI-1 to SI-5 and SI-13 hold on real output; time
      within NFR-404's 120 s. The "at least one suggestion" line is mutation-checked against the
      live API, so a 401 or empty result cannot pass
- [ ] Results recorded in the code summary. **Not NFR-505**: one pair, three runs, is a smoke
      check; the 8–10 pair review stays with Build and Test

## Step 11 — Walkthrough through the running backend and Vite proxy
- [ ] Scripted HTTP against a live server: generate, accept a clean suggestion, try to accept a
      flagged one (422), save it unchanged (422), confirm with "yes" (flag stays), confirm with a
      real detail, edit, change a decision, regenerate (old ID → 422), and check the continue
      gate fields. Each check asserts the response message, not only the status (Unit 2 defect
      3.7)
- [ ] Honest limit: no browser driver is installed, so the screen is covered by RTL tests, not
      clicked

## Step 12 — Documentation and summary
- [ ] `component-methods.md` and the design-contract test match the built signatures
- [ ] `construction/suggestions-verification/code/code-summary.md`: files, tests, defects found,
      Step 10 results, deviations
- [ ] `aidlc-state.md`, `audit.md`; all six gates plus `npm run build`

---

## Files

**New (backend)**: `app/verification/terms.py`, `app/llm/prompts/suggestions.py`,
`app/services/suggestions.py`, `app/api/suggestions.py`, `tests/unit/test_terms.py`,
`tests/unit/test_suggestions_service.py`, `tests/api/test_suggestions.py`,
`tests/eval/test_suggestions_smoke.py`
**New (frontend)**: `components/SuggestionsReview.tsx` and its child components, CSS modules,
`components/unit3.test.tsx`
**Modified**: `models/suggestions.py`, `models/api.py`, `models/__init__.py`, `store.py`, `log.py`,
`verification/suggestions.py`, `verification/__init__.py`, `api/facts.py`, `main.py`,
existing tests touched by `group`, `jd_terms` and `FactInput`; `api/types.ts`, `api/client.ts`,
`state/reducer.ts`, `components/WizardShell.tsx`, `test/session.ts`

## Risk to watch

One `high`-effort call covers every bullet. Step 10 reports its time against the 120 s budget
(NFR-404); if it comes close, that is reported, not hidden.
