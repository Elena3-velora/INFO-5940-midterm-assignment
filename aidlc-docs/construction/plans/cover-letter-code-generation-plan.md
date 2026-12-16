# Code Generation Plan — Unit 4: Cover Letter

**Stage**: CONSTRUCTION — Code Generation, Part 1 (plan) · **Unit**: `cover-letter`
(build 5 of 6) · **Owner**: Linghui Zhou · **Written**: 2026-12-16

This plan is the single source of truth for Unit 4's code. Design: the four documents in
`construction/cover-letter/functional-design/`, submitted for approval together with this plan.
Code goes in `backend/` and `frontend/` only, never in `aidlc-docs/`.

**Stories**: US-COVER-01, 02, 03 (all Must). **Depends on**: Foundation (store, models,
`wrap_untrusted`, `LLMClient`, `build_final_resume_content`), Unit 5 (items, contact), Unit 2
(matches, facts), Unit 3 (the three claim finders, `jd_terms_for`, `same_text`, step 7 helpers).

Each step ends with its gates green — backend `pytest`, `ruff`, `ruff format`, `mypy`; frontend
`vitest`, `tsc`, `eslint --max-warnings 0` — **checked by the gate's own exit code**, then a
commit and push. Tests assert the contract (equality, round trips, exact messages), and each key
assertion is mutation-checked once from a scratch backup, never with `git checkout`.

---

## Step 0 — Models and contract changes (F1, F3, F4, F7, D-4, D-7, D-10)
- [x] `models/cover_letter.py`: `CoverLetterParagraph`, `CoverLetter` (computed `greeting`,
      `closing`), `ProposedParagraph`, `ProposedLetter`, constants; exported from `app.models`
- [x] `models/api.py`: `CoverLetterRequest`, `ParagraphEdit`; `SessionStateResponse.cover_letter`
      replaces `cover_letter_body`; adds `final_resume_items`
- [x] `store.py`: `cover_letter` field; `discard_generated()`; flagged-letter export reason;
      `to_response()` fills both new fields. `models/export.py`: `ExportContent.cover_letter`
- [x] `llm/prompts/__init__.py`: `company`, `role_title` tags (100 each); `log.py`: 3 events
- [x] Existing tests touched by `cover_letter_body` updated; PBT round trips for the new models;
      contract read set
*Covers*: FR-706 (data), FR-708 (export reason), decision 5

## Step 1 — `app/verification/letter.py` (FR-707, F2, D-3)
- [x] `find_format_flags(text)` (placeholder, greeting, sign_off) and
      `check_paragraph(text, source_texts, jd_terms)`; re-export from `app.verification`
- [x] Tests for every format rule and both sides of each (e.g. "Thank you for your time." is not
      a sign-off; "[Company Name]" is a placeholder); claim flags reuse Unit 3's finders
- [x] Properties: CL-10 (copied source text has no claim flags); adding a source never adds a flag;
      a claim present only in requirement text is flagged (CL-9)

## Step 2 — `app/llm/prompts/cover_letter.py`
- [x] System prompt (business-logic-model.md §2.2) and `letter_prompt(final_items, matches, facts,
      company, role_title)`
- [x] Tests: no contact, no raw JD, no evidence IDs; `company`/`role_title` tags absent when not
      typed and present (escaped) when typed; injected closing tags cannot break out (CL-8)

## Step 3 — `draft_cover_letter` (G1–G5, L1–L7, commit)
- [x] `app/services/cover_letter.py` with `FakeLLMClient` tests: each G rule's exact message; L1
      and L2 failures are `LLMError` and store nothing; unknown source IDs removed and counted;
      flags on a number from another source only; `effort="high"`; old IDs retired
- [x] Properties: CL-1, CL-2, CL-3, CL-5, CL-6 (a failed call leaves the old letter equal)

## Step 4 — `edit_letter_paragraph` and `discard_cover_letter` (E1–E5, remove)
- [x] Tests for E1 to E5 with exact messages; unflagged same-text save allowed; remove with and
      without a letter; remove while out of date
- [x] Properties: CL-4, CL-7 (edit changes only its paragraph, stale flags unchanged)

## Step 5 — Routes (`app/api/cover_letter.py`, registered in `main.py`)
- [ ] `POST /cover-letter`, `PATCH /cover-letter/paragraphs/{paragraph_id}`, `DELETE /cover-letter`
      under `/api/sessions/{sid}`, all holding the session lock and returning the session
- [ ] API tests asserting messages, not only statuses; 502 keeps the old letter; over-long company
      and paragraph are 422; round trip: every returned paragraph ID can be edited back
*Covers*: FR-702 to FR-708 end to end

## Step 6 — Frontend API layer
- [ ] `api/types.ts` (`CoverLetter`, `CoverLetterParagraph`, `cover_letter`, `final_resume_items`),
      `api/client.ts` (three functions), fixtures; `api/unit4.test.ts` checks method, URL and body

## Step 7 — The real step 8 screen
- [ ] Move the source-line helper into `suggestionText.ts` (step 7 uses it unchanged); extend
      `flagText` with the three format flags
- [ ] `LetterParagraph.tsx`, `CoverLetterStep.tsx` (+ CSS modules) per frontend-components.md
- [ ] `components/unit4.test.tsx` (RTL): letter shown as exported (greeting, paragraphs, closing,
      name); missing-name note is not letter text; warnings per paragraph; Sources open and resolved
      to final text; edit sends typed text and keeps the draft on refusal; replace-edits confirm
      appears only when a paragraph is edited; company/role pre-filled and capped at 100

## Step 8 — Wire step 8 into the wizard
- [ ] `WizardShell.tsx`: title "Cover letter (optional)", handlers through `onMutate`, renders
      `CoverLetterStep`; the placeholder moves to step > 8
- [ ] `state/reducer.ts` `STEP_GATES[8]` (CL-11); reducer and shell tests: no letter passes, stale
      blocks, flagged blocks, clean passes
- [ ] `npm run build` clean

## Step 9 — Real API check, 3 runs (`backend/tests/eval/test_cover_letter_smoke.py`)
- [ ] Opt-in (`pytest -m eval -s -k cover_letter`) on **`SAMPLE_RESUME_WEAK`** and `SAMPLE_JD`:
      parse, match and generate suggestions once, accept every unflagged suggestion (so the letter
      uses final text), then generate the letter **3 times**. Runs 1 and 2 with company and role
      typed; run 3 without (D-12)
- [ ] Per run, report: **time**, **paragraphs**, **words**, **every flag**, **removed source IDs**
- [ ] **Print one full letter** (run 1) exactly as it will be exported: greeting, paragraphs with
      their sources, closing, the sample's made-up name
- [ ] Assertions: 3–4 paragraphs; every stored source ID is live; time within 120 s (NFR-404);
      run 3 names no company. The "at least one paragraph cites a source" line is mutation-checked
      against the live API, so an empty or failed result cannot pass
- [ ] Not NFR-505: the manual 8–10 pair review stays with Build and Test

## Step 10 — Walkthrough through the running backend and Vite proxy
- [ ] Scripted HTTP (`backend/tests/eval/walkthrough_cover_letter.py`): generate before
      suggestions (409 message), generate, gate fields, edit a paragraph, save a flagged paragraph
      unchanged (422, if the model flagged one), change a suggestion decision (letter out of date,
      edit refused 409 with E2's message, export reason present), regenerate (old IDs → 422),
      remove the letter (export reasons clear). Each check asserts the message
- [ ] No browser driver: the team clicks through step 8 themselves

## Step 11 — Documentation and summary
- [ ] `component-methods.md` and the design-contract test match the built signatures
- [ ] `construction/cover-letter/code/code-summary.md`: files, tests, defects found, Step 9
      results, walkthrough, differences from the design
- [ ] `aidlc-state.md`, `audit.md`; all gates plus `npm run build`

---

## Files

**New (backend)**: `app/models/cover_letter.py`, `app/verification/letter.py`,
`app/services/cover_letter.py`, `app/api/cover_letter.py`; tests `test_letter_checks.py`,
`test_cover_letter_prompt.py`, `test_cover_letter_service.py`, `test_cover_letter_edits.py`,
`tests/api/test_cover_letter.py`, `tests/eval/test_cover_letter_smoke.py`,
`tests/eval/walkthrough_cover_letter.py`
**New (frontend)**: `components/CoverLetterStep.tsx`, `LetterParagraph.tsx`, CSS modules,
`components/unit4.test.tsx`, `api/unit4.test.ts`
**Modified**: `models/api.py`, `models/export.py`, `models/__init__.py`, `store.py`, `log.py`,
`llm/prompts/__init__.py`, `llm/prompts/cover_letter.py`, `verification/__init__.py`, `main.py`,
tests touched by `cover_letter_body`; `api/types.ts`, `api/client.ts`, `state/reducer.ts`,
`components/WizardShell.tsx`, `SuggestionCard.tsx`, `suggestionText.ts`, `test/session.ts`

## Risk to watch

One `high`-effort call writes the whole letter; Step 9 reports its time against the 120 s budget
(NFR-404). The format flags depend on the model obeying "no greeting, no sign-off"; Step 9 reports
how often it does not.
