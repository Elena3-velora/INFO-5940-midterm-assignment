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
- [x] D. Collect answers from the team and validate for vagueness or contradiction —
      **COMPLETE 2026-12-16**. 11 answers recorded; no answer was vague; no two answers
      contradict each other. Three answers contradict the **plan's own option text** and are
      treated as corrections to it (Q4, Q5, Q12). Two matters require the team before the
      design can be written — see Step 4.
- [x] E. Create `foundation-functional-design-clarification-questions.md` if any ambiguity is
      detected; do not proceed until resolved — **RESOLVED 2026-12-16**. All three answered A;
      the team also reviewed the three recorded design decisions, accepting all three and
      correcting FR-410/US-SUGGEST-01 so headings stay citable as evidence.
- [x] F. Generate `aidlc-docs/construction/foundation/functional-design/domain-entities.md` —
      every Pydantic model with fields, types, ID schemes, and relationships
- [x] G. Generate `aidlc-docs/construction/foundation/functional-design/business-logic-model.md`
      — `SessionState`/`SessionStore` lifecycle, staleness state machine, LLM call flow,
      `services/shared.py` algorithms (final-resume-content assembly, confirmed-fact creation,
      style context)
- [x] H. Generate `aidlc-docs/construction/foundation/functional-design/business-rules.md` —
      the deterministic verification rules (FR-420 to 423, FR-503, FR-222/223), staleness rules
      (FR-903/904), session expiry (FR-103), validation and error-code vocabulary
- [x] I. Generate `aidlc-docs/construction/foundation/functional-design/frontend-components.md`
      — wizard shell hierarchy, props and state, step routing, back navigation, staleness and
      privacy-notice display, API integration points
- [x] J. Include a "Testable Properties" section per component (PBT-01 — advisory in Partial
      mode per `requirements.md` §8.2, included because Units 2, 3 and 6 depend on these
      properties being named here) — **49 properties named** across the four artifacts, plus
      7 required example tests
- [x] K. Evaluate Security Baseline and PBT compliance for this stage's artifacts; record
      compliant / non-compliant / N/A per rule with rationale — see `audit.md`, entry of
      2026-12-16 "Functional Design (Unit 1) — artifacts generated"
- [x] L. Present the standardized 2-option completion message and wait for explicit approval
- [x] M. Log approval in `audit.md`; mark Functional Design complete for Unit 1 in
      `aidlc-state.md` *(ticked 2026-12-17: audit.md "Functional Design (Unit 1 — Foundation): APPROVED", 2026-12-16T17:07:53Z; marked complete in aidlc-state.md)*

---

## Step 3: Questions

**ANSWERED 2026-12-16.** The team answered Q1 and Q4 to Q12, **reinstated and answered Q2**,
and confirmed Q3's withdrawal. Every answer is recorded below its question with the team's
verbatim reason, per their instruction ("Please record each one with its reason under its
[Answer] tag").

Nine answers accept the recommendation with additions or corrections; **Q5 was answered D**
(a new option), and **Q2 reverses the plan's own withdrawal**. Three answers correct the plan
itself rather than merely choosing from it — Q4 (tier map), Q5 (substring matching) and Q12
(502, not 503) — and are treated as authoritative over the option text they correct.

Questions 1, 6 and 9 were flagged as the most expensive to get wrong, because they change the
frozen interfaces every later unit builds and tests against. All three were answered with
additions, which are recorded as binding.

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

[Answer]: **A** — IDs are immutable and never reused.

**Team's reason (2026-12-16)**: "Retired IDs must never point to different text. Otherwise
source tracing breaks."

Recorded consequences: edit keeps the ID; merge retires both input IDs and mints one new ID;
split retires the original and mints one new ID per fragment; delete retires the ID
permanently. `SessionState` keeps a session-scoped retired-ID set so a stale `evidence_id` or
`source_id` fails FR-423 loudly instead of resolving to different text (PR-1).

## Question 2 — withdrawn 2026-12-16, then **REINSTATED the same day** by the team's answer

Question 2 asked how the entry/bullet hierarchy should be represented on `ResumeItem` so
`verify_reorder(proposed_order, existing_ids)` could check "that entry's existing bullet IDs".
It was withdrawn when FR-501 to FR-505 were cut, on the stated ground that `verify_reorder()`
was the hierarchy's only consumer.

**That ground was wrong.** The team identified a second, independent consumer the withdrawal
had missed: **FR-803's export template**, which prints each experience or project heading
(company, title, dates) with its own bullets underneath. Grouping is still required, for a
reason that has nothing to do with reordering.

[Answer]: **Reinstated — add the hierarchy.** `ResumeItem` gains an entry identifier plus a
field distinguishing an entry's heading from its bullets.

**Team's reason (2026-12-16)**: "We understand Q2 is withdrawn, but we still need the entry
grouping for export. FR-803 prints each experience or project heading (company, title, dates)
with its own bullets underneath. Please add entry_id, plus a field that separates an entry's
heading from its bullets. We approve the requirements.md §7 and §15 updates."

Recorded consequences:

1. `ResumeItem` is **no longer** the three-field model of `technical-environment.md` §5. The
   design adds `entry_id: str | None` and `kind: Literal["heading", "bullet"]` (exact field
   names fixed in `domain-entities.md`).
2. **`requirements.md` §7.3 is now wrong** — it records `ResumeItem` as "used as specified in
   `technical-environment.md` Section 5". It moves to a new §7 subsection for changed models,
   with a §15 revision entry. The team has approved both edits.
3. `aidlc-state.md` "Data Model Changes Agreed During Requirements Analysis" gains a third
   entry.
4. **The withdrawal of the earlier requirements-impact prompt is itself withdrawn.** That
   prompt was correct; withdrawing it rested on `verify_reorder()` being the only consumer.

Two consequences are **design decisions, not team answers** — recorded here and carried into
`domain-entities.md` and `business-rules.md`:

- **Headings are never rewritten.** `generate_suggestions()` considers only items with
  `kind="bullet"`. A proposed rewrite of a company name, job title, or date would be a
  truthfulness hazard with no upside (FR-401 concerns bullet text), and FR-803 prints headings
  verbatim.
- **A merge across two entries is rejected** (`InvalidInputError` → 422). Under Question 1 a
  merge mints one new ID, and that item must belong to exactly one entry; merging bullets from
  two different entries has no well-defined `entry_id`. Within one entry, merge and split are
  unaffected.

## ~~Question 3~~ — **WITHDRAWN 2026-12-16 (no longer applicable)**

Question 3 asked which status literal `ReorderSuggestion` should use. `ReorderSuggestion` is
withdrawn (`requirements.md` §7.2), so there is no model to give a status set. The team
confirmed: *"Q3: Withdrawn, agreed."*

Question numbering is **retained** throughout so earlier cross-references stay aligned.
**11 questions were answered on 2026-12-16: Q1, Q2 (reinstated), and Q4 to Q12.**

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

[Answer]: **A**, with four binding modifications from the team.

**Team's reason (2026-12-16)**: "A, but keep the verb levels already in
technical-environment.md §9, where 'managed' is level 3. If a source has no listed verb, treat
it as level 1, so 'took part in' to 'led' is still flagged. Cover common forms such as lead,
leads, leading and led."

Recorded consequences:

1. **`technical-environment.md` §9's `VERB_LEVEL` is authoritative**, not the tiering sketched
   in option A above: level 1 = assisted, participated, contributed, supported, helped;
   level 2 = built, developed, created, implemented, designed; level 3 = led, **managed**,
   owned, directed, spearheaded. Option A's text placed `managed` at tier 2 — **§9 wins**.
2. **Source floor of 1**: the comparison is against `max(source_level, 1)`, so a source
   containing no listed verb ("took part in a capstone project") still flags a level-2 or
   level-3 proposal verb. This matches §9's reference implementation exactly.
3. **Inflected forms map to the same level** — lead / leads / leading / led, manage / manages /
   managing / managed, and so on for every listed lemma. §9's map lists only one form per verb;
   the design expands it.
4. **Verbs absent from the map stay untiered (level 0) and never raise the flag.**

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

[Answer]: **D** — compare **complete numeric tokens by value and unit**.

**Team's reason (2026-12-16)**: "D. Compare complete numeric tokens and keep their units. 1,200
equals 1200, and 40% equals '40 percent', but 40% must not be supported by '40 users', and 5
must not be supported by 15%. Treat 'three' and 3 as equal for one to ten. Option C strips the
% sign, which would let an invented percentage pass. Its precision rule is not needed, because
40.5 already differs from 40. Add a test for each case."

Recorded consequences:

1. A numeric token is normalized to a **(value, unit)** pair, unit being `percent`
   (`%`, "percent", "percentage"), `currency` (`$`, "dollar", "dollars", "USD"), or `bare`.
2. A proposed token is supported only if some source token has **both the same value and the
   same unit**. So `40%` is supported by "40 percent" but **not** by "40 users"; `1,200`
   is supported by `1200`; a bare number is not supported by a currency amount.
3. **Whole-token matching, never substring**: `5` is not supported by `15%`. This is a
   deliberate departure from §9's reference `find_unsupported_numbers`, whose
   `n not in source_text` test would wrongly accept it — see "Departures from
   `technical-environment.md` §9" below.
4. **Word numbers one to ten are equal to their digits**, in both directions.
5. **No no-new-precision rule** (option C's addition is dropped): exact value comparison
   already flags `40.5` against a source of `40`.
6. **One test per case named above** is required, per the team's instruction.

**AMENDED 2026-12-16 (same day), after the team found a gap in the approved rule.** The recorded
answer above stands as given; this note records what was added. `10K users` tokenized as the
value **10**, so a source reading `10 teams` supported it — an invented order of magnitude
passing verification clean. The amendment: **K, M and B multiply the value** (`10K` = 10,000,
`$5M` = 5,000,000); **any other letter run immediately after the digits becomes the unit**, which
covers the team's `3x` and generalizes to `5MB`; and **a letter immediately before the digits
suppresses the token**, so `B2B` is not read as 2,000,000,000. Eight further required tests. Full
rule in `business-rules.md` §2, "The 10K gap".

**AMENDED AGAIN 2026-12-16**, on the team finding the same gap in its written-out form:
`10 million users` still read as bare 10, and `$5 million` was supported by a bare `$5`.
**`hundred`, `thousand`, `million` and `billion` are now multipliers** after a digit or a word
number, with a space or hyphen allowed, so `$5 million` equals `$5M` and `two hundred` equals
200. Eight further required tests (16 to 23). One residual is **flagged and not fixed**: word
numbers above ten are still unrecognised, so `twenty million` produces no token at all. See
`business-rules.md` §2, "The spelled-out magnitude gap".

**AMENDED A THIRD TIME 2026-12-16, and CLOSED for the MVP.** The team directed that the flagged
residual be fixed: **word numbers 1 to 99** are recognised, **compounds such as `twenty-five` are
one value (25, never 20 and 5)**, and **`a`/`an` before a magnitude word is 1**. Ten further
required tests (24 to 33). The team declared this **the last change to the number rule for the
MVP** and asked that remaining limits be recorded as known limitations — **nine are listed** in
`business-rules.md` §2, "Known limitations", each marked over-flag (safe) or under-flag (PR-1
risk). Three under-flag; all three require a misspelling or non-US notation.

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

[Answer]: **A**, plus a fourth and fifth `changed` value.

**Team's reason (2026-12-16)**: "A, with an addition. Changing a suggestion decision or adding
a confirmed fact after the cover letter exists marks only cover_letter stale, so the letter
never contains text the user has since rejected. We approve updating FR-903 and
US-FOUNDATION-02."

Recorded consequences:

1. `mark_dependents_stale(changed=...)` widens from
   `Literal["resume", "requirements"]` to
   `Literal["resume", "requirements", "suggestion_decision", "confirmed_fact"]`.
2. `"resume"` and `"requirements"` set all three flags (option A); `"suggestion_decision"` and
   `"confirmed_fact"` set **only** `cover_letter`.
3. Option A's existence test holds throughout: a flag is set only if that result has actually
   been generated in this session, so a user who never generated a cover letter is never
   blocked from export by one.
4. `decide_suggestion()` (Unit 3) and `create_confirmed_fact()` (Unit 1) become callers of
   `mark_dependents_stale`. This is new for both.
5. **FR-903 and US-FOUNDATION-02 are extended** — approved by the team in this answer.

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

[Answer]: **A**, extended to the cover letter.

**Team's reason (2026-12-16)**: "A. Also block cover letter generation while suggestions are
stale."

Recorded consequences: `SessionState` exposes one guard used by both slices. Regenerating
suggestions while `matches` is stale raises `StaleResultError` (→ 409), and generating or
regenerating the cover letter while `suggestions` **or** `matches` is stale raises the same
error. `clear_stale()` stays a plain setter.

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

[Answer]: **A**, with the refresh rule and a frontend prohibition.

**Team's reason (2026-12-16)**: "A. Every successful get() refreshes the timer. The frontend
must not poll."

Recorded consequences: `SessionStore.get()` checks the injected clock against
`last_touched`, raises `SessionNotFound` if the 2-hour window (FR-103) has lapsed, and
otherwise **sets `last_touched = now`** before returning. No background task. The wizard calls
`GET /api/sessions/{sid}` on mount and after each mutation only — **a polling timer is
prohibited**, and `frontend-components.md` will state this as a rule, not a preference, since a
poll would silently defeat FR-103 by keeping every session alive forever.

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

[Answer]: **A**, with four additions.

**Team's reason (2026-12-16)**: "A, with additions. Store only the session ID in sessionStorage
so a page reload restores the wizard. If the session has expired, show 'Your session ended' and
a 'Start over' button. Lock edits and navigation while a generation request is running, with a
timeout so the user is never stuck. When suggestions are regenerated, all decisions reset to
pending."

Recorded consequences:

1. `GET /api/sessions/{sid}` is added to the Foundation API contract, returning the whole
   session state plus the three stale flags as one response model.
2. **`sessionStorage` holds the session ID and nothing else.** No resume text, JD text, facts,
   suggestions, or contact details are ever written to browser storage — this keeps NFR-101
   ("in memory only") and NFR-105 (no saved history) intact, since `sessionStorage` is
   per-tab and cleared when the tab closes. The ID is the capability token already accepted as
   a documented risk under NFR-204.
3. **Expired-session UX is specified**: a 404 from any call renders "Your session ended" plus a
   "Start over" button that clears `sessionStorage` and POSTs a new session.
4. **A generation request locks edits and navigation**, with a client-side timeout that
   releases the lock and shows the uniform NFR-303 retry message so the user is never stuck.
5. **Regenerating suggestions resets every decision to `pending`**, which FR-412 already
   handles on export (pending lines export with their original text) and FR-808 surfaces as a
   non-blocking notice.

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

[Answer]: **A**, with error registration and a fail-loud default.

**Team's reason (2026-12-16)**: "A, with an addition. Tests must also be able to register an
LLMError, so every unit can test the failure path. Raise a clear error if nothing is
registered."

Recorded consequences: `FakeLLMClient.register(schema, obj_or_error)` accepts either a Pydantic
instance or an `LLMError` instance (or subclass); a registered error is **raised** by
`structured()` instead of returned, so every unit can exercise the US-FOUNDATION-04 failure
path without monkeypatching. Calling `structured()` with no registration for the requested
schema raises a clear, test-readable error naming the schema — never a silent `None`, which
would make a broken test look green.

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

[Answer]: **A** — `app/llm/prompts/` is a Foundation-owned package, one module per slice.

**Team's reason (2026-12-16)**: "A. The XML-wrapping helper stays in Foundation."

Recorded consequences: Foundation creates the package and one empty module per slice; each
slice owner edits only their own module, satisfying `unit-of-work.md`'s no-shared-files rule.
The NFR-206 XML-wrapping helper is **Foundation-owned and the only sanctioned way** to embed
resume, JD, or writing-sample text in a prompt, so the prompt-injection rule is enforced in one
place rather than re-implemented five times.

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

[Answer]: **A**, with three corrections to the option text.

**Team's reason (2026-12-16)**: "A, but LLMError must return 502, as services.md already says,
not 503. Use a name other than ValidationError to avoid confusion with Pydantic. FastAPI's own
request validation errors must use the same error envelope."

Recorded consequences:

1. **`LLMError` maps to 502**, not 503. Option A above said 503 — that was an error in the
   plan, contradicting both `services.md` and `technical-environment.md` §9's reference
   endpoint, which already use 502. The team's correction stands.
2. **The 422 exception is renamed** so it cannot be confused with
   `pydantic.ValidationError` — the design will use `InvalidInputError`
   (final name fixed in `business-rules.md`).
3. **FastAPI's own `RequestValidationError` is remapped** to the same
   `{"error": {"code", "message"}}` envelope via an exception handler, so a malformed request
   body never returns FastAPI's default `{"detail": [...]}` shape. This also serves NFR-209,
   since FastAPI's default body echoes internal field paths.
4. The rest of option A holds: `StorywellError` base, `SessionNotFound` → 404,
   `StaleResultError` → 409 (Question 7), `SCREAMING_SNAKE` code vocabulary, one global
   handler.

---

## How to answer — **CLOSED 2026-12-16**

All questions were answered on 2026-12-16; the team's complete raw input is logged in
`audit.md`. Answer letters as recorded: **Q1 = A**, **Q2 = reinstated**, **Q3 = withdrawn**,
**Q4 = A** (modified), **Q5 = D**, **Q6 = A** (extended), **Q7 = A** (extended),
**Q8 = A** (extended), **Q9 = A** (extended), **Q10 = A** (extended), **Q11 = A**,
**Q12 = A** (corrected).

---

## Step 4: Answer validation and residual blockers (2026-12-16)

Per Step 5 of `functional-design.md`, the answers were checked for vagueness, for conflict with
one another, and for conflict with the approved documents.

### Departures from `technical-environment.md` §9, now authorized

`technical-environment.md` §9 is labelled "Example Code Patterns" and the binding requirement is
`requirements.md` FR-421. Two of its reference functions are superseded by the answers:

| §9 reference code | Superseded by | Why |
|---|---|---|
| `find_unsupported_numbers` — `n not in source_text` | Q5 = D | Substring matching lets `5` be "supported" by `15%`, and the `\d+(?:[.,]\d+)?%?` pattern cannot see "percent", `$`, or word numbers. The team named these cases explicitly. |
| `find_verb_inflation` — one surface form per lemma | Q4 modification 3 | `led` is in the map but `lead`, `leads` and `leading` are not, so an inflected inflation would pass unflagged. |

`VERB_LEVEL` itself is **not** superseded — Q4 pins the design to §9's levels verbatim,
including `managed` at level 3.

### Known limitation accepted, not blocking

Q4 keeps §9's map as-is, so verbs absent from it stay untiered and never flag: `coordinated`,
`drove`, `founded`, `orchestrated`, `headed`, `oversaw`, `established`. `spearheaded` and
`directed` are covered; those seven are not. The map is implemented as data in one place, so
adding lemmas later is a one-line change requiring no interface change. Raised here rather than
asked as a question because the team's instruction was explicit ("keep the verb levels already
in technical-environment.md §9").

### Gaps the team raised — assessment

| # | Gap | Assessment | Blocking? |
|---|---|---|---|
| 1 | FR-705 and FR-803 need the user's name and contact details; no model stores them | **Confirmed.** `ResumeItem.section` has no contact value and no other model carries it. FR-705 says the details come "from the resume", so a parser path is needed too. | **Yes** — see clarification questions 1 and 2 |
| 2 | `match_requirements()` takes `jd_text` but not the user-edited requirement list | **Confirmed, and it does conflict with FR-211/FR-212.** `apply_requirement_edits()` returns `list[str]`, but `match_requirements(llm, items, facts, jd_text)` would re-derive requirements from the JD and silently discard the user's edits. | No — signature fix, no requirement changes |
| 3 | `generate_suggestions()` receives no confirmed facts; return type has no withheld count | **Confirmed, twice over.** Facts are omitted although FR-330/FR-332 add fact IDs to `source_ids` and `verify_suggestion`'s `known` map includes fact text, so FR-320 answers could never be cited as sources. Separately, the signature returns `list[Suggestion]` while its own docstring promises "the withheld count plus the remaining" — the document contradicts itself, and FR-430 requires the count. | No — signature fix, no requirement changes |

Gaps 2 and 3 are corrections to `component-methods.md`, authorized by the team's instruction to
include them in the design. Recorded signatures:

```python
async def match_requirements(
    llm: LLMClient, items: list[ResumeItem], facts: list[ConfirmedFact],
    requirements: list[str], jd_text: str
) -> list[RequirementMatch]: ...
    # requirements is the user-edited list (FR-211) and is authoritative; jd_text is retained
    # only as context for emphasis ordering (FR-310) and must not be re-extracted from.

async def generate_suggestions(
    llm: LLMClient, items: list[ResumeItem], matches: list[RequirementMatch],
    facts: list[ConfirmedFact], style: StyleChoice, writing_sample: str | None
) -> SuggestionBatch: ...
    # SuggestionBatch(suggestions: list[Suggestion], withheld_count: int) — FR-430.
```

### Blocking items

Two matters cannot be resolved without the team and are in
`foundation-functional-design-clarification-questions.md`. The design artifacts (Steps F to J)
are **not** written until they are answered, per Step 5 of `functional-design.md`.
