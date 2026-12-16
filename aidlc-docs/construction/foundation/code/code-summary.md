# Code Generation Summary — Unit 1: Foundation

**Completed**: 2026-12-16 · **Owner**: Linghui Zhou · build 1 of 6
**Code location**: `backend/` and `frontend/` at the workspace root. No application code in
`aidlc-docs/`.

---

## Test results — measured, not estimated

| Suite | Result |
|---|---|
| Backend (`uv run pytest`) | **370 passed**, 0 failed |
| Frontend (`npm test`) | **52 passed**, 0 failed |
| **Total** | **422 passed, 0 failed** |
| `ruff check` | clean |
| `ruff format --check` | clean |
| `mypy app` | clean (31 source files) |
| `tsc --noEmit` | clean |

### Coverage against the NFR-502 floor (80% for `app/services` and `app/verification`)

| Module | Coverage |
|---|---|
| `app/services/shared.py` | 98% |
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
FR-223, FR-320, FR-410, FR-420, FR-421, FR-422, FR-423, FR-430, FR-431, FR-601–604, FR-803,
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
5. **Unit 5 open item**: `execution-plan.md` describes resume parsing as an LLM call, but
   `component-methods.md` declares `parse_resume(content, source)` with no `llm` parameter. Settled
   at Unit 5's Functional Design. If parsing does become an LLM call, it is a mutating flow and is
   bound by P5 and P6 like any other.
