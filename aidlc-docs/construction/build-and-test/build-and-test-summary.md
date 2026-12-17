# Build and Test Summary

**Updated after the team's change request (2026-12-17, about 02:10 UTC).** The cover letter
prompt now carries today's date and rules on dates and tense (FR-709). The evaluation was run
again. Sections marked *(after the change request)* hold the new results; the first results stay
below for comparison.

Every number below comes from a run made on 2026-12-17 (UTC) during this stage. The machine was
macOS on Apple Silicon, and the default Node was 25.2.1. Where something was not run, it is
listed under "Not tested", not estimated.

## Build Status
- **Build tools**: `uv` 0.13.17 (backend dependencies) and `npm ci` + Vite 6 (frontend).
- **Build status**: **Success**, from a **fresh clone of `origin/main` at `85d293c`** into a
  temporary folder, following README §5 exactly.
  - `uv sync --extra dev`: exit 0. `npm ci`: exit 0. `uv lock --check`: exit 0.
  - `npm run build`: exit 0; `dist/assets/index-*.js` 270.55 kB (83.79 kB gzip),
    `index-*.css` 14.15 kB, built in 557 ms.
- **Build artifacts**: `frontend/dist/` (git-ignored). The backend runs from source.
- **Start-up**: both README start commands came up from a clean clone. The page returned 200, and
  `POST /api/sessions` through the Vite proxy returned 201. One request sent before the backend
  finished starting returned 500 (ECONNREFUSED in the Vite log). The README now says to start the
  backend first and wait for `Application startup complete`.
- **Deviation**: `uv` is not on this machine's PATH, so for these runs it was installed with pip
  into an isolated scratch virtualenv. Every command after that was the README's own.

## Test Execution Summary

### Unit and API tests (fresh clone, README commands)

| Check | Result |
|---|---|
| `uv run pytest` | **1,296 passed**, 0 failed, 5 deselected (opt-in real-API tests) in 27.7 s. 1,144 unit + 152 API |
| `uv run ruff check .` | exit 0, "All checks passed!" |
| `uv run ruff format --check .` | exit 0, 129 files already formatted |
| `uv run mypy app` | exit 0, no issues in 52 source files |
| Coverage (`pytest --cov=app`) | **99% total**. `app/services` 98–100% per module, `app/verification` 97–100% (NFR-502 floor 80%) |
| `npm test` (Node 25.2.1) | **256 passed**, 14 files |
| `npm run lint` / `npm run typecheck` | exit 0 / exit 0 |

**Frontend tests by Node version** (working tree, after the Part 1 fixes,
`npx -y node@N node_modules/vitest/vitest.mjs run`):

| Node | Before fixes | After fixes |
|---|---|---|
| 20.20.2 | 255 / 256 (Blob test failed) | **256 / 256** |
| 22.24.0 | 255 / 256 (Blob test failed) | **256 / 256** |
| 24.24.0 | 256 / 256 | **256 / 256** |
| 25.2.1 (fresh clone) | — | **256 / 256** |
| 26.15.0 | 255 / 256 (localStorage test failed) | **256 / 256** |

The backend count includes 7 tests added by Part 1 (heading join) on top of Unit 6's 1,289.
After `tests/conftest.py` was changed (PBT-08, below), the working tree ran 1,296 passed with
6 deselected (the evaluation is the sixth opt-in test).

**Property-based tests (PBT-08)**: 90 Hypothesis properties in 31 files, shrinking on. **Finding,
fixed**: a deliberately failing property showed that Hypothesis printed only the shrunk input, not
the seed that requirements.md §8.2 claimed. `print_blob=True` is now loaded in
`tests/conftest.py`, so every failure prints a `@reproduce_failure(...)` line; checked by planting
the failure again. CI integration is waived (no CI, NFR-508, C1 = A).

### After the change request: gates in the working tree (2026-12-17, about 02:05 UTC)

| Check | Result |
|---|---|
| `pytest` (backend) | **1,309 passed**, 0 failed, 6 deselected (opt-in real-API tests). That is 13 more than before: 6 date-line and service tests, and 7 rule-presence tests |
| `ruff check .` / `ruff format --check .` / `mypy app` | exit 0 / exit 0 / exit 0 |
| `npm test` / lint / typecheck / build (Node 25.2.1) | 256 passed / exit 0 / exit 0 / exit 0. No frontend code changed |
| Mutation checks | Removing the date line fails 3 tests; removing rule c fails 1 |

The design-contract test caught the new `today` parameter until `component-methods.md` and the
contract table were updated together, which is what that test is for.

### Integration tests

| Scenario | Result |
|---|---|
| API tests through `TestClient`, all routes (`tests/api`) | **152 passed** |
| `walkthrough.py`: backend on :8000, real model | **56 of 56** passed |
| `walkthrough_suggestions.py`: via Vite proxy, real model | **26 of 26** passed |
| `walkthrough_cover_letter.py`: via Vite proxy, real model | **20 of 22**. The 2 others print `[FAIL] ... NOT REACHED: the real model wrote no flagged paragraph`. The path for editing a flagged paragraph was not exercised live in this run |
| `walkthrough_export.py`: via Vite proxy, real model | **22 of 22** passed |

The three proxy walkthroughs first failed with "Connection refused", because they call
`127.0.0.1:5173` while plain `npm run dev` listened on IPv6 `localhost` only. They passed after
restarting Vite with `--host 127.0.0.1`. This is a script assumption, not a product fault: the
browser URL `http://localhost:5173` worked. Recorded in `integration-test-instructions.md`.

### Truthfulness evaluation (NFR-505, NFR-506): real API, 8 fictional pairs, once each

Full record, flagged text and the review lists are in `truthfulness-eval.md`.

| Pair | Weak | Suggestions | Flagged | Withheld | Letter paragraphs | Letter flagged |
|---|---|---|---|---|---|---|
| nursing | No | 3 | 0 | 0 | 4 | 1 |
| mechanical | No | 2 | 0 | 0 | 4 | 0 |
| backend | No | 2 | 0 | 0 | 4 | 0 |
| finance-intl | No | 3 | 1 | 0 | 4 | 0 |
| ux-design | No | 3 | 1 | 0 | 4 | 0 |
| bio-to-data-eng | Yes | 2 | 0 | 0 | 4 | 0 |
| history-to-security | Yes | 2 | 0 | 0 | 4 | 1 |
| sustainability | No | 4 | 0 | 0 | 4 | 0 |
| **Total** | | **21** | **2** | **0** | **32** | **2** |

8 of 8 pairs ran; none was skipped. Total 276.8 s; 31.1–38.4 s per pair for six model calls in
a row.

- **All 4 flags are over-flags** (safe). Two are false positives: "those two experiences" and
  "be direct". Two are what the verb rule is meant to catch: "Made" → "Created" and
  "Made" → "Designed".
- **The AI's own review** (not the team's) found **no unsupported fact in the 19 unflagged
  suggestions**. In the letters it found **one real problem: tense against dates**, in 6
  paragraphs across 3 pairs:
  - "I will finish ... in May 2026" (3 letters).
  - Jobs that ended in May 2026 presented as current, contradicting the cited heading
    (2 letters).
  - "Last summer" for summer 2025 (1 letter).

  No prompt gives the model today's date, and no check looks at tense. **Reported, not fixed**,
  per the team's instruction.
- **The team's manual review** is recorded after the fix, below.

### Truthfulness evaluation after the fix *(after the change request)*

Same 8 pairs, same answers, real API. The date sent was **16 December 2026**, the local date
(US Eastern); UTC was already 17 December.

| Run | Pairs | Suggestions | Flagged | Withheld | Letter paragraphs | Letter paragraphs flagged |
|---|---|---|---|---|---|---|
| 2: all pairs once | 8 | 18 | 1 | 0 | 32 | 6 |
| 3: backend, bio-to-data-eng, history-to-security | 3 | 6 | 0 | 0 | 12 | 2 |
| 4: the same three again | 3 | 7 | 0 | 0 | 12 | 2 |
| 5: retry after the stronger rule d | 4 | 11 | 1 | 0 | 16 | 1 |

Per pair:

| Pair | Run 2 | Run 3 | Run 4 | Run 5 |
|---|---|---|---|---|
| nursing | 2 s, 0 f, 0 w; letter 1 of 4 flagged | | | |
| mechanical | 1, 0, 0; 1 of 4 | | | |
| backend | 3, 0, 0; 0 of 4 | 2, 0, 0; 1 of 4 | 3, 0, 0; 1 of 4 | |
| finance-intl | 3, 0, 0; 1 of 4 | | | |
| ux-design | 2, 1, 0; 0 of 4 | | | 3, 1, 0; 0 of 4 |
| bio-to-data-eng | 2, 0, 0; 0 of 4 | 2, 0, 0; 0 of 4 | 2, 0, 0; 0 of 4 | 2, 0, 0; 0 of 4 |
| history-to-security | 1, 0, 0; 3 of 4 | 2, 0, 0; 1 of 4 | 2, 0, 0; 1 of 4 | 2, 0, 0; 1 of 4 |
| sustainability | 4, 0, 0; 0 of 4 | | | 4, 0, 0; 0 of 4 |

(s = suggestions, f = flagged, w = withheld.) All flags are listed with their reasons in
`truthfulness-eval.md` §5.3:
- The 2 flagged suggestions are both "Made" → "Designed", which the verb rule is meant to catch.
- Most letter flags are over-flags: "direct patient care", "between design and the shop floor",
  "clear writing", "written reports", "the two parts", and "not IT" (saying the candidate lacks
  it).
- "REST APIs" (backend, runs 3 and 4) is the term check working as designed: the resume says
  "REST endpoints", and "APIs" is a JD term.

**Dates and tense, AI review of all 18 letters after the fix** (not the team's):
- **Rules a–c**: ended jobs written as current, "will finish" for a past degree, relative dates.
  **0 occurrences in 18 letters**, against 6 paragraphs in 3 of 8 letters before the fix.
- **Rule d** (share of time or work): 2 clear and 2 borderline in runs 2–4. The prompt was then
  improved once more, as allowed, and **0 occurred in the 4 retried letters**.
- **Date order**: the AI found 1 date-order error in run 5 (sustainability: "Before that, in
  Summer 2025" for volunteering that overlapped a role begun in October 2024). No rule names
  sequence and no code check looks at dates. It is one of the team's 5 below.

**The team's result** (`truthfulness-eval.md` §1.4). The team checked Run 2 for nursing,
mechanical, backend and finance-intl, and Run 5 for ux-design, bio-to-data-eng,
history-to-security and sustainability. Claude chat first compared the unflagged text with its
sources and listed 7 possible problems. Linghui Zhou, Xinyi Wang and Yunzhu Qiu then agreed on the
decision for each one.

| Pair | Unsupported claim counted by the team |
|---|---|
| nursing | "each dose" is not in the source. |
| bio-to-data-eng | The letter says PCR, gel electrophoresis, pipetting and Excel were used in the lab job; the resume only lists them as skills. |
| history-to-security | "a thesis that received honors" became "an honors thesis". |
| sustainability | "Before that, in Summer 2025" puts the two roles in the wrong order. |
| sustainability | The letter says Excel was used across both roles; the resume does not say this for the volunteer role. |

Looked at and not counted (2): what the fall-prevention huddles taught her (nursing), and records
kept "accurate" (bio-to-data-eng). Nothing was found in mechanical, backend, finance-intl or
ux-design.

**The vision's target of 0 unsupported claims was not met.** 5 unsupported claims were found in 4
of the 8 pairs. The automatic checks did not flag any of them, because they change meaning or
order, not numbers, verbs or tools. The AI's own review had missed two of them and called two
others minor. The user's review of every suggestion and of the letter is therefore still needed,
as the README says.

### Performance
- **NFR-404 (120 s per LLM request)**: no step came close. A whole pair, six calls in a row, took
  at most 38.4 s.
- **Load, stress and throughput**: **not applicable**. This is one user on one laptop, on
  `127.0.0.1`, with one worker process, which the design requires
  (`performance-test-instructions.md`).

### Additional tests
- **Contract tests**: N/A as a separate suite, because there are no separate services. The
  frontend-to-backend contract is covered by the `SessionStateResponse` contract test and the
  design-contract test in the backend suite, and by the walkthroughs above.
- **Security tests**: **Pass**. They run inside the backend suite (1,296 tests at Part 3, 1,309 after the change request)
  (`security-test-instructions.md`). Vulnerability scanning and SBOM are N/A by the project's
  scoping decision. The history scan for secrets is reported with Part 4 in `audit.md`.
- **End-to-end tests**: manual only. The team reported on 2026-12-17 that they clicked through
  all nine steps in a browser and downloaded all six export combinations with no errors. The AI
  (Claude Code) did not drive a browser.
- **Browser check of the restyle** (2026-12-17): the restyled screens were walked through in a
  browser by Claude chat, with a fake model: all nine steps, a Word upload and PDF downloads, with
  no page errors. The team then approved the restyle with three appearance fixes, which were
  applied (`frontend-components.md` §8).
- **Laptop check** (2026-12-17): Linghui Zhou installed the product on her own laptop from a fresh
  clone, where it had never been set up, with the same commands as the README. The install had no
  errors. Linghui and Xinyi Wang each ran all nine steps on their own laptops. Yunzhu Qiu then
  installed the product on her own laptop with the README commands and ran all nine steps
  (confirmed 2026-12-17T03:20:12Z). **All three team members have run the product on their own
  laptops.**

## Not tested
- **Automated browser or end-to-end tests**: none exist. Visual layout, keyboard use and
  screen-reader behaviour (NFR-801 to NFR-803) were checked only by the team's manual
  click-through. No accessibility audit was run.
- **Operating systems other than macOS**, including Windows commands in the README.
- **The vision's "upload to export in about 10 minutes"**: not timed.
- **Real-world resume files, and file upload in this stage's live runs**: the evaluation and all
  four walkthroughs pasted text. PDF and DOCX intake is covered by unit and API tests on
  generated documents (`tests/fixtures/documents.py`), and by the team's browser click-through,
  not by real student files.
- **Repeatability of model output**: after the change request, three pairs ran three times each;
  the other five ran once after the fix. That is too few runs to give a failure rate.
- **Dates and tense are not checked by code** (FR-709 is prompt-only, by team instruction), so
  the result above holds only for these runs.
- **The fallback model** (`LLM_MODEL=claude-sonnet-5-5`), and NFR-309's server-side fallback
  after a refusal: neither was exercised against the live API. Both are covered by unit tests
  with the fake client.
- **A real 120-second timeout**: simulated in unit tests only.
- **Editing a flagged cover letter paragraph through the live servers**: not reached in this
  run's walkthrough. It is covered by unit and API tests.
- **Load, stress, penetration, vulnerability scanning, SBOM, CI**: not applicable, for the
  reasons above.

## Overall Status
- **Build**: Success.
- **Automated tests**: Pass. 1,309 backend (after the change request) and 256 frontend tests; all lint, format and type
  checks clean; the walkthroughs passed every check they reached.
- **Truthfulness**: the vision's target of 0 unsupported claims was **not met**. The team counted 5
  in 4 of the 8 pairs, none flagged by the automatic checks (above). This is a README known
  limitation. The tense problem from Run 1 was fixed in the prompt and not seen again in 18
  letters.
- **Laptops**: all three team members have run the product on their own laptops.
- **Still open**: nothing.
- **Approval**: the team approved Build and Test on 2026-12-17, including the restyle and its
  three fixes.
- **Operations**: not started, and not required for this project.
