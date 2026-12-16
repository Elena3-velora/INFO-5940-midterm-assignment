# Code Generation Summary — Unit 1: Foundation

**Completed**: 2026-12-16 · **Revised after team code review**: 2026-12-16T18:56:34Z
**Owner**: Linghui Zhou · build 1 of 6
**Code location**: `backend/` and `frontend/` at the workspace root. No application code in
`aidlc-docs/`.

---

## Test results — measured, not estimated

| Suite | At generation | After the review fixes |
|---|---|---|
| Backend (`uv run pytest`) | 370 passed, 0 failed | **429 passed**, 0 failed |
| Frontend (`npm test`) | 52 passed, 0 failed | **56 passed**, 0 failed |
| **Total** | 422 | **485 passed, 0 failed** |
| `ruff check` | clean | clean |
| `ruff format --check` | clean | clean |
| `mypy app` | clean (31 files) | clean (31 files) |
| `tsc --noEmit` | clean | clean |
| `eslint src` | **FAILED — not installed** | clean |

`eslint` is the honest entry in that table. NFR-503 named it, Step 12 wrote the `npm run lint`
script, and nobody ran it until the team did. It was never installed or configured, so the gate
reported nothing at all for the whole of code generation.

### Coverage against the NFR-502 floor (80% for `app/services` and `app/verification`)

| Module | Coverage |
|---|---|
| `app/services/shared.py` | 97% |
| `app/verification/numbers.py` | 97% |
| `app/verification/matching.py` | 100% |
| `app/verification/suggestions.py` | 100% |
| `app/verification/verbs.py` | 100% |
| **Whole backend** | **98%** |

Every gate in `technical-environment.md` §6 passes. No test requires an API key or a network:
`tests/eval/` is created empty with its marker and is excluded from the default run.

---

## What was built — 13 steps, all complete

| Step | Delivered | Tests |
|---|---|---|
| 1 | Scaffold, `pyproject.toml`, `.env.example`, `.gitignore`, `config.py` | gate only |
| 2 | 6 model modules, 21 exported types | 29 |
| 3 | `errors.py` — 5 error classes + `StorywellError` | 13 |
| 4 | `log.py` — `LogEvent` (15 members) + `log_event()` | 23 |
| 5 | `store.py` — `SessionState`, `SessionStore`, locks, IDs, staleness | 54 |
| 6 | `llm/client.py` (P1/P2/P3) + `llm/fake.py` | 30 |
| 7 | `llm/prompts/` — `wrap_untrusted()` + 4 empty slice modules | 17 |
| 8 | `verification/` — tokenizer, verb map, `verify_suggestion()` | 123 |
| 9 | `services/shared.py` — 4 functions | 21 |
| 10 | `middleware.py` (C8), `api/deps.py` (C2) | 9 |
| 11 | `main.py`, `api/sessions.py` — 3 routes + handlers | 51 |
| 12 | Frontend shell — 7 components, client, reducer | 52 |
| 13 | `backend/README.md`, this summary | — |

**Ordering worked as intended**: `uv run pytest` ran from Step 2, and every step after it added
passing tests to a working suite. Steps 2 to 9 need no FastAPI, no server and no network.

---

## Seven defects the team found by running the code (2026-12-16 review)

The team ran the code and compared it against the approved design. Six were reported; comparing
every Foundation function in `component-methods.md` against the code then turned up three more,
and settled four differences where the document rather than the code was stale.

**Design corrected first, then only the affected code regenerated** — the order the team asked
for, and the right one: two of the seven were design errors, and fixing the code first would have
meant writing to a spec that was still wrong.

### R1. `extract_contact_block()` deleted resume content — **design error**

The worst of the seven, because it loses the user's own words silently. On the header
`Ithaca, NY | alex@example.com | (607) 555-0123 | linkedin.com/in/alexchen` the scan read
`2021 - 2025` as the phone number and `Analyst Intern, Example Co` as the location, and deleted
both lines. On `Alex Chen | alex@example.com | (607) 555-0123` it took `EDUCATION` as the name and
deleted that.

Both failures trace to the same decision in `business-logic-model.md` §5: the scan matched whole
LINES. A header line holds four fields, so at most one could be found, and the scan then walked on
down the resume until something else matched the pattern.

The algorithm is replaced, and the rule it was missing is now written as an invariant rather than
left implicit — **EC-1: nothing is removed that was not identified as a contact field.** Removal
is per matched segment. The window stops at the first section heading. Year ranges are rejected as
phone numbers by a whole-segment anchor, so `607-555-2021` is still a phone. Locations are checked
against a closed list of states and countries, so a job title is not a city.

Both reported headers are now named regression tests in `tests/unit/test_contact_extraction.py`,
alongside a property test asserting that no line disappears without a matched field in it.

### R2. `build_final_resume_content()` ignored every decision the user made — code error

It took `list[ResumeItem]` and returned `list(items)`. The approved design takes the **session**,
because the rule it implements cannot be evaluated without `session.suggestions`. As shipped,
export and the cover letter would have used the original resume no matter what the user accepted —
a bug with no visible symptom until someone compared the export against the screen.

### R3. `create_confirmed_fact()` built a fact and threw it away — code error

It returned a `ConfirmedFact` without appending it to `session.facts` or calling
`mark_dependents_stale(changed="confirmed_fact")`, both of which `business-logic-model.md` §5
specifies. Two consequences: the fact's id was never a live source id, so every suggestion citing
it would have failed FR-423 verification; and a cover letter written before the fact existed would
have been presented as current (FR-903.1).

### R4. The Retry button retried the wrong thing — code error

`ErrorBanner`'s Retry called `goToStep(step)`, which re-saved the wizard position the server
already had. It reported success while the upload or generation the user was waiting on had never
been retried. On a bootstrap failure it did nothing at all, because there was no session id yet.
`WizardShell` now records the operation passed to `onMutate` and Retry re-runs that one.

### R5. `npm run lint` failed outright — missing config

See the note under the test table. Adding the ESLint 9 flat config **immediately caught a real
bug in the R4 fix**: `setCanRetry` was being called synchronously inside an effect, a cascading
render. The redundant state was removed. This is the clearest possible argument for the gate: it
found a defect within a minute of first being able to run.

### R6. The root README had no install steps — documentation error

It mentioned a browser sign-in alongside `backend/.env`, which contradicts the team's "one simple
path" instruction, and it never said how to install anything. Now: `uv sync --extra dev` from
`uv.lock`, `npm install`, and `backend/.env` as the only documented key path.
`tech-stack-decisions.md` is amended to match.

### R7. Three more signature divergences, found by the full comparison

| Declared in `component-methods.md` | As shipped | Fixed by |
|---|---|---|
| `FakeLLMClient.register(schema, result)` — registration **by schema type** (FD Q10 = A) | `register(*results)`, one FIFO queue for every schema | Code. Q10 chose per-schema registration precisely so Unit 2, which makes two LLM calls, can register each independently |
| `FakeLLMClient.calls() -> list[FakeCall]` | a `calls` attribute holding dicts | Code. `FakeCall` is now a frozen dataclass |
| `verify_match_evidence(status, evidence_ids) -> bool` | did not exist; only `evidence_invariant_holds(match)` | Code. A caller following the design would have hit an `ImportError` |

**None of these were caught by a test**, because each function was tested against the shape it had
rather than the shape it was specified to have. `tests/unit/test_design_contract.py` now asserts
every Foundation signature in `component-methods.md`, so the next drift fails in Foundation's own
suite rather than in someone else's branch.

### Four differences where the document was stale, not the code

Updated in `component-methods.md` rather than "fixed" in code:

| Difference | Resolution |
|---|---|
| `find_unsupported_numbers` / `find_verb_inflation` listed under `suggestions.py`; `app/verification/` said to ship "2 modules" | The approved Code Generation plan split them into `numbers.py` and `verbs.py` (Steps 5, 6, 25). The package ships **4** modules; everything is re-exported from `app.verification` |
| `effort: Literal["medium", "high"]` | Widened to the SDK's own `Literal`. Narrowing it made every call site a type error against the installed stub. `medium`/`high` remains a usage convention per NFR-306, not a type constraint |
| `require_fresh(*flags: Literal["matches", "suggestions"])` | Widened to include `"cover_letter"`. Excluding one member of `StaleFlag` meant maintaining two near-identical Literals for no benefit |
| `SessionStore.get(sid)` | Renamed to `get(session_id)` in the document; the code's name is the clearer one and a keyword call would otherwise break |
| `async def create_confirmed_fact` | `component-methods.md` said async, `business-logic-model.md` said sync. Nothing in it awaits, so sync is the contract; the async declaration was the error |

---

## Four defects found and fixed during generation

Recorded because each says something about where the risk actually was.

### 1. The number tokenizer was silently wrong (Step 8)

`(?P<prev>.?)`, written to implement the "a letter before the digits suppresses the token" rule,
**consumed the first digit**: `10K` tokenized as `0K` with value 0. Twenty-four of the 34 case-table
rows failed at once.

The case table caught it immediately. Had the rule been implemented without that table — the three
amendments the team wrote during Functional Design — this would have shipped as an invented
order of magnitude passing verification clean, which is exactly the failure PR-1 exists to prevent.
Replaced with a lookbehind. Also found: `%` is not a word character, so a trailing `\b` after it
means `40%` at end of line never matches.

### 2. Security headers were missing on the 500 path (Step 10)

Starlette's `ServerErrorMiddleware` sits **outside** user middleware, so a response produced by the
`Exception` handler never passes back through `SecurityHeadersMiddleware`. Every 4xx carried the
headers; the 500 shipped bare.

The NFR Design document had named this exact case — "including the 500 path, which is exactly where
a missing `nosniff` matters" — and the test written from it failed on the first run. Fixed by
attaching `SECURITY_HEADERS` at `_envelope()`, the single point where every error body is built.

### 3. The LLM test stub ignored its own timeout (Step 6)

The stub advanced the clock by a fixed amount regardless of the `timeout` it was given, so it could
spend more than the entire 120-second budget — something no real call can do. The deadline is
enforced **through** that parameter: a long first attempt shortens the second rather than extending
the total. A faithful stub was the fix; the production code was already correct.

### 4. `effort` was typed `str` (Step 6)

The SDK declares it as `Literal["low", "medium", "high", "xhigh", "max"]`. As `str`, a typo like
`"higth"` would have reached the API as an invalid value at runtime. Now a check-time error.

Two further issues were test bugs, not code bugs: `get_type_hints` is needed to resolve annotations
under `from __future__ import annotations`, and the `print()` check must walk the AST — a substring
search matched `log.py`'s own docstring, which says `print()` is prohibited.

---

## Requirements implemented

**Stories**: US-FOUNDATION-01, 02, 03, 04 (4 of 24). The other 20 are enabled, not implemented.

**Functional**: FR-101, FR-102, FR-103, FR-110, FR-113, FR-130 (ID rules), FR-132, FR-133, FR-222,
FR-223, FR-320, FR-410, FR-420, FR-421, FR-422, FR-423, FR-430, FR-431, FR-803, *(FR-601–604 cut 2026-12-16; their code removed)*,
FR-808, FR-901, FR-902, FR-903, FR-903.1, FR-903.2, FR-904, **FR-905**.

**Non-functional**: NFR-101, 102, 103, 104, 106, 201, 202, 203, 204, 205, 206, 207, 208, 209, 210,
301, 302, 303, 304, 306, 307, 307.1, 308, 309, 310, 401, 402, 403, 404, 405, 406, 501, 502, 603,
604, 801, 802, 803, **804**.

**Cross-cutting**: PR-1 (verification gate), V-1 to V-7 (privacy rules).

---

## Extension compliance

| Rule | Status | Where |
|---|---|---|
| SECURITY-03 Application-Level Logging | **Compliant** | `log.py`; `event` is a closed enum, no parameter accepts free text; an AST test bars `print()` |
| SECURITY-04 HTTP Security Headers | **Compliant** | `middleware.py` + `_envelope()`; 4 headers on 200/201/404/422/500, HSTS deliberately absent |
| SECURITY-05 Input Validation | **Compliant** | Pydantic on every endpoint; FR-113 caps enforced before wrapping |
| SECURITY-09 Hardening | **Compliant** | `/docs` and `/redoc` disabled; generic 500; single worker documented |
| SECURITY-11 Secure Design | **Compliant** | Verification isolated (NFR-603); `wrap_untrusted()` escapes all markup |
| SECURITY-12 Credentials | **Compliant** | `backend/.env` git-ignored; `Settings.__repr__` cannot carry the key |
| SECURITY-13 Integrity | **Compliant** | Pydantic deserialization; schema-validated LLM output |
| SECURITY-15 Exception Handling | **Compliant** | Every failure path raises; the lock releases on every path |
| SECURITY-01, 02, 06, 07, 14 | **N/A** | Per `requirements.md` §8.1 |
| SECURITY-08, 10 | **Partially enforced**, unchanged | Per §8.1 |
| PBT-02 Round-Trip | **Compliant** | Every model round-trips through `model_dump` and JSON |
| PBT-03 Invariants | **Compliant** | P-ID-1/2, FR-903.2 subset, evidence invariant, P-NUM-9/17/19 |
| PBT-07 Generator Quality | **Compliant** | Domain generators for `ResumeItem`, `ConfirmedFact`, `RequirementMatch`, `Suggestion` |
| PBT-08 Shrinking | **Compliant**, CI sub-requirement waived | Hypothesis defaults; no CI in the MVP |
| PBT-09 Framework Selection | **Compliant** | Hypothesis + pytest |
| Resiliency Baseline | **Disabled** | Declined at Requirements Analysis; never loaded |

---

## Known gaps, stated plainly

### Two routes Foundation declared and did not build (found 2026-12-16, team review)

**These were missing from this list until the team found them**, which is the more serious half of
the finding: Unit 1 was presented as complete, and approved, while two routes its own
`business-logic-model.md` §7 declared did not exist. No test covered them, because no test was
written for a route nobody had noticed was absent.

| Route | Status | Resolution |
|---|---|---|
| `PATCH /api/sessions/{sid}/contact` (FR-133) | **Never implemented** | **Transferred to Unit 5** — only the step 2 review screen uses it |
| `POST /api/sessions/{sid}/facts` (FR-330) | **Never implemented** | **Transferred to Unit 2**, whose definition already listed `app/api/facts.py`. The §7 row placing it in Foundation was simply wrong |

Foundation's own share of the work was in fact complete: both routes use Foundation models and
services that exist, are tested, and need no change — `ContactInfo`, `extract_contact_block()`,
and `services/shared.py::create_confirmed_fact()`. What was missing was the HTTP surface, and it is
now owned by the units that call it.

The same review found the table wrong in the other direction too: **`PUT /api/sessions/{sid}/step`
was built and tested but never listed in §7.** Foundation ships three routes —
`POST /api/sessions`, `GET /api/sessions/{sid}`, `PUT /api/sessions/{sid}/step`.

### Other gaps

1. **`tests/eval/` is empty.** The 8–10 resume/JD pairs call the real API and belong to Build and
   Test. Approved at the plan gate.
2. **Step bodies are placeholders.** Foundation ships the frame; the nine bodies belong to their
   owning units, as `components.md` specifies. The wizard navigates and persists its position, but
   no step does work yet.
3. **No flow has been timed against the real API.** The team's own plan is to time every LLM flow
   before Build and Test and then decide whether to lower `effort` or switch `LLM_MODEL`. NFR-401's
   margin remains an estimate until then.
4. **`uv` was not installed on the machine used for generation** and was installed via `pip
   install --user uv` to run the documented commands. Nothing in the committed project depends on
   how `uv` got there.
5. **Unit 5 open item — CLOSED 2026-12-16** by the team's decision at this review:
   `parse_resume()` **is** an LLM call. `execution-plan.md` was right and the
   `component-methods.md` signature was the stale side; it now reads
   `parse_resume(session, text, *, llm)` with a deterministic `extract_text()` before it, and
   three deterministic checks on the model's output (text copied verbatim, no line lost,
   unplaceable lines kept under "other"). Parsing is a mutating flow, so it is bound by P5 and
   P6 like any other. Nothing in Foundation changes.
