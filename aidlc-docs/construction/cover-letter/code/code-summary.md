# Unit 4 — Cover Letter: Code Generation summary

**Unit**: 4 (Cover Letter) · **Stage**: Construction → Code Generation (Part 2), Steps 0–11
**Completed**: 2026-12-16 · **APPROVED 2026-12-17T00:09:44Z with 3 changes** (§5)
**Owns**: FR-701 to FR-708 · wizard step 8 · design choices D-1 to D-12 · follow-ups F1 to F8
**Not in this unit**: export rendering (Unit 6). The screen shows the letter exactly as
Unit 6 is to export it: greeting, paragraphs, closing, name.

---

## 1. Measured results

### Tests

| Gate | Result |
|---|---|
| Backend `pytest` | **1,120 pass**, 5 deselected (opt-in eval tests) |
| Frontend `vitest` | **227 pass** (207 before Unit 4) |
| `ruff check` / `ruff format --check` | clean |
| `mypy` (`packages = ["app"]`) | clean, 47 source files |
| `tsc --noEmit` | clean |
| `eslint --max-warnings 0` | clean |
| `npm run build` | clean, 264.65 kB JS / 12.49 kB CSS |

Unit 4 test files:

| File | Tests |
|---|---|
| `tests/unit/test_unit4_foundation_changes.py` | 20 |
| `tests/unit/test_letter_checks.py` | 22 |
| `tests/unit/test_cover_letter_prompt.py` | 8 |
| `tests/unit/test_cover_letter_service.py` | 21 (one Hypothesis property) |
| `tests/unit/test_cover_letter_edits.py` | 15 |
| `tests/api/test_cover_letter.py` | 15 |
| `tests/unit/test_design_contract.py` | +6 (5 signatures, 1 async check) |
| `frontend/src/components/unit4.test.tsx` | 12 |
| `frontend/src/api/unit4.test.ts` | 4 |
| `frontend/src/state/reducer.test.ts` | +4 step 8 gate tests, ungated-step test removed |
| `frontend/src/components/WizardShell.test.tsx` | +1 step 8 render-and-POST test; one test rewritten |

### Mutation checks

Each load-bearing rule was broken on purpose and at least one test had to fail. Caught
every time:

| Step | Rule broken |
|---|---|
| 0 | flagged-letter export reason off; `discard_generated` keeps the stale flag |
| 1 | format flags off; `\b` removed from the greeting pattern |
| 2 | company block always sent, even when nothing was typed |
| 3 | unknown source IDs kept; company/role not added as sources; old IDs not retired |
| 4 | E4 compared exactly instead of `same_text`; E2 (stale check) off; `discard_generated` off |
| 5 | DELETE does nothing |
| 6 | blank company/role sent as `""` instead of `null` |
| 7 | sources looked up in `resume_items` instead of `final_resume_items`; replace confirmation off |
| 8 | step 8 gate ignores flags |
| 9 (live) | every source ID removed: "at least one paragraph cites a source" fails |

### Defects found while building

1. Two Step 3 mutations survived at first. Dropping unknown IDs only lost the removed
   count, which no test read. And the company extras were never really tested, because
   "Lakeside" was not a JD term in the fixture. Fixed by adding a log-count test, setting
   the fixture JD to "Join Lakeside as a Data Analyst. We use AWS.", and testing the flags
   when no company is typed.
2. A test that asserted nothing (a "fact question" paragraph) was removed.
3. mypy rejected `next()` over a union type. Replaced with a lookup through the list of IDs.
4. Five screen-test failures, all in the tests:
   - `toHaveBeenCalledExactlyOnceWith` is not in this Vitest version;
   - the word count was 20, not 19;
   - a line query also picked up note `<p>` elements.

   Fixed with the `data-letter-text` marker and `toHaveBeenCalledOnce()`.

---

## 2. Real API check: three runs (Step 9)

`backend/.venv/bin/pytest -m eval -s -k cover_letter`, on the weak sample resume
(`tests/eval/sample_resume_weak.py`, fictional).

Setup, done once:
- the resume is parsed (14 items) and the contact name is set to "Priya Natarajan";
- matching gives 7 requirements;
- generation gives 7 suggestions, all 7 unflagged, and all 7 are accepted.

| Run | Company / role typed | Time | Paragraphs | Words | Unknown IDs removed | Flags |
|---|---|---|---|---|---|---|
| 1 | Lakeside Mutual Insurance / Data Analyst | 14,776 ms | 4 | 283 | 0 | para1 `verb_inflation:building`; para4 `unsupported_term:SQL`; para4 `unsupported_term:Python` |
| 2 | Lakeside Mutual Insurance / Data Analyst | 11,280 ms | 4 | 300 | 0 | para5 `verb_inflation:building`; para6 `unsupported_number:one`; para6 `verb_inflation:developing` |
| 3 | nothing typed | 15,742 ms | 4 | 289 | 0 | para9 `verb_inflation:writing`; para10 `verb_inflation:building` |

- Run 3 named no company: neither "Lakeside" nor "Mutual" appears (FR-703).
- Every run gave 4 paragraphs within the 250–350 word target.
- Every cited ID existed.
- No greeting, sign-off or placeholder was flagged in any run.

### Run 1, as it will be exported, with each paragraph's sources

> Dear Hiring Manager,
>
> I am a Data Analytics student at Lakeview State College, expecting to graduate in May
> 2027 with a 3.6 GPA. I am applying for the Data Analyst position at Lakeside Mutual
> Insurance. Over the past year I have worked with data as a student assistant in my
> college's Admissions Office and as a summer intern at a grocery co-op, and I would like
> to keep building on that work.
>
> I am drawn to this role because it centers on turning data into reports and dashboards
> that people outside a data team can use. I have done that kind of work on a small scale,
> and I want to learn how it is done in a larger organization, with more data and more
> people relying on the results.
>
> In the Admissions Office, I helped with SQL queries that pulled applicant numbers for the
> office's weekly reports. I also contributed to an Excel dashboard the office used to
> track weekly application counts. Each week I presented those applicant numbers at team
> meetings, which gave me regular practice explaining figures clearly to the people who
> used them. At Greenway Grocery Co-op, I entered sales data into spreadsheets, checked it
> for errors, and used Python for basic cleanup of sales files to make them easier to work
> with. Outside of work, I helped organize a Data Science Club workshop on Python basics
> for about 30 students. The tools I work with are Python, SQL, Excel and Tableau.
>
> I would welcome the chance to learn from your team and to grow my SQL and Python skills
> on real business data. Thank you for considering my application. I would be glad to
> talk more about how I could contribute.
>
> Sincerely,
>
> Priya Natarajan

Sources of each paragraph:

| Paragraph | Sources | Flags |
|---|---|---|
| para1 | `edu1.h` Lakeview State College, Syracuse, NY Bachelor of Science in Data Analytics, expected May 2027 · `edu1.b1` GPA 3.6 · `exp1.h` Student Assistant, Lakeview State College Admissions Office September 2025 - May 2026 · `exp2.h` Summer Intern, Greenway Grocery Co-op June 2025 - August 2025 | `verb_inflation:building` |
| para2 | `exp1.b3` Contributed to an Excel dashboard the Admissions Office used to track weekly application counts | none |
| para3 | `exp1.b2` Helped with SQL queries that pulled applicant numbers for the office's weekly reports · `exp1.b3` (as above) · `exp1.b4` Presented weekly applicant numbers at Admissions Office team meetings · `exp2.h` (as above) · `exp2.b1` Entered sales data into spreadsheets and checked it for errors · `exp2.b2` Used Python for basic cleanup of sales files to make them easier to work with · `oth1.h` Data Science Club, Lakeview State College · `oth1.b2` Helped organize a workshop on Python basics for about 30 students · `skl1` Python, SQL, Excel, Tableau | none |
| para4 | none cited | `unsupported_term:SQL`, `unsupported_term:Python` |

### What the runs show

- **Figurative verbs are flagged in every run.** "Keep building on that work",
  "developing" and "writing" sit at verb level 3 or above, and the cited sources have no
  verb at that level. The check is working as designed (FR-707), but the user has to edit
  each such paragraph.
- **A closing that cites no source gets its skills flagged.** SQL and Python are on the
  skills line (`skl1`), but para4 cites nothing, so the terms count as unsupported (L6).
- So **every letter in these runs needed at least one edit before Continue.** A prompt
  change could reduce this, for example "cite the line for any tool you mention, even in
  the closing; avoid figurative strong verbs". As in Unit 3, the checks stay as approved
  and the prompt change is left for the team to decide.

---

## 3. Walkthrough (Step 10)

`backend/tests/eval/walkthrough_cover_letter.py`, run from `backend/` against the running
backend and the Vite proxy (`http://127.0.0.1:5173/api`). It made real model calls. Each
check asserts the status code and the exact message. **24 of 24 checks passed.**

| # | Check | Result |
|---|---|---|
| 1 | Generate before matching | 409 "Please check your requirements first." |
| 2 | Generate before suggestions | 409 "Please review the suggestions first." |
| 3 | Company over 100 characters | 422 |
| 4 | Letter has the greeting, the closing and 3–4 paragraphs | pass (4 paragraphs; para1 flagged `verb_inflation:building`) |
| 5 | Company and role stored as typed | pass |
| 6 | Letter is current after generating | pass |
| 7 | `final_resume_items` carry the accepted text | pass (8 of 8 suggestions accepted) |
| 8 | Reload returns the same letter | pass |
| 9 | The flagged-letter export reason matches the flags | pass |
| 10 | Empty edit | 422 "Please type your version of this paragraph." |
| 11 | Edit over 1,000 characters | 422 |
| 12 | Flagged paragraph saved unchanged | 422 "Please change the flagged part, or regenerate the letter." |
| 13 | Edits clear flags and mark the paragraph edited | pass |
| 14 | Flagged export reason gone once every flag is edited | pass |
| 15 | An edit marks nothing stale | pass |
| 16 | Unflagged paragraph saved unchanged | allowed |
| 17 | Changing a suggestion decision makes the letter out of date | pass |
| 18 | Editing an out-of-date letter | 409 "Your letter is out of date. Please regenerate it first." |
| 19 | Regenerate gives only new IDs | para1–4 → para5–8 |
| 20 | Regenerated letter is current and has no company | pass |
| 21 | Old paragraph ID after regenerate | 422 "That paragraph no longer exists. Please reload." |
| 22 | Remove clears the letter and every letter export reason | pass (before: "Cover letter is out of date.", "Your cover letter has warnings to resolve."; after: none) |
| 23 | Removing again | no change |
| 24 | Editing after remove | 422 "That paragraph no longer exists. Please reload." |

**What did not work**: no check failed. Two things were not tested by script:
- **The browser screen.** No browser driver was used; the team clicks through step 8
  themselves.
- **The confirmations before replacing or removing an edited letter.** These happen in
  the browser only, so the API does not see them. Unit tests cover them (`unit4.test.tsx`).

---

## 4. Differences between the code and the design

None changes behaviour that an approved document specifies.

1. **`same_text` moved to `services/shared.py`.** The design calls it "Unit 3's
   function". It moved so that the cover letter slice does not import another slice's
   service. `services/suggestions.py` imports it from `shared`, so it can still be
   imported from there.
2. **JD terms come from `extract_jd_terms` directly**, not through Unit 3's
   `jd_terms_for`, for the same reason.
3. **`data-letter-text` is an addition.** It marks the exported lines (greeting,
   paragraphs, closing, name) so tests can read the letter exactly as exported.
4. **The source-line helper is `sourceLine` in `suggestionText.ts`.** It is shared with
   `SuggestionCard`. The design did not name it.
5. **`llm` is typed `SupportsStructured`**, not `LLMClient`, as in Unit 3. The parameter
   names match component-methods.md, and the contract test asserts them.
6. **The company and role tags have "too long" messages that cannot be reached.**
   `wrap_untrusted` requires a message for every tag, but the 100-character limit is
   enforced earlier by `CoverLetterRequest` (422).
7. **The P-RPF-11 ungated-step tests were replaced.** With step 8 gated, no step that
   advances is ungated any more. The replacement test checks that the user can continue
   past step 8 without a letter.
8. **The real API check and the walkthrough accept every unflagged suggestion.** That was
   7 of 7 and 8 of 8, so the letter is drawn from the accepted text.
9. **`draft_cover_letter` runs G3 (`require_fresh`) itself, as business-rules G3 says.**
   The older component-methods.md docstring said "Caller must have called
   session.require_fresh". That docstring was corrected in Step 11 with a dated note.

---

## 5. Approval changes (2026-12-17)

The team approved Unit 4 with three changes to the prompt and the source handling, not the
checks. The design was updated first (commit 93450aa): business-rules L3a and L4,
business-logic-model §2.2 and §2.3, domain-entities CL-2, component-methods `check_paragraph`,
requirements FR-707.

1. **Prompt** (`app/llm/prompts/cover_letter.py`):
   - Cite the line for every tool, number and role, in every paragraph, including the opening
     and the closing. The old "a closing paragraph with no claims may cite none" is gone.
   - Use build, develop, create, design, write, lead, manage or drive, in any form, only when the
     cited line supports it, and never figuratively.
   - Do not use "one" for a thing or a person.
2. **L3a, skills-line sources for tools** (`services/cover_letter.py`: `skills_lines`,
   `add_skills_sources`):
   - When a paragraph names a tool its sources lack, code appends the first entry-less skills
     line (`section == "skills"`, `entry_id is None`) that contains it, one line per tool still
     missing, in document order.
   - `check_paragraph` gained a keyword-only `tool_sources`. Those texts go to
     `find_unsupported_terms` only; numbers and verbs are still checked against the cited lines
     plus company and role.
   - Unit 3's three check functions are unchanged.
3. **Real API: 5 runs** on the weak sample resume. Runs 1–4 had company and role typed; run 5
   had nothing typed.

### Tests and checks

- 12 new backend tests: 11 in `tests/unit/test_letter_skills_sources.py` and 1 prompt test.
  One existing prompt assertion was updated. The contract entry for `check_paragraph` now
  includes `tool_sources`.
- Results: backend **1,132 pass**, frontend 227 pass; ruff, format, mypy (47 files), tsc and
  eslint clean. No frontend code changed.
- Mutations, all caught:
  - numbers see the tool sources (2 tests fail);
  - verbs see the tool sources (2 fail);
  - entry check off (1);
  - section check off (1);
  - every skills line added (3);
  - added line not stored (5);
  - rule not wired into `draft_cover_letter` (5).

### Real API: 5 runs, first round

Setup: 14 items, 7 requirements, 7 suggestions, 5 of them unflagged and accepted.

| Run | Typed | Time | Paragraphs | Words | Unknown IDs removed | Flags |
|---|---|---|---|---|---|---|
| 1 | yes | 13,771 ms | 4 | 282 | 0 | none |
| 2 | yes | 10,802 ms | 4 | 266 | 0 | none |
| 3 | yes | 14,650 ms | 4 | 298 | 0 | none |
| 4 | yes | 13,963 ms | 4 | 276 | 0 | none |
| 5 | no | 16,843 ms | 4 | 276 | 0 | none |

- **5 of 5 letters have no flags; the target was 4 of 5.** It was met on the first round, so the
  second prompt round was not needed.
- Run 5 named no company.
- The eval does not record which sources L3a added. In run 1, the only tools are in para3, which
  cites `skl1`, and the closing names no tool. So these runs do not show whether L3a fired; the
  11 unit tests cover it.

### Run 1, as it will be exported

> Dear Hiring Manager,
>
> I am applying for the Data Analyst position at Lakeside Mutual Insurance. I am a Data Analytics student at Lakeview State College, expecting my Bachelor of Science in May 2027, and I currently hold a 3.6 GPA.
>
> This role appeals to me because it centres on the parts of my work so far that I have found most worthwhile: pulling numbers together, putting them in a form that other people can read quickly, and explaining what they show. I would like to keep doing that kind of work in a team where the results feed into real decisions, and where I can learn from experienced analysts.
>
> As a Student Assistant in the Lakeview State College Admissions Office, I helped with SQL queries to pull applicant numbers for weekly reports. I also worked on an Excel dashboard that the office used to see how many applications came in each week, and I presented those weekly numbers at Admissions Office team meetings. Before that, as a Summer Intern at Greenway Grocery Co-op, I entered sales data into spreadsheets and checked it for errors, and I used Python for some cleanup of sales files so they were easier to work with. Outside of work, I am a member of the Data Science Club, where I helped organize a workshop on Python basics for about 30 students. My skills also include Tableau, alongside Python, SQL and Excel.
>
> I would welcome the chance to bring a careful, practical approach to your team at Lakeside Mutual Insurance and to keep learning on the job. Thank you for considering my application, and I would be glad to talk further about how my experience could fit what your team needs.
>
> Sincerely,
>
> Priya Natarajan

| Paragraph | Sources |
|---|---|
| para1 | `edu1.h`, `edu1.b1` |
| para2 | none (names no tool, number or role) |
| para3 | `exp1.h`, `exp1.b2`, `exp1.b3`, `exp1.b4`, `exp2.h`, `exp2.b1`, `exp2.b2`, `oth1.h`, `oth1.b2`, `skl1` |
| para4 | none (the company is typed, so it is a source; names no tool, number or role) |

## Amendment 2026-12-17 — FR-709, dates and tense (Build and Test change request)

The truthfulness evaluation found letters that wrote past dates as future or ongoing. Design first
(`business-logic-model.md` §2, `component-methods.md`, `requirements.md` FR-709), then code:
- `draft_cover_letter(..., *, today=date.today)`: a replaceable clock for the local date. The
  route uses the default; tests pass a fixed date.
- `today_line()` adds "Today's date is 17 December 2026." to the user prompt. It is not wrapped,
  because code makes it.
- `LETTER_SYSTEM` gains a DATES AND TENSE block with rules a–d. Rule d was strengthened once
  after the first re-run.
- No verification check changed. 13 tests added, including the design-contract row. 1,309
  backend tests pass.

Results, including the one remaining date-order error, are in
`construction/build-and-test/truthfulness-eval.md` §5.
