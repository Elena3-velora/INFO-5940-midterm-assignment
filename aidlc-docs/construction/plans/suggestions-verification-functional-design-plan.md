# Functional Design Plan — Unit 3: Suggestions & Verification

**Stage**: CONSTRUCTION — Functional Design · **Unit**: `suggestions-verification` (build 4 of 6)
**Owner**: Xinyi Wang · **Started**: 2026-12-16T22:24:52Z

**Stories**: US-SUGGEST-01 … 05 (4 Must, 1 Should). US-SUGGEST-08 cut at the start of this stage.
**Wizard step owned**: 7 (suggestions)

---

## Step 0 — Scope cut: writing style (team instruction)

- [x] `requirements.md` §5.6 FR-601–604 cut; FR-102, FR-113, FR-401, NFR-101, NFR-206, §7.5, §10,
      §14, §15 updated
- [x] `stories.md` US-SUGGEST-08 cut, US-COVER-01 note, count 24 → 23; `personas.md`,
      `unit-of-work.md`, `unit-of-work-story-map.md`, `components.md`, `component-methods.md`,
      `application-design.md`, `services.md`, `component-dependency.md`
- [x] `vision.md`, `README.md`, `technical-environment.md`
- [x] Foundation and Unit 2 design documents (dated notes; plans and audit left as history)
- [x] Code: `StyleChoice`, `SessionState.style`/`writing_sample`, `SessionStateResponse.style`,
      `get_style_context()`, the `writing_sample` tag/cap/message, frontend type and fixtures
- [x] Tests: 15 style tests removed, 1 guard test added (style and writing sample stay off the
      read model). **Gates clean**: 856 backend, 183 frontend, ruff, ruff format, mypy, tsc,
      eslint, build

## Step 1 — Analyse unit context

- [x] `unit-of-work.md` §Unit 3, story map, US-SUGGEST-01…05
- [x] `requirements.md` FR-330–333, FR-401–441, FR-808, FR-903.1, NFR-306, NFR-405, NFR-504
- [x] `component-methods.md` — suggestions slice, `verify_suggestion`, `create_confirmed_fact`
- [x] **Built code**: `models/suggestions.py`, `verification/suggestions.py`, `store.py`,
      `api/facts.py`, `services/shared.py`, `llm/prompts/__init__.py`, `state/reducer.ts`

## Step 2 — Questions

- [x] **No questions raised.** The team's nine decisions and the approved documents settle
      every open item.

| Would-be question | Settled by |
|---|---|
| Which effort level? | Decision 1 and NFR-306: `high` for rewriting |
| What does the model see? | FR-410 (bullets, headings citable), FR-411 (evidence), decision 5 (facts) |
| Where does the term check live? | NFR-603: deterministic checks go in `app/verification/` |
| What stale marking on regenerate? | Decision 8 + FR-903.1: cover letter only |
| Edit cap? | Unit 2's A6 cap, 1,000 characters, reused |

## Step 3 — Findings from the built code (reported for approval)

- [x] **F1** `POST /facts` creates a fact but re-checks no suggestion, so decision 7 cannot
      happen through it. Resolved by naming the suggestion in that request (D-1 below)
- [x] **F2** `verify_suggestion()` cannot see the JD, so it cannot run FR-424 — needs `jd_terms`
- [x] **F3** `SessionStateResponse` cannot tell "generated, zero suggestions" from "never
      generated", so the decision 9 gate is unwritable — needs `suggestions_generated`
- [x] **F4** `Suggestion` has no `group` field (decision 3)
- [x] **F5** `confirm_flagged_suggestion_fact()` is declared `async` with an `llm` argument, but
      nothing in it calls the model
- [x] **F6** `LogEvent` is a closed enum and needs three new values

## Step 4 — Design choices made here (the team may overrule any)

- [x] **D-1** Confirm goes through the existing `POST /facts`, which gains a required
      `suggestion_id`; code writes the question. FR-330's "existing endpoint" stays true, and
      the fact and the re-check happen in one locked request
- [x] **D-2** The step 7 gate also requires suggestions not to be out of date (FR-444)
- [x] **D-3** Unknown or heading bullet IDs are dropped and logged, not counted as withheld
- [x] **D-4** If the model returns two rewrites for one bullet, the first is kept
- [x] **D-5** The prompt carries the requirement list with statuses, not the whole JD
- [x] **D-6** Deciding and confirming need fresh suggestions (409 when out of date)
- [x] **D-7** A decision that changes nothing does not mark the cover letter stale
- [x] **D-8** An edit replaces the proposed text; the model's version is not kept
- [x] **D-9** Generation needs matching to have run and be current; no bullets means no call

## Step 5 — Generate artifacts

- [x] `business-logic-model.md` — three flows, the S1–S7 pipeline, the term algorithm, routes
- [x] `business-rules.md` — checks, decision and confirm rules, messages, required tests
- [x] `domain-entities.md` — model changes F2–F6
- [x] `frontend-components.md` — step 7 screen, gate, API calls

## Step 6 — Extension compliance

- [x] Security Baseline evaluated per rule (completion message)
- [x] PBT Partial — invariants SI-1…SI-12, one property each (P-SG-1…P-SG-12)
- [x] Resiliency Baseline **skipped** (opted out; rules file never loaded) — logged

## Step 7 — Approval

- [x] Present completion message and stop
- [x] Record the team's response in `audit.md` — **APPROVED 2026-12-16T22:36:43Z**, F1–F6 and
      D-1–D-9 accepted, with 3 corrections
- [x] Mark the stage complete in `aidlc-state.md`

## Step 8 — The team's 3 corrections (applied)

- [x] **1** Source scope: an in-entry bullet cites only its own entry and facts; other live
      sources removed at S5b; entry-less items cite anything; nonexistent IDs still withheld
      (FR-413, SI-13)
- [x] **2** `COMMON_TOOLS`, 79 names matched case-insensitively regardless of the JD; everyday
      words left out (FR-424, SI-14, `business-rules.md` §4.1)
- [x] **3** Confirm-form hint "Include the tool, number or role itself."
- [x] Four required tests added: number from another job, "- Docker", lowercase "pandas",
      Kubernetes absent from the JD
