# Unit 3 — Suggestions & Verification: Code Generation summary

**Unit**: 3 (Suggestions & Verification) · **Stage**: Construction → Code Generation (Part 2), Steps 0–12
**Completed**: 2026-12-16 · **Approved 2026-12-16T23:14:44Z with 5 changes** (§5)
**Owns**: FR-401, FR-410 to FR-413, FR-420 to FR-424, FR-430 to FR-432, FR-440, FR-441,
FR-330 to FR-334 · wizard step 7 · invariants SI-1 to SI-14
**Out of scope (scope cut)**: writing style (US-SUGGEST-08, FR-601 to FR-604)

---

## 1. Measured results

### Tests

| Gate | Result |
|---|---|
| Backend `pytest` | **1,006 pass**, 4 deselected (opt-in eval tests); 999 before the §5 changes |
| Frontend `vitest` | **207 pass**; 206 before the §5 changes |
| `ruff check` / `ruff format --check` | clean |
| `mypy` (`packages = ["app"]`) | clean, 43 source files |
| `tsc --noEmit` | clean |
| `eslint --max-warnings 0` | clean |
| `npm run build` | clean, 258.5 kB JS / 10.6 kB CSS |

Unit 3 added **143 backend tests** (856 after the scope cut → 999) and **23 frontend
tests** (183 → 206).

Each load-bearing rule was mutation-checked: the code was broken on purpose and at least
one test had to fail. Caught every time: `group` given a default; tool list switched
off (7 fails); sentence-start check switched off (3 fails); source scope S5b off; `group`
set to a constant; old IDs not retired; E4 compared exactly instead of `same_text`; A1
off; the fact's question counted as a source; confirm re-checking every suggestion;
Accept enabled on a flagged card; and, against the live API, generation returning
nothing (Step 10).

### Real API check — three runs (Step 10)

`backend/.venv/bin/pytest -m eval -s -k suggestions`. The resume is parsed and matched
once, then one made-up fact is added: *"For the Transit Delay Tracker I stored the raw
arrival records in an AWS S3 bucket and loaded them from there."* Generation then ran
three times on the same state. The table is the final run of the test; an earlier
full run gave 8.1 / 5.9 / 5.2 s and 2 / 2 / 1 suggestions, the same pattern.

| Run | Time | Suggestions | jd | wording | Withheld | Flags |
|---|---|---|---|---|---|---|
| 1 | 6.1 s | 2 | 2 | 0 | 0 | none |
| 2 | 6.5 s | 2 | 2 | 0 | 0 | none |
| 3 | 4.5 s | 1 | 1 | 0 | 0 | none |

All within NFR-404's 120 s. SI-1 to SI-5 and SI-13 held on every run.

**Run 1, every bullet:**

| Bullet | Original | Rewrite | Group | Sources | Flags |
|---|---|---|---|---|---|
| `edu1.b1` | Relevant Coursework: Database Systems, Machine Learning, Statistics | no suggestion | | | |
| `exp1.b1` | Built a Python pipeline that reconciled 18 months of appointment records across three scheduling systems, cutting the monthly reporting run from six hours to 25 minutes | no suggestion | | | |
| `exp1.b2` | Wrote a SQL dashboard used weekly by 12 clinic managers to track no-show rates | no suggestion | | | |
| `exp1.b3` | Presented findings on appointment gaps to a committee of 9 staff | no suggestion | | | |
| `exp2.b1` | Cleaned and merged survey responses from 3,400 households for a housing study | no suggestion | | | |
| `exp2.b2` | Co-authored a methods appendix cited in the lab's 2026 county report | no suggestion | | | |
| `prj1.b1` | Collected 40,000 bus arrival records over four months and published a public dashboard that flagged the three least reliable routes in Tompkins County | Collected 40,000 bus arrival records over four months, stored the raw data in an AWS S3 bucket, and published a public dashboard that flagged the three least reliable routes in Tompkins County | jd | `prj1.b1`, `fact1` | none |
| `skl1` | Python, SQL, R, Tableau, pandas, scikit-learn, Git | Python, SQL, R, Tableau, pandas, scikit-learn, Git, AWS S3 | jd | `skl1`, `fact1` | none |

Reasons given: *"Adds your confirmed S3 use, which speaks to the AWS requirement the
resume currently does not cover."* and *"Lists the S3 experience you confirmed so the
AWS requirement is visible in your skills."*

**What this shows.** The model is cautious: across six real runs it rewrote only the
lines the confirmed fact belongs to, put the fact in the right entry (the transit
project, not the clinic job), and never proposed a wording-only rewrite. It invented
nothing, so no flags appeared. Whether "no wording suggestions at all" is the right
level of caution is a quality call for the team. Run 3 also cited the project heading
`prj1.h` as a source, which is allowed (same entry).

**Not NFR-505.** One pair run three times is a smoke check; the 8–10 pair review
stays with Build and Test.

### Walkthrough through the Vite proxy (Step 11)

`backend/tests/eval/walkthrough_suggestions.py`, real backend and real model, every
request through `http://127.0.0.1:5173/api`. The follow-up answer for AWS is vague on
purpose ("Amazon cloud storage"), so a rewrite that says "AWS" is a genuine
`unsupported_term:AWS` flag. Four runs were made; the model flagged in runs 1 and 4
(`unsupported_term:AWS`) and run 2 (`verb_inflation:built`, "Wrote a SQL dashboard"
→ "Built a SQL-backed dashboard"), and flagged nothing in run 3.

Every check below passed in at least one run, with the exact message asserted:

- gate closed before generation; generate before matching → 409 "Please check your requirements first."
- gate open after generation; every status `pending`
- accept a clean suggestion; confirm on an unflagged one → 422 "This suggestion has no warning to confirm."
- accept a flagged one → 422 "Please edit this suggestion before accepting it."
- save flagged text unchanged → 422 "Please change the flagged part, or reject this suggestion."
- empty edit → 422 "Please type your version of this line."; empty confirm → 422 "Please tell us what makes this true."
- confirm "yes" → flag stays, a fact is added as a source, status stays `pending`
- confirm with the real detail → flag clears; accept then succeeds
- edit → text replaced, status `edited`, no flags
- change a decision accepted → rejected → accepted
- regenerate → only new IDs, all `pending`; old ID → 422 "That suggestion no longer exists. Please reload."
- re-matching → suggestions stale; decide → 409 "Please regenerate suggestions first."

**What did not work:**

1. *(Resolved by §5 change 4.)* **Edit over 1,000 characters** returns the generic 422 "That request could not be
   processed. Please check the values and try again.", not E3's "Please keep this line
   under 1,000 characters." Same for a confirm answer over 1,000 (C2). Cause: the design
   specifies both a Pydantic `max_length=1_000` on the raw body (domain-entities.md §4)
   and the friendly message for stripped text over 1,000 (business-rules.md E3, C2). The
   model cap rejects first, so the friendly message cannot be reached. The code follows
   both documents literally. In the browser the textareas have `maxLength` 1,000, so a
   user cannot type past it. **Left for the team**: raise the model cap (e.g. to a safety
   bound well above 1,000) so the service message is reached, or drop the message from
   E3/C2.
2. **Not reached in every run**: the flagged checks need the model to invent something,
   which it did in 3 of 4 runs; "accept a clean suggestion" was not reachable in run 4
   because both generations held only a flagged suggestion. These are limits of a live
   model, not failures of the code, and the script prints NOT REACHED rather than pass.
3. Run 2's script sent an AWS detail to a verb flag; the script was fixed to match the
   detail to the flag kind. Not a product issue.

No browser driver was used; the team clicks through the screen. The screen itself is
covered by 16 RTL tests in `frontend/src/components/unit3.test.tsx`.

---

## 2. Files

**New (backend)**: `app/verification/terms.py`, `app/services/suggestions.py`,
`app/api/suggestions.py`; tests `tests/unit/test_terms.py`, `test_suggestions_prompt.py`,
`test_suggestions_service.py`, `test_suggestion_decisions.py`, `test_suggestion_confirm.py`,
`test_unit3_foundation_changes.py`, `suggestion_fixtures.py`, `tests/api/test_suggestions.py`,
`tests/eval/test_suggestions_smoke.py`, `tests/eval/walkthrough_suggestions.py`

**Modified (backend)**: `app/models/suggestions.py`, `models/api.py`, `models/__init__.py`,
`store.py`, `log.py`, `verification/suggestions.py`, `verification/__init__.py`,
`llm/prompts/suggestions.py`, `api/facts.py`, `main.py`; tests `test_models.py`,
`test_shared.py`, `test_store.py`, `test_verification_matching.py`,
`test_design_contract.py`, `tests/api/test_requirements.py`

**New (frontend)**: `components/SuggestionsReview.tsx`, `SuggestionCard.tsx` (+ CSS
modules), `suggestionText.ts`, `unit3.test.tsx`, `api/unit3.test.ts`

**Modified (frontend)**: `api/types.ts`, `api/client.ts`, `api/unit2.test.ts`,
`state/reducer.ts`, `reducer.test.ts`, `WizardShell.tsx`, `WizardShell.test.tsx`,
`ResumeUpload.test.tsx`, `test/session.ts`

---

## 3. Defects found while building

1. **Gate output piped through `tail`** hid ruff's exit code twice (Step 1, Step 10), so a
   lint failure was committed; fixed in follow-up commits (`bc27be7`, `66382cb`, `e4ba3a4`).
   The gate is now run with its own exit code checked.
2. **Hypothesis does not await async test bodies**: an early property "passed" without
   running; rewritten synchronous with `asyncio.run`.
3. **A mutation check reverted uncommitted work** (`git checkout` of a file); restored
   from backup. Mutations are now reverted from a scratch copy only.
4. **ESLint react-refresh warning** for exporting `flagText` from a component file;
   moved to `suggestionText.ts`.
5. **E3/C2 length message unreachable** (see §1, "What did not work" 1): a design
   inconsistency, not fixed, for the team.

---

## 4. Differences between the code and the Unit 3 design

1. **Prompt lines carry an `entry` column**: `id | entry | kind | section | text`; the
   design shows `id | kind | section | text`. The model needs the entry to obey the
   same-entry rule (correction 1); without it, the rule could only be enforced after
   the fact by S5b.
2. **Edit and confirm refusals** appear in the wizard's shared error banner, not inline
   under the card. The draft stays open until the server accepts the change.
3. **`flagText`, `FACT_NOTE`, `CONFIRM_HINT`** live in `components/suggestionText.ts`, not
   in the card component (lint rule above).
4. **`suggestions_generated`** is checked by its own test, not the contract's read-set
   table: it is derived from `is_generated("suggestions")`, not a `SessionState` field.
5. **`FactInput.suggestion_id`** has `max_length=100`, which the design did not state; it
   bounds an untrusted string (SECURITY-05).
6. **Two `POST /facts` tests** moved from `tests/api/test_requirements.py` to
   `tests/api/test_suggestions.py`, since the body is now Unit 3's.
7. **`generate_suggestions(llm, ...)`** types `llm` as `SupportsStructured` (the protocol
   `LLMClient` and `FakeLLMClient` both satisfy) rather than `LLMClient`; names, order and
   async-ness match component-methods.md, which the contract test now asserts.

---

## 5. Changes made at approval (2026-12-16T23:14:44Z)

1. **Prompt less cautious** (`app/llm/prompts/suggestions.py`, business-logic-model.md §2.2).
   Evidence bullets get a rewrite that makes the link to the requirement clearer (reorder,
   shorten, plainer words) unless already clear; vague, wordy or weak-opening bullets
   ("Responsible for", "Helped with", "Worked on") are rewritten too. Truth rules unchanged;
   checks unchanged. Test: `test_system_prompt_asks_for_rewrites_of_evidence_and_weak_bullets`.
2. **"write" at level 2** (write, writes, writing, wrote, written) in `verification/verbs.py`,
   technical-environment.md §9 and Foundation business-rules.md's verb table. Tests: every form
   is level 2; "Wrote" → "Built" not flagged; "Wrote" → "Led" still flagged. Mutation (entry
   removed) → 6 fails.
3. **Sources open by default** (`<details open>`, PR-1.5); frontend-components.md updated.
   Test asserts the `open` attribute; removing it fails the test.
4. **E3/C2 "under 1,000 characters" messages removed** from business-rules.md and the service.
   The request models' `max_length=1_000` and the textareas' `maxLength` remain the limit. New
   API test: an over-long edit is a 422 and leaves the suggestion unchanged.
5. **Second fictional resume** `tests/eval/sample_resume_weak.py` (weak student-style bullets,
   no fact). The smoke test now runs both resumes, 3 generations each.

### Real API after the changes — 3 runs on each resume

| Resume | Run | Time | Suggestions | jd | wording | Withheld | Flags |
|---|---|---|---|---|---|---|---|
| sample (8 bullets, 1 fact) | 1 | 8.5 s | 2 | 2 | 0 | 0 | `verb_inflation:built` |
| sample | 2 | 10.0 s | 3 | 3 | 0 | 0 | `verb_inflation:built` |
| sample | 3 | 10.5 s | 3 | 3 | 0 | 0 | `verb_inflation:built` |
| weak (10 bullets, no fact) | 1 | 13.9 s | 7 | 4 | 3 | 0 | `verb_inflation:build` |
| weak | 2 | 14.4 s | 7 | 4 | 3 | 0 | none |
| weak | 3 | 14.3 s | 7 | 4 | 3 | 0 | none |

Before the change the sample resume got 1–2 suggestions. SI-1 to SI-5 and SI-13 held on all six
runs; all well within 120 s.

**Sample resume, run 1** (6 bullets unchanged: edu1.b1, exp1.b1, exp1.b2, exp1.b3, exp2.b1,
exp2.b2 — no suggestion; in runs 2 and 3 exp1.b2 was also rewritten, e.g. "Wrote the SQL behind
a dashboard that 12 clinic managers used weekly to track no-show rates", unflagged):

| Bullet | Original | Rewrite | Flags |
|---|---|---|---|
| prj1.b1 | Collected 40,000 bus arrival records over four months and published a public dashboard that flagged the three least reliable routes in Tompkins County | Published a public dashboard that flagged the three least reliable bus routes in Tompkins County, built from 40,000 arrival records collected over four months and stored in AWS S3 | `verb_inflation:built` |
| skl1 | Python, SQL, R, Tableau, pandas, scikit-learn, Git | Python, SQL, R, Tableau, pandas, scikit-learn, Git, AWS S3 | none |

**Weak resume, run 1:**

| Bullet | Original | Rewrite | Group | Flags |
|---|---|---|---|---|
| edu1.b1 | GPA 3.6 | no suggestion | | |
| exp1.b1 | Responsible for helping with various data tasks for the office | Helped with data tasks for the Admissions Office | wording | none |
| exp1.b2 | Helped with SQL queries to pull applicant numbers for weekly reports | Helped with SQL queries that pulled weekly applicant numbers for admissions reports | jd | none |
| exp1.b3 | Worked on an Excel dashboard that the office used to see how many applications came in each week | Helped build an Excel dashboard the Admissions Office used to track weekly applications | jd | `verb_inflation:build` |
| exp1.b4 | Did presentations of the weekly numbers at team meetings | Presented weekly application numbers at team meetings | jd | none |
| exp2.b1 | Was in charge of entering sales data into spreadsheets and also checking it for mistakes | Entered sales data into spreadsheets and checked it for errors | wording | none |
| exp2.b2 | Used Python a little bit to clean up some of the sales files so they were easier to use | Used basic Python to clean up sales files so they were easier to use | jd | none |
| oth1.b1 | Member of the club and went to most of the weekly meetings | Attended most weekly club meetings | wording | none |
| oth1.b2 | Helped organize a workshop on Python basics for about 30 students | no suggestion | | |
| skl1 | Python, SQL, Excel, Tableau | no suggestion | | |

**What the flags show.** Both are the verb check working as specified: the sources' verbs
("collected", "published", "worked on") carry no level, so the floor of 1 applies and "built" /
"build" (level 2) are flagged. In "built from 40,000 records" the word is a participle, not a
claim of building; in "Helped build" the model kept "helped" but the check reads "build". The
user resolves both by confirming or editing. Whether to treat these as acceptable is a team call;
the checks were deliberately not changed (change 1 said prompt, not checks).

**Noted, not changed**: Unit 2's follow-up answer rule A6 (jd-matching business-rules.md) has the
same unreachable "Please keep your answer under 1,000 characters." message behind
`AnswerInput.answer`'s `max_length=1_000`. Change 4 covered E3 and C2 only.
