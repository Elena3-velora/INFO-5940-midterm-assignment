# Unit 2 — JD & Matching: Code Generation summary

**Unit**: 2 (JD & Matching) · **Build order**: 3rd, after Foundation and Resume Pipeline
**Stage**: Construction → Code Generation (Part 2), Steps 0–17
**Completed**: 2026-12-16
**Owns**: FR-201, FR-210 to FR-212, FR-220 to FR-224, FR-301, FR-310 to FR-312,
FR-320, FR-321, FR-330 · wizard steps 3–6 · invariants MI-1 to MI-13

---

## 1. Measured results

### Tests

| Gate | Result |
|---|---|
| Backend `pytest` | **870 pass**, 2 deselected (the two opt-in eval tests) |
| Frontend `vitest` | **183 pass** across 8 files (178 at Step 17, +5 from the approval fixes, §3.8–3.9) |
| `ruff check` | clean |
| `ruff format --check` | clean, 83 files |
| `mypy` (`packages = ["app"]`) | clean, 40 source files |
| `tsc --noEmit` | clean |
| `eslint` | clean |
| `npm run build` | clean, 252 kB JS / 8.6 kB CSS |

Unit 2 added **160 backend tests** (696 → 870, including the Unit 5 heading work
landing in the same session) and **52 frontend tests** (131 → 183, of which 5 came with
the two fixes required at unit approval).

### Real API check — three runs (Step 17)

`uv run pytest -m eval -s -k matching`. Six runs in total were made: three before
`dropped_evidence` was added to the output and three after. **All six agreed on
every count**, which is the main thing this check establishes.

| Run | Requirements | found | needs_conf. | not_found | Questions | Defaulted (Q5) | Dropped (M3) | extract / match / questions |
|---|---|---|---|---|---|---|---|---|
| 1 | 7 | 3 | 2 | 2 | 4 | 0 | 0 | 3,272 / 4,869 / 3,928 ms |
| 2 | 7 | 3 | 2 | 2 | 4 | 0 | 0 | 3,510 / 4,584 / 2,924 ms |
| 3 | 7 | 3 | 2 | 2 | 4 | 0 | 0 | 1,741 / 5,026 / 3,000 ms |

Total per run: 12.1 s, 11.0 s, 9.8 s — all three flows together, well inside
NFR-404's 120 s per call.

**Run 1's actual output**, verbatim from the model:

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Comfort with SQL for data work, including writing and tuning queries | `needs_confirmation` | `exp1.b2`, `skl1`, `edu1.b1` |
| 2 | Comfort with Python for data work, including scheduled data pipelines | `found` | `exp1.b1`, `skl1` |
| 3 | Experience building dashboards for a non-technical audience | `found` | `exp1.b2`, `prj1.b1` |
| 4 | Confidence presenting results to senior stakeholders, including directors | `needs_confirmation` | `exp1.b3` |
| 5 | Exposure to AWS, particularly S3 and Redshift | `not_found` | — |
| 6 | Familiarity with Docker for reproducible analysis environments | `not_found` | — |
| 7 | Degree in a quantitative or information field, or equivalent experience | `found` | `edu1.h` |

Run 1's four questions, also verbatim:

1. *Comfort with SQL…* → "Have you written or tuned SQL queries as part of your data work…"
2. *Confidence presenting…* → "Have you presented results to senior stakeholders such as directors…"
3. *Exposure to AWS…* → "Have you worked with AWS services such as S3 or Redshift, and…"
4. *Familiarity with Docker…* → "Have you used Docker to set up reproducible analysis environments…"

Three observations worth recording:

- **AWS and Docker were `not_found` in all six runs.** Neither word appears
  anywhere in `sample_resume.py`, so this is the result the JD was built to
  produce, and it is what makes the check able to fail at all.
- **SQL came back `needs_confirmation`, not `found`,** every time. The resume
  says "Wrote a SQL dashboard"; the JD asks for *writing and tuning queries
  against a data warehouse*. The model treated the evidence as real but partial,
  which is the correct reading and exactly the distinction FR-222 draws between
  "Evidence" and "Partial evidence". This was not designed into the JD and is the
  most useful thing the three runs showed.
- **Q5 defaulted nothing in any run,** so the model returned a usable question
  for every gap. Q5 is still load-bearing — it is the only thing standing between
  a missing question and a requirement the user is never asked about — but it did
  not have to act here.

### What makes the eval able to fail

Every invariant assertion in `test_matching_smoke.py` is satisfied *vacuously* by
a model that marks all seven requirements `found` and asks nothing: no gaps means
no questions, so MI-10 and MI-5 hold trivially. The load-bearing line is

```python
assert gaps, "no gap found, though the JD asks for AWS and Docker..."
assert questions, "there are gaps but no question was generated (MI-10)"
```

**Mutation-checked against the live API**: emptying `GAP_STATUSES` so no
requirement can ever be a gap fails the test on run 1, with that message. The
logs confirm the flow took the no-call path (`skipped_call=1`) while matching
itself still returned `found=3 needs_confirmation=2 not_found=2` — so it is the
gap assertion catching this, not the status counts. This closes the same trap
that let the Unit 5 eval pass on a 401 (Unit 5 defect 3.11).

---

## 2. Step 16 — the walkthrough

`backend/tests/eval/walkthrough.py`, run against a live `uvicorn` on
`127.0.0.1:8000` with a live `vite` on `5173`: **56 checks, 56 passed**.

**Honest scope limit, stated plainly.** This drove the *server* half through its
real routes, with real LLM calls and real validation. It did **not** click the
screens: no browser driver is installed in this environment, and adding
Playwright was outside the unit's scope. The four screens are covered instead by
the 35 React Testing Library tests in `frontend/src/components/unit2.test.tsx`
(40 since the approval fixes),
which assert the exact request each control sends; the walkthrough then proves the
routes accept those requests and that the state survives a real round trip. What
remains unverified by either is the visual rendering in a real browser — the dev
server serves the page and the production build is clean, but nobody looked at it.
That belongs in Build and Test.

What the walkthrough exercised, in order:

| Step | Checked |
|---|---|
| 1 | Resume pasted → 12 items, 4 entries, `grouping_failed: false` |
| 2 | JD → 7 requirements; a 15,001-character JD refused with J2's own message |
| 3 | **Two deletes in one batch** removed requirements 1 and 2, not 1 and 3 (R9); one edit; one add landing last; a duplicate add refused with R8's own message; the refused batch changed nothing |
| 4 | Matching from the button; MI-1, MI-2, MI-3, MI-4 and MI-7 all held on real output |
| 5 | Questions from the button; MI-5, MI-6 and MI-10 held |
| 6 | Answer / no / skip; exactly one fact, stored verbatim, carrying its requirement; **the match status did not change** (decision 5); re-answering refused (A2); a 1,001-character answer refused |
| 7 | Returning to step 5: the fact is still findable by requirement text, which is how the screen looks it up |
| 8 | **Re-run**: questions cleared, facts survived, and the answered requirement was **not asked again** (correction 2) — 3 questions instead of 4 |
| 9 | A new JD cleared matches and questions and kept the fact (decision 6) |

**NFR-103, checked on the real log**: 74 lines, **zero** occurrences of any
resume or JD content (`Jordan`, `Alvarez`, `Cornell`, `Lakeside`, `Redshift`,
`clinic`, the email, the phone) and **zero** occurrences of key material.
**NFR-202**: `Origin: http://localhost:5173` gets the allow header;
`Origin: http://evil.example` gets none.

---

## 3. Defects found and fixed

### 3.1 Four Foundation tests broke on safe additions (Step 0)

Three were over-tight and one was right:

- `test_no_tag_exists_for_contact_details` asserted `set(SIZE_LIMITS) == set(TAGS)`,
  so any new tag failed it — **and it would have passed if someone renamed a
  contact tag to keep the count**. It now asserts no tag name *is* a contact
  field, which is the thing NFR-106 actually forbids.
- `test_the_documented_caps_are_the_fr_113_values` asserted dict equality. Split
  into pinning the three FR-113 numbers plus a new
  `test_every_tag_has_a_cap_and_a_message`.
- `test_design_contract.py` caught `create_confirmed_fact`'s new parameter, which
  is **exactly what it exists for**. Updated with a dated comment.

### 3.2 Two new cap messages omitted their own limit (Step 0)

Foundation's NFR-804 contract is that every size message states its own limit.
My `requirements` and `confirmed_facts` messages did not. Caught by the new
`test_every_tag_has_a_cap_and_a_message`, fixed to name 8,000 and 25,000.

### 3.3 `test_no_parameter_accepts_free_text` broke on `counts` — widened, not loosened

This guard asserts no `log_event` parameter can carry user content, and adding
`counts: Mapping[str, int] | None` broke its exact-type-hint equality. It is a
*correct* security guard, so it was widened deliberately: every parameter must be
`int | None`, `Mapping[str, int] | None`, or one of the two named ID fields.
**Mutation-checked**: adding `note: str | None` to `log_event` still fails it.

### 3.4 `retire_ids` called with a set instead of varargs (Step 5)

`retire_ids(*ids: str)` takes varargs. `retire_ids({...})` type-checked as a
single positional and would have retired nothing. Caught by mypy.

### 3.5 A test fixture built a `ResumeItem` with no `entry_id` (Step 4)

My own fixture, caught by Foundation's RI-1 validator — the validator doing its
job on the first thing that got it wrong, which happened to be a test.

### 3.6 Three gate tests asserted steps 3–5 were ungated (Step 14)

True when written, deliberately false now. `it.each([3,4,5,6,7,8])` narrowed to
`[7, 8]`; `Object.keys(STEP_GATES)` updated from `['1','2']` to `['1'..'6']`;
WizardShell's "no gate entry" case moved from step 5 to step 7. Not a code
defect — a test that correctly described the old contract and had to be told the
new one.

### 3.7 My walkthrough script passed a check for the wrong reason (Step 16)

The first version sent the edit batch as `{"edits": [...]}` while the route takes
a bare list. FastAPI refused it with a generic 422 — and my check
`status == 422` **passed**, reporting R8's duplicate rejection as working while
never reaching R8 at all. Found only because the printed message was the generic
fallback rather than "You already have that requirement."

The frontend was checked immediately and sends a bare array, matching the route,
so there was no integration defect — but neither side's unit tests could have
told me that, because each asserts its own shape against itself. The script now
asserts the **message**, not just the status.

### 3.8 Step 4 kept its pre-save batch after a successful save — DATA LOSS (found by the team at approval)

Found by the team clicking through step 4 in a real browser: the gap §2 and §6.3
named. `RequirementListReview` seeded `drafts` with `useState(original)`, which
seeds **once**. After a successful save the server returned the new list, but
`drafts`, `deleted` and `added` kept their pre-save values. The screen went on
rendering the deleted rows, `dirty` stayed true so Save stayed enabled, and a
second click re-sent `[delete 0, delete 1]` against the **shorter** list, deleting
two more requirements the user never selected. R9 was correct on the server. The
screen was sending it indices into a list that no longer existed.

**Fix**: when `session.requirements` arrives as a new array, all three buffers
are reset from it during render, so Save is disabled again. A new identity
arrives exactly on a successful save, because `onMutate` dispatches
`session-loaded` only on success. A failed save keeps the same object, so the
edits survive for Retry. Design: `frontend-components.md` → Step 4.

**Why 35 tests missed it**: every step 4 test rendered once and clicked once.
None re-rendered with the server's answer, so none could see what happened on
the second save. **Three tests added**, two of which failed before the fix:
the re-render shows the server's list with Save disabled; a second click sends
nothing (before the fix: `onSave` called **2** times); a failed save keeps the
edits and re-sends them. The third passed before the fix. It guards against a
fix that resets too often.

### 3.9 The step 6 footer counted "No" as skipped (found by the team at approval)

`skipped` counted `state === 'skipped' || state === 'no'`, which reported a
deliberate answer as one the user never gave. Decision 4 keeps them as separate
states because Unit 3 acts on "no". The footer now shows three counts:
*"1 of 4 answered · 1 no · 1 skipped"*, leaving out any that are zero. **Two
tests added**, mutation-checked: putting the old line back fails both.

### The pattern across 3.1, 3.2 and 3.7

All three are the same failure: **a check that cannot distinguish success from a
different kind of failure.** 3.1 counted instead of naming, 3.2 was caught only
because a *new* test named the property, and 3.7 read a status code that two
unrelated causes both produce. The standing practice this unit followed — assert
the contract, and mutate the code to prove the assertion fires — is what caught
each one, and 3.7 is the reminder that a status code is rarely the contract.

---

## 4. Requirements implemented

| FR | Where |
|---|---|
| FR-201, FR-210 | `services/matching.py::validate_jd_text`, `extract_requirements` |
| FR-211, FR-212 | `apply_requirement_edits` (R1–R9) |
| FR-220 to FR-224 | `match_requirements`, `apply_match_checks` (M1–M5), `RequirementChecklist.tsx` |
| FR-301, FR-310 | `services/follow_up.py::generate_follow_up_questions`, `apply_question_checks` (Q1–Q5) |
| FR-311, FR-312 | `FollowUpQuestions.tsx` — Continue is always enabled; step 6 has no gate |
| FR-320, FR-321 | `record_answer` (A1–A6) |
| FR-330 | `api/facts.py` — the Unit 1 gap, now closed |
| FR-902 | steps 3–6 wired into `WizardShell.tsx` |
| FR-903.2 | `mark_dependents_stale(changed="matches")` — only existing results are marked |

All 13 invariants MI-1 to MI-13 have at least one property test
(P-JD-1 to P-JD-17), and the six required tests from `business-rules.md` §4 exist
by name.

---

## 5. Extension compliance

| Extension | Status | Notes |
|---|---|---|
| Security Baseline | **Compliant** | SECURITY-05 caps: JD 15,000, requirement 300, answer 1,000, all enforced at the model *and* re-checked in the service. Requirements and facts go through `wrap_untrusted()` (correction 7). No new `print()`. No content in any log line, verified on the real log. `backend/.env` was never opened. |
| Resiliency Baseline | **Skipped — opted out** | The rules file was never loaded. Logged in audit.md at every stage. |
| Property-Based Testing | **Partial (PBT-02, 03, 07, 08, 09)** | 17 properties, one per invariant, per the standing rule. |

---

## 6. Known gaps

1. **A submitted answer cannot be changed** (correction 8, recorded as an
   accepted limitation). `record_answer` refuses a second answer to the same
   question (A2) and the screen hides the controls once settled. Changing one
   would mean retiring a `ConfirmedFact` that Unit 3 may already have used, which
   is a cross-unit decision, not Unit 2's.
2. **NFR-505 is unmet.** It wants 8–10 resume/JD pairs reviewed by hand. This
   unit ran *one* fictional pair, three times. The smoke check must not be
   recorded as satisfying NFR-505; that belongs to Build and Test.
3. **The screens were not clicked in a browser by this session.** See §2. The
   team's own click-through at approval found 3.8 and 3.9, which is that gap
   being real. Build and Test should still click through all four screens.
4. **Matching cannot be run for a single requirement.** Editing one requirement
   re-matches all of them, costing a full call. Acceptable at this size (≤20
   requirements, ~5 s) and not worth the partial-state complexity.

---

## 7. Deviations from the approved design

The four declared in the plan, all still accurate:

1. `record_answer` is **synchronous**, not `async` as `component-methods.md` has
   it. It makes no LLM call and no I/O; `async` would be decoration.
2. `app/models/jd.py` is a **new file** for the `Proposed*` models (the team's
   instruction), rather than putting them in `models/matching.py`.
3. `drop_unsupported_matches()` was **deleted**, not implemented — the team's
   instruction, recorded in `business-rules.md` §5. M4 now resolves the same
   safety property by labelling an evidence-less `found` as `needs_confirmation`.
4. The edit batch is the request body as a **bare JSON array**, not wrapped in an
   object. Consistent with Unit 5's `PATCH /items`.

**One addition made during the stage** (team-approved, 2026-12-16): a successful
re-run of matching marks existing suggestions and the cover letter stale, since
they were built from the old matches. `ChangeKind` gained `"matches"` and only
results that exist are marked.

### Four further differences found by the final comparison

Found by comparing every function, route and screen against the design, and now
recorded in the documents rather than left to be rediscovered:

5. **`match_requirements()` returns `tuple[list[RequirementMatch], int]`**, where
   `component-methods.md` had `list[RequirementMatch]`. The int is M3's
   dropped-evidence count. Discarding it inside the function would leave the only
   record of a bad run as the *absence* of evidence on a match, which is
   indistinguishable from a resume that genuinely has none. No other unit calls
   this function. Recorded in `component-methods.md` with a dated note.
6. **`generate_follow_up_questions()` takes the session**, not a match list, as
   decision 3 (store on the session) and correction 2 (don't re-ask a confirmed
   requirement, which needs `session.facts`) both require. The `llm` parameter is
   keyword-only because correction 3 makes the call conditional. Recorded.
7. **`record_answer()` takes `question_id: str` and `answer: AnswerInput`**,
   where the contract had a `FollowUpQuestion` and `str | None`. Decision 4 has
   three outcomes, and `None` cannot distinguish "no" from "skipped"; taking the
   ID rather than the caller's copy is what lets MI-9 reject a retired ID from a
   stale tab. Recorded, together with the already-declared sync/async deviation.
8. **The four screens take `session: SessionStateResponse`**, where
   `frontend-components.md` lists individual props (`jdText`, `requirements`,
   `questions`). The shell stores exactly one `SessionStateResponse` — the team's
   Unit 5 addition 1 — so passing it through avoids destructuring at every call
   site, and three of the four screens need several fields anyway
   (`RequirementChecklist` reads `matches`, `facts` and `resume_items` together).
   The design's prop *names* are a sketch of what each screen reads; the reads
   themselves are unchanged. Not recorded as a document change, because the
   component contract is internal to this unit.

`apply_requirement_edits()` calls `mark_dependents_stale()` unconditionally where
the contract says "if matching has already run". These are equivalent, not
different: the method intersects its targets with `_generated`, so a result that
was never produced is never marked (FR-903.2).

With those recorded, no undocumented difference remains between the code and the
Unit 2 design.
