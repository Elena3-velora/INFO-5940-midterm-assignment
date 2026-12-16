# Functional Design Plan — Unit 4: Cover Letter

**Stage**: CONSTRUCTION — Functional Design · **Unit**: `cover-letter` (build 5 of 6)
**Owner**: Linghui Zhou · **Started**: 2026-12-16T23:22:04Z

**Stories**: US-COVER-01, US-COVER-02, US-COVER-03 (all Must) · **Wizard step owned**: 8

---

## Step 0 — Carried-over change (team instruction)

- [x] Unit 2 rule A6: the unreachable "Please keep your answer under 1,000 characters." message
      removed from `jd-matching/functional-design/business-rules.md`. No code produced it; the
      screen disables Save past 1,000 and the body model caps it. Unit 3's two remaining verb
      flags recorded as accepted.

## Step 1 — Analyse unit context

- [x] `unit-of-work.md` §Unit 4, story map, US-COVER-01 to 03
- [x] `requirements.md` FR-701 to FR-706, FR-804, FR-805, FR-903 to FR-904, NFR-106, NFR-210,
      NFR-306
- [x] `component-methods.md` cover letter slice, `build_final_resume_content`
- [x] **Built code**: `store.py`, `models/export.py`, `models/api.py`, `llm/prompts/__init__.py`,
      `llm/prompts/cover_letter.py` (empty), `verification/suggestions.py`, Unit 3's service and
      step 7 components

## Step 2 — Questions

- [x] **No questions raised.** The team's eight decisions and the approved documents settle
      every open item; what remained is listed as design choices D-1 to D-12 for approval.

| Would-be question | Settled by |
|---|---|
| Effort, trigger, inputs? | Decision 1, NFR-306 |
| Paragraph count and length? | Decision 2, FR-702 |
| Greeting and name? | Decision 2, FR-705, NFR-106 |
| Company and role limits? | Decision 3 |
| What counts as a source? | Decision 4; Unit 3's rule that a fact contributes its answer |
| Edit rules? | Decision 5, Unit 3's E3/E4 and `same_text` |
| When is generation allowed? | Decision 6, FR-903.1 |
| Continue rule? | Decision 7 |
| Too-long messages? | None: limits on models and boxes only (Unit 3 approval, change 4) |

## Step 3 — Findings from the built code

- [x] F1 to F8, in `business-logic-model.md` §6

## Step 4 — Design choices (the team may overrule any)

- [x] D-1 to D-12, in `business-logic-model.md` §7. **D-5 ("Remove letter") is the one most
      likely to be struck**; nothing else depends on it except `discard_generated`

## Step 5 — Artifacts

- [x] `cover-letter/functional-design/domain-entities.md` — `CoverLetter`, `CoverLetterParagraph`,
      LLM schema, request bodies, changes to existing entities, invariants CL-1 to CL-11
- [x] `business-rules.md` — G1–G5, L1–L7, E1–E5, format flags, remove, continue and export
- [x] `business-logic-model.md` — flow, prompt, verification, staleness, findings, choices
- [x] `frontend-components.md` — step 8 screen
- [x] `requirements.md` FR-702, FR-703, FR-704, FR-706 amended; FR-707, FR-708 added (74 → 76);
      `stories.md` US-COVER-01 AC 4–5, US-COVER-02 AC 1–2, US-COVER-03 AC 1;
      `component-methods.md` cover letter slice

## Step 6 — Approval

- [x] Team approval of this design together with the Code Generation plan — APPROVED 2026-12-16T23:32:38Z
