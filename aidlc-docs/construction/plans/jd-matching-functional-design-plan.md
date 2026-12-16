# Functional Design Plan — Unit 2: JD & Matching

**Stage**: CONSTRUCTION — Functional Design · **Unit**: `jd-matching` (build 3 of 6)
**Owner**: Xinyi Wang · **Started**: 2026-12-16T20:53:47Z

**Stories**: US-MATCH-01 … US-MATCH-05 (5, all Must)
**Wizard steps owned**: 3 (JD input), 4 (requirement review), 5 (checklist), 6 (follow-up questions)

---

## Step 1 — Analyse unit context

- [x] `unit-of-work.md` §Unit 2 — responsibilities, 5 stories, definition of done
- [x] `unit-of-work-story-map.md`, `components.md` §JD & Matching slice
- [x] `component-methods.md` — `services/matching.py`, `services/follow_up.py`,
      `verification/matching.py`
- [x] `requirements.md` — FR-113, FR-201, FR-210–212, FR-220–224, FR-301, FR-310–312,
      FR-320–321, FR-330, FR-902
- [x] `stories.md` — US-MATCH-01…05 acceptance criteria
- [x] Foundation `business-logic-model.md` §7 route ownership table
- [x] **The built code**, not only the design: `app/models/matching.py`, `app/store.py`,
      `app/verification/matching.py`, `app/llm/prompts/__init__.py`, `app/services/shared.py`

## Step 2 — Questions

- [x] **No questions raised.** The team's six decisions settle every open item, and the
      remainder were already answered in approved documents. Searched before asking, per the
      standing rule added after two needless questions at the Unit 5 stage.

Resolved from approved documents rather than asked:

| Would-be question | Settled by |
|---|---|
| Does an FR-211 edit re-run matching automatically, or mark it stale? | `component-methods.md` — `apply_requirement_edits` marks stale; the user re-runs |
| How is a requirement identified across matches, questions and facts? | Foundation's own models: `RequirementMatch.requirement` and `FollowUpQuestion.requirement` are both `str`. The chain is text-keyed already |
| Are rounds of 3 paginated server-side or client-side? | Decision 3 — questions are *generated* in one call and *shown* in rounds; showing is the frontend's |
| Is the round index persisted across reload? | Derivable: answered state is on the question, so the first round holding an unanswered question is computed, not stored |
| What if the JD yields more than 20 requirements? | Decision 1 — at most 20, most emphasised first |

## Step 3 — Findings from the built code (reported, not asked)

- [x] **F1** `SessionStateResponse` omits `questions` although `SessionState` has it
- [x] **F2** `FollowUpQuestion` cannot record "no" or "skipped"
- [x] **F3** `ConfirmedFact` has no requirement link
- [x] **F4** `drop_unsupported_matches()` conflicts with decision 2 on one case
- [x] **F5** `wrap_untrusted()` has no tag for requirements or confirmed facts (raised by
      correction 7)

**All five were approved 2026-12-16T21:00:30Z.** F1–F3 and F5 are Foundation model changes of
the same shape the team approved for Unit 5. F4 was resolved in favour of decision 2 and the
function is now **deleted** with its five tests, on the team's instruction that no unit needs
it (`business-rules.md` §5).

## Step 4 — Generate artifacts

- [x] `business-logic-model.md` — the three flows, checks M1–M5 and Q1–Q5, routes, staleness,
      prompt construction
- [x] `business-rules.md` — validation, the normalisation table, F4's resolution
- [x] `domain-entities.md` — model changes and why each is needed
- [x] `frontend-components.md` — four screens, step gates, API calls

## Step 5 — Extension compliance

- [x] Security Baseline evaluated per rule (see completion message)
- [x] Property-Based Testing Partial — properties P-JD-1 … P-JD-16 defined against the
      invariant table, one per invariant
- [x] Resiliency Baseline **skipped** (opted out; rules file never loaded) — logged in
      `audit.md`

## Step 6 — Approval

- [x] Present completion message and stop
- [x] Record the team's response in `audit.md` — **APPROVED 2026-12-16T21:00:30Z** with F1–F4
      accepted and 8 corrections
- [x] Mark the stage complete in `aidlc-state.md`

## Step 7 — The team's 8 corrections (applied 2026-12-16T21:00:30Z)

- [x] **Deleted `drop_unsupported_matches()` and its 5 tests** — 696 backend tests pass
- [x] **C1** "You confirmed" reads `ConfirmedFact.requirement`, not the question
- [x] **C2** A successful re-run clears and retires questions, keeps facts, and never re-asks a
      requirement that already has a fact of the same text
- [x] **C3** Question checks **Q1–Q5** defined, with the code-written default and the no-gaps
      no-call rule
- [x] **C4** Batch edit indices resolve against the pre-batch list (R9) + required test
- [x] **C5** Duplicate requirements rejected (R8)
- [x] **C6** Matching and question generation start from a button, not a screen-open effect
- [x] **C7** 300/1,000-character caps (R7, A6) and two new `UntrustedTag` values (F5)
- [x] **C8** "a submitted answer cannot be changed" recorded as a known limitation
