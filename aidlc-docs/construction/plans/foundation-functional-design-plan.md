# Functional Design Plan: Unit 1 — Foundation

**Stage**: CONSTRUCTION — Functional Design (Part 1: Planning)
**Unit**: Unit 1 — Foundation (**build position 1 of 6**)
**Owner**: Linghui Zhou (also owns final integration)
**Date**: 2026-12-16 (questions revised the same day — see "Amendment note")
**Rule file**: `.aidlc-rule-details/construction/functional-design.md`

**Basis**: `unit-of-work.md` (Unit 1), `unit-of-work-story-map.md`, `components.md`,
`component-methods.md`, `component-dependency.md`, `services.md`, `requirements.md`,
`stories.md` (US-FOUNDATION-01 to 04), `technical-environment.md` §2, §3, §5, §9.

---

## Step 1: Unit Context (COMPLETE)

- [x] Read unit definition from `unit-of-work.md`
- [x] Read assigned stories from `unit-of-work-story-map.md` and `stories.md`
- [x] Read Application Design artifacts for this unit's components
- [x] Understand unit responsibilities and boundaries

### Unit scope

**Backend components** (per `components.md`):

| Component | Responsibility |
|---|---|
| `app/models/` | Every structured type: `ResumeItem`, `ConfirmedFact`, `RequirementMatch`, `Suggestion`, `StyleChoice`, plus request/response models for every endpoint. *(`ReorderSuggestion` withdrawn 2026-12-16)* |
| `app/store.py` | `SessionStore` (create/get/expire), `SessionState` (all per-session data), staleness rules FR-903/904 |
| `app/llm/client.py` | `LLMClient.structured()` — the only module importing `anthropic` (NFR-301); `FakeLLMClient` (NFR-501) |
| `app/verification/suggestions.py` | `verify_suggestion()`, `find_unsupported_numbers()`, `find_verb_inflation()` (FR-420 to 423) |
| `app/verification/matching.py` | `verify_match_evidence()` — evidence invariants (FR-222, 223) |
| `app/services/shared.py` | `create_confirmed_fact()`, `build_final_resume_content()`, `get_style_context()` |
| `app/main.py` + `app/api/__init__.py` | App shell, router registration, CORS and security headers, global error handler |

**Frontend component**: wizard shell (`frontend/src/App.tsx` + routing) — 9-step linear wizard
(FR-901, FR-902), progress indicator, back navigation, staleness display, privacy notice
(NFR-104), uniform LLM-failure message (NFR-303).

### Stories covered (4, all Must)

| Story | Covers | Core obligation |
|---|---|---|
| US-FOUNDATION-01 | FR-901, FR-902 | 9-step linear wizard, progress indicator, back navigation preserving prior inputs |
| US-FOUNDATION-02 | FR-903, FR-904 | Stale marking on resume/requirement change; export blocked until regenerated; block lifted after regeneration |
| US-FOUNDATION-03 | NFR-104, NFR-101, NFR-105 | Privacy notice before submit; nothing retained after session; no accounts or history |
| US-FOUNDATION-04 | NFR-303, NFR-301 | One uniform "could not generate, please retry" message, nothing partial, identical across every step |

### Boundary note — why this unit is unusually load-bearing

Per `unit-of-work.md`'s build sequencing (**amended 2026-12-16** to sequential, single-driver
construction), Foundation is built **first and completely** — interfaces and real
implementations together — before any feature unit starts. The signatures designed here remain
**frozen interfaces**: every later unit is built against them, and any change still requires
agreement from all three developers per the retained governance rule.

Several questions below therefore cannot be deferred to Code Generation. Sequential
construction softens the cost of a wrong answer — there are no five parallel test suites to
invalidate — but it does not remove it: Foundation's signatures are consumed by all five later
units in turn, so a change discovered at Unit 6 still reaches back through everything built
before it.

### Amendment note

Two team amendments of 2026-12-16 apply to this plan:

1. **Bullet reordering cut from the MVP** (FR-501 to FR-505, US-SUGGEST-06/07). Consequences
   here: `app/verification/` is a **2-module** package, not 3 — `verification/reordering.py` is
   not created; `app/models/` defines no `ReorderSuggestion`; and **Questions 2 and 3 are
   withdrawn** as no longer applicable, leaving 10 live questions.
2. **Sequential, single-driver construction** in the order Foundation → Resume Pipeline →
   JD & Matching → Suggestions & Verification → Cover Letter → Export. Foundation is build 1
   of 6.

Per the earlier 2026-12-16 amendment (`execution-plan.md` → Revision History), NFR Requirements
and
NFR Design run **once**, immediately after this stage, and cover all six units. The three
"Cross-Unit NFR Constraints" recorded in `execution-plan.md` are obligations of those two
stages, not of this one, but this design must not foreclose them.

---

## Step 2: Functional Design Plan

Execution steps for this stage, to be marked [x] as completed:

- [x] A. Analyze unit context (Step 1 above)
- [x] B. Generate context-appropriate questions across all mandated categories (Step 3 below)
- [x] C. Store this plan with embedded `[Answer]:` tags
- [ ] D. Collect answers from the team and validate for vagueness or contradiction
- [ ] E. Create `foundation-functional-design-clarification-questions.md` if any ambiguity is
      detected; do not proceed until resolved
- [ ] F. Generate `aidlc-docs/construction/foundation/functional-design/domain-entities.md` —
      every Pydantic model with fields, types, ID schemes, and relationships
- [ ] G. Generate `aidlc-docs/construction/foundation/functional-design/business-logic-model.md`
      — `SessionState`/`SessionStore` lifecycle, staleness state machine, LLM call flow,
      `services/shared.py` algorithms (final-resume-content assembly, confirmed-fact creation,
      style context)
- [ ] H. Generate `aidlc-docs/construction/foundation/functional-design/business-rules.md` —
      the deterministic verification rules (FR-420 to 423, FR-503, FR-222/223), staleness rules
      (FR-903/904), session expiry (FR-103), validation and error-code vocabulary
- [ ] I. Generate `aidlc-docs/construction/foundation/functional-design/frontend-components.md`
      — wizard shell hierarchy, props and state, step routing, back navigation, staleness and
      privacy-notice display, API integration points
- [ ] J. Include a "Testable Properties" section per component (PBT-01 — advisory in Partial
      mode per `requirements.md` §8.2, included because Units 2, 3 and 6 depend on these
      properties being named here)
- [ ] K. Evaluate Security Baseline and PBT compliance for this stage's artifacts; record
      compliant / non-compliant / N/A per rule with rationale
- [ ] L. Present the standardized 2-option completion message and wait for explicit approval
- [ ] M. Log approval in `audit.md`; mark Functional Design complete for Unit 1 in
      `aidlc-state.md`

---

## Step 3: Questions

**10 live questions** (Q1 and Q4 to Q12; Q2 and Q3 withdrawn 2026-12-16 — see below). Each is
a design decision that the five later units will build against, so each needs an answer before
the design artifacts can be written. A **Recommendation** line is given for each so the team can
move quickly — if you agree with all of them, answering "all recommended" is sufficient and I
will record each letter individually.

Questions 1, 6 and 9 are the ones that would be most expensive to get wrong, because they change
the frozen interfaces every later unit builds and tests against.

---

### Domain Model

## Question 1
`ResumeItem.id` values are referenced by `RequirementMatch.evidence_ids` and
`Suggestion.source_ids`, and FR-423 rejects any `source_id` not present in the session. FR-130
lets the user edit, merge, split, and delete parsed items before the JD step, and FR-131 then
treats the corrected list as the original resume. How should IDs behave across those
corrections?

A) **IDs are immutable and never reused.** An edit keeps the item's ID; a merge retires both
input IDs and creates one new ID; a split retires the original ID and creates one new ID per
fragment; a delete retires the ID permanently. Retired IDs are remembered for the session so a
stale reference fails FR-423 cleanly rather than silently resolving to different text.

B) **IDs are regenerated positionally after every correction** (`exp1.b1`, `exp1.b2`, … renumbered
each time), so IDs always reflect current position in the list.

C) **Merge keeps the first input's ID; split keeps the original ID for the first fragment** and
mints new IDs for the rest; edit and delete behave as in option A.

D) Other (please describe after [Answer]: tag below)

**Recommendation: A.** Corrections happen before matching in the normal flow (FR-902), but
FR-903 explicitly allows the user to go back and change the resume *after* matching, at which
point option B would silently repoint existing `evidence_ids` and `source_ids` at different
text — a truthfulness failure (PR-1), not merely a bug. Option A makes that situation fail
loudly via FR-423 instead.

[Answer]:

## ~~Question 2~~ and ~~Question 3~~ — **WITHDRAWN 2026-12-16 (no longer applicable)**

Both questions concerned bullet reordering, which was **cut from the MVP on 2026-12-16**
(FR-501 to FR-505; see `requirements.md` §15). They need no answer.

- **Question 2** asked how the entry/bullet hierarchy should be represented on `ResumeItem` so
  `verify_reorder(proposed_order, existing_ids)` could check "that entry's existing bullet IDs".
  `verify_reorder()` no longer exists, and it was the only consumer of that hierarchy, so
  `ResumeItem` keeps exactly the three fields specified in `technical-environment.md` §5
  (`id`, `section`, `text`) with **no `entry_id` field and no `ResumeEntry` type**.
  **The requirements-impact prompt raised against this question is therefore withdrawn** —
  `requirements.md` §7.3 continues to record `ResumeItem` as unchanged, correctly, and needs no
  edit on this account.
- **Question 3** asked which status literal `ReorderSuggestion` should use. `ReorderSuggestion`
  is withdrawn (`requirements.md` §7.2), so there is no model to give a status set.

Question numbering is **retained** so the Recommendation mapping and any answers already drafted
against Q4 to Q12 stay aligned. **10 questions now require answers: Q1 and Q4 to Q12.**

---

### Business Rules — Verification

## Question 4
FR-422 requires flagging "verbs implying greater seniority than any source verb"
(`verb_inflation:<verb>`). This check must be deterministic (NFR-603) and property-tested
(PBT-03). How should seniority be determined?

A) **A static curated verb-tier map** in `verification/suggestions.py` — for example tier 3
(`led`, `directed`, `owned`, `founded`), tier 2 (`managed`, `coordinated`, `drove`), tier 1
(`supported`, `assisted`, `contributed`, `helped`). Flag when the proposed text's highest verb
tier exceeds the highest tier found across the cited sources. Verbs absent from the map are
untiered and never trigger the flag.

B) **Flag any seniority-listed verb in the proposed text that does not literally appear in any
cited source**, with no tier comparison — a stricter, simpler rule.

C) Other (please describe after [Answer]: tag below)

**Recommendation: A.** Option B flags a legitimate synonym swap at equal seniority
(`coordinated` → `organised`) as inflation, which FR-431 then makes un-acceptable-as-is,
forcing the user to edit a suggestion that was never a truthfulness problem. Tier comparison
is the rule FR-422 actually describes ("greater seniority than any source verb").

[Answer]:

## Question 5
FR-421 flags "numbers in the proposed text that appear in no source"
(`unsupported_number:<n>`). Sources reach `verify_suggestion` as `known: dict[str, str]`
(ID to text), which includes both `ResumeItem` and `ConfirmedFact` text. How should numbers be
compared?

A) **Normalized numeric comparison.** Extract numeric tokens from both sides, strip formatting
(`%`, `$`, `,`, surrounding text), and compare numerically, so `40%` in the proposal matches
`40 percent` in a source and `1,200` matches `1200`. A proposed number matches if any source
contains an equal value.

B) **Exact string match** on the numeric token as written — `40%` matches only a literal `40%`
in a source.

C) **Normalized comparison plus a no-new-precision rule** — as option A, and additionally flag a
proposal that states a number more precisely than its source (source "about 40", proposal
"40.5%").

D) Other (please describe after [Answer]: tag below)

**Recommendation: C.** Option B produces false flags on trivial formatting differences, which
FR-431 turns into forced edits. Option C's extra rule directly serves PR-1: inventing precision
the source does not support is exactly the failure mode the truthfulness rule exists to catch.
If the team prefers to keep the first implementation minimal, A is a safe fallback and the
precision rule can be added later without an interface change.

[Answer]:

---

### Business Logic — Staleness

## Question 6
`SessionState.mark_dependents_stale(changed="resume" | "requirements")` is the single place the
FR-903 dependency rule is defined, and it is called by Unit 5 (resume corrections) and Unit 2
(requirement-list edits). FR-903 names matching, suggestions, and the cover letter as dependent
results. Which flags should each `changed` value set?

A) **Both values set all three flags** (`matches`, `suggestions`, `cover_letter`), and a flag is
set only if that result has actually been generated in this session — marking a result stale
that does not yet exist would block export under FR-904 for a result the user never asked for.

B) **Both values set all three flags unconditionally**, whether or not the result exists;
`is_export_blocked()` additionally checks existence.

C) **Differentiated**: `changed="resume"` sets all three; `changed="requirements"` sets only
`matches` and `suggestions`, on the grounds that the cover letter draws on final resume content
and confirmed facts rather than the requirement list directly.

D) Other (please describe after [Answer]: tag below)

**Recommendation: A.** Option C under-marks: FR-702 territory aside, the cover letter is
tailored to the job, so a changed requirement list does affect it, and FR-903's own wording
lists the cover letter as dependent without qualifying by which input changed. Option A keeps
the existence check in one place (`mark_dependents_stale`) rather than splitting the rule
across two methods as in option B.

[Answer]:

## Question 7
`clear_stale(flag)` is called by each slice's own regeneration function once it produces a
fresh result. Suggestions are generated from matches, so regenerating suggestions against
stale matches would produce a fresh-looking result built on out-of-date input. Should
regeneration order be enforced?

A) **Enforce the dependency order.** Regenerating suggestions while `matches` is stale raises an
error that the API layer surfaces as a 409, telling the user to regenerate matches first.
`clear_stale` itself stays a simple setter; the guard lives in a `SessionState` helper the
slices call.

B) **Do not enforce.** Each flag is cleared independently by its own slice; the wizard's linear
step order (FR-902) means the user naturally passes back through matching before suggestions.

C) **Cascade on clear** — clearing `matches` after regeneration automatically re-marks
`suggestions` and `cover_letter` stale, forcing the user forward through each step.

D) Other (please describe after [Answer]: tag below)

**Recommendation: A.** Option B relies on UI flow to protect a truthfulness-relevant
invariant, and FR-903 explicitly contemplates the user jumping backwards. Option C is close to
correct but double-marks: the flags were already set by `mark_dependents_stale`, so cascading
again on clear is redundant and makes the state machine harder to property-test.

[Answer]:

---

### Data Flow and Lifecycle

## Question 8
FR-103 requires sessions to expire after 2 hours of inactivity, and `SessionStore` exposes
`expire_inactive()`. What should drive it?

A) **Lazy expiry on access.** `SessionStore.get()` checks the session's last-touched timestamp
and raises `SessionNotFound` if it has lapsed; `expire_inactive()` additionally sweeps the dict
and is called at the start of each `get()` and `create()`. No background task, no event loop
concerns, trivially testable with an injected clock.

B) **Background sweeper task.** A FastAPI startup task runs `expire_inactive()` on a timer
(every few minutes), evicting lapsed sessions proactively so memory is reclaimed without
traffic.

C) Other (please describe after [Answer]: tag below)

**Recommendation: A.** With a single local user (NFR-201, NFR-105) memory pressure from a
handful of lapsed sessions is not a real concern, and option A removes a background task from
the test surface. An injected clock also makes the 2-hour rule property-testable without
waiting or patching time globally.

[Answer]:

---

### Integration Points

## Question 9
US-FOUNDATION-01 AC2 requires back navigation to return to a step "with my prior inputs
preserved", and US-FOUNDATION-02 requires the UI to show staleness and block export (FR-903,
FR-904). The endpoint sketch in `technical-environment.md` §5 contains no way to **read** session
state — every listed route is a POST or PATCH that writes. What should the wizard shell read
from?

A) **Add `GET /api/sessions/{sid}` to the Foundation API contract**, returning the full session
state (parsed items, JD text, matches, facts, suggestions, cover letter draft, style choice,
and the three stale flags) as a single response model. The wizard fetches
it on mount and after any mutation; back navigation re-renders from server state.

B) **Add a narrow `GET /api/sessions/{sid}/status`** returning only the current step and the
stale flags, with each step's own data re-fetched from a per-step GET that the owning unit
adds.

C) **Add no endpoint.** The wizard holds all state client-side in `useReducer` and tracks
staleness locally by remembering which inputs changed.

D) Other (please describe after [Answer]: tag below)

**Recommendation: A.** Option C makes the browser the authority on a safety property
(FR-904 export blocking) that `requirements.md` NFR-210 treats as a safety property enforced
server-side, and loses all state on refresh. Option B spreads one read contract across five
units, contradicting the frozen-interface approach. Option A is one Foundation-owned endpoint
and one response model; note it is an **addition to the API contract** beyond
`technical-environment.md`'s sketch, which §5 explicitly permits ("Application Design may
refine").

[Answer]:

## Question 10
`FakeLLMClient` is used by every unit's tests (NFR-501) and is a frozen interface — all three
developers write tests against it from day one. How should a test register the object a call
should return?

A) **Register by schema type**: `fake.register(RequirementChecklist, obj)`, and
`structured(schema=RequirementChecklist, ...)` returns the registered object. Registering two
objects for one schema queues them in order.

B) **A flat response queue**: `fake.enqueue(obj)`; each `structured()` call pops the next
object regardless of schema, raising if the popped object's type does not match the requested
schema.

C) **A callable hook**: `fake.handler = lambda system, user, schema, effort: ...`, letting a
test compute the response from the prompt it received.

D) Other (please describe after [Answer]: tag below)

**Recommendation: A.** Most Foundation and slice tests exercise one LLM call with one schema,
where option A reads clearest and does not couple a test to call ordering. It also lets a test
assert the right *kind* of call happened. Option C can be offered alongside A later as an
escape hatch for the two-call flows (Unit 2's extract-then-match) without changing A's
signature.

[Answer]:

## Question 11
`technical-environment.md` §5 places prompts in `app/llm/prompts/`, and NFR-301 keeps all
`anthropic` imports in `app/llm/client.py`. But `unit-of-work.md`'s Code Organization Strategy
requires that **no two developers edit the same file**. Where should each slice's prompt text
and per-prompt schemas live? (`requirements.md` §13 defers prompt text itself to each unit's
own Functional Design — this question is only about location and ownership.)

A) **`app/llm/prompts/` is a Foundation-owned package with one module per slice**
(`prompts/matching.py`, `prompts/suggestions.py`, `prompts/cover_letter.py`, …). Foundation
creates the package and the empty modules as part of the frozen interface; each slice owner
edits only their own module.

B) **Each slice keeps its prompts inside its own `services/*.py`**, and `app/llm/prompts/` is not
created. Fewer files; prompt and the logic that uses it sit together.

C) **Foundation owns a prompt-assembly helper only** (the NFR-206 XML wrapping of untrusted
text), and slices pass fully assembled strings to `structured()`.

D) Other (please describe after [Answer]: tag below)

**Recommendation: A.** The NFR-206 requirement that resume, JD, and writing-sample text each
be wrapped in its own XML tag is a security rule that benefits from living next to the prompts
rather than scattered through `services/`, and option A satisfies the no-shared-files rule by
splitting the package per slice. Note that whichever option is chosen, the XML-wrapping helper
must stay Foundation-owned so the rule is enforced in one place.

[Answer]:

---

### Error Handling

## Question 12
`technical-environment.md` §5 fixes the error envelope as
`{"error": {"code": str, "message": str}}`, and Foundation owns the global error handler
(NFR-305) and the generic-message rule (NFR-209). How should error codes be defined?

A) **A Foundation-owned exception hierarchy with a fixed code vocabulary.** Foundation defines
the base `StorywellError` plus the shared cases (`SessionNotFound` → 404,
`LLMError` → 503 with the uniform FR/NFR-303 retry message, `ValidationError` → 422,
`StaleResultError` → 409 per Question 7), and a documented naming convention
(`SCREAMING_SNAKE`) for the unit-specific codes each slice adds (`UPLOAD_REJECTED`,
`INVALID_SOURCE_IDS`, …). The global handler maps any `StorywellError` subclass to the envelope.

B) **Foundation defines only the envelope and the handler**; each slice raises `HTTPException`
directly with its own code strings.

C) Other (please describe after [Answer]: tag below)

**Recommendation: A.** US-FOUNDATION-04 requires the LLM-failure message to be *identical*
regardless of which step triggered it, which is only guaranteed if `LLMError` maps to that
message in one place. Option B makes the uniformity a convention five developers must each
remember.

[Answer]:

---

## How to answer

Fill in a letter after each `[Answer]:` tag for the **10 live questions: Q1 and Q4 to Q12**
(Q2 and Q3 are withdrawn and need no answer). If you agree with every recommendation, replying
"all recommended" is enough — I will record **A** for Q1, **A** for Q4, **C** for Q5, and **A**
for Q6 through Q12, and note it in `audit.md`.

If any answer is vague or two answers conflict, I will create
`foundation-functional-design-clarification-questions.md` and resolve it before writing the
design artifacts, per Step 5 of `functional-design.md`.
