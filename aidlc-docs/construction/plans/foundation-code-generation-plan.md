# Code Generation Plan — Unit 1: Foundation

**Unit**: Foundation (owner: Linghui Zhou) — build 1 of 6
**Code location**: `backend/` and `frontend/` at the **workspace root**. No application code in
`aidlc-docs/`.
**Project type**: Greenfield. This unit creates the project structure every later unit fills in.

**Design inputs** (all approved): `functional-design/` ×4, `nfr-design/` ×2,
`nfr-requirements/` ×2, `application-design/components.md`, `services.md`,
`component-methods.md`, `unit-of-work.md`, `technical-environment.md`, `requirements.md`,
`stories.md`.

---

## Part 1 — Planning

### Unit generation context

**Stories implemented by this unit**: US-FOUNDATION-01 (wizard with progress),
US-FOUNDATION-02 (staleness), US-FOUNDATION-03 (privacy notice), US-FOUNDATION-04 (uniform
failure message). **4 of 24.**

**Stories enabled but not implemented**: all 20 others. Foundation owns the contracts they call.

**Dependencies on other units**: **none.** Foundation is built first precisely so it depends on
nothing.

**Interfaces this unit must freeze** (five teammates build against them next):
`SessionState` / `SessionStore`, the Pydantic model set, `LLMClient.structured()` /
`FakeLLMClient`, `wrap_untrusted()`, the `verification/` function signatures,
`services/shared.py`, the `StorywellError` hierarchy, `log_event()`, and the two session
dependencies.

**Entities owned**: every model in `app/models/`, and `SessionState` itself. No database.

---

### Ordering principle: backend tests run from Step 2

The team asked for the earliest possible test execution. The ordering below is driven by
**dependency depth, not by architectural layer** — pure modules first, the API layer last — so a
real `uv run pytest` runs at Step 2 and every step after it adds passing tests to a suite that
already works.

| After step | `uv run pytest` runs | Tests present |
|---|---|---|
| 1 | ✅ collects, 0 tests | harness only |
| 2 | ✅ | models — round-trip (PBT-02) |
| 3 | ✅ | + errors |
| 4 | ✅ | + logging vocabulary |
| 5 | ✅ | + **store: IDs, staleness, expiry — the largest pure-logic payload** |
| 6 | ✅ | + LLM client: retry, deadline, fallback, refusal |
| 8 | ✅ | + **verification: the 34-case number table, 22 properties** |
| 11 | ✅ | + API, including the concurrency tests |

Nothing in Steps 2 to 9 needs FastAPI, a running server, or a network. The two steps that need an
event loop (6 and 11) use `pytest-asyncio`, already in the toolchain
(`technical-environment.md` §6).

---

### Step 1 — Project structure and toolchain

- [x] `backend/pyproject.toml` — `fastapi`, `uvicorn`, `pydantic>=2`, `anthropic`, `pdfplumber`,
      `python-docx`, `fpdf2`, `python-multipart`, **`python-dotenv`**; dev: `pytest`,
      `pytest-asyncio`, `pytest-cov`, `hypothesis`, `ruff`, `mypy`, **`httpx`** (FastAPI's
      `TestClient` requires it — without it every API test errors on import). Pinned via
      `uv.lock` (NFR-604, SECURITY-10)
- [x] `backend/.env.example` — `ANTHROPIC_API_KEY=` and `LLM_MODEL=claude-opus-5-5`, **the key
      value empty; no real key in any file, document, or commit** (NFR-205, SECURITY-12)
- [x] `backend/.env` is the **single documented way** to supply the key (team direction
      2026-12-16). `config.py` loads it via `python-dotenv`. The README documents this one path
      and no alternative, so there is nothing to choose between
- [x] `.gitignore` — `backend/.env`, `__pycache__/`, `.venv/`, `node_modules/`, `dist/`
- [x] `backend/app/__init__.py`, `backend/app/config.py` — `settings` from env with defaults
- [x] `backend/tests/{__init__.py,conftest.py}`, `backend/tests/{unit,api,fixtures,eval}/`
- [x] `backend/pytest.ini` section in `pyproject.toml` — `asyncio_mode`, the `eval` marker
      (so `pytest -m "not eval"` is the default local run and never needs a key)
- [x] `backend/ruff.toml` / `[tool.mypy]` — strict enough to be useful, not so strict it blocks

**Gate**: `uv run pytest` exits 0 collecting nothing. `uv run ruff check` and `uv run mypy app`
pass on an empty package.

*Covers*: `technical-environment.md` §5/§6, NFR-604, SECURITY-10, SECURITY-12.

---

### Step 2 — Pydantic models

- [x] `backend/app/models/__init__.py` — re-exports
- [x] `backend/app/models/resume.py` — `ResumeItem` (with `entry_id`, `kind`), `ContactInfo`
- [x] `backend/app/models/matching.py` — `RequirementMatch`, `ConfirmedFact`, `FollowUpQuestion`
- [x] `backend/app/models/suggestions.py` — `Suggestion`, `SuggestionBatch`, `StyleChoice`
- [x] `backend/app/models/export.py` — `ExportContent`
- [x] `backend/app/models/api.py` — `SessionStateResponse`, `ErrorEnvelope`, request bodies

**Tests** — `backend/tests/unit/test_models.py`
- [x] Round-trip property for every model: `Model(**m.model_dump()) == m` (**PBT-02**)
- [x] `RequirementMatch`: `found` ⇒ non-empty `evidence_ids`; `not_found` ⇒ empty (FR-222/223)
- [x] `Suggestion`: empty `source_ids` rejected (**FR-423**)
- [x] `ResumeItem`: exactly one heading per `entry_id` (RI-2); shared `section` (RI-4)
- [x] `SessionStateResponse` **excludes** `writing_sample` — asserted on the field set (NFR-101)
- [x] `ContactInfo`: `name` may be `""` while editing (FR-133)

*Covers*: FR-222, FR-223, **FR-423**, FR-132, FR-133, §7.3, §7.4, RI-2, RI-4, PBT-02, PBT-07.

---

### Step 3 — Error hierarchy

- [x] `backend/app/errors.py` — `StorywellError` + `SessionNotFound`, `LLMError`,
      `InvalidInputError`, `StaleResultError`, **`SessionBusyError`**

**Tests** — `backend/tests/unit/test_errors.py`
- [x] Every subclass carries `code`, `http_status`, `public_message`
- [x] `LLMError.public_message` is the single uniform string (US-FOUNDATION-04)
- [x] `StaleResultError` and `SessionBusyError` are both 409 with **different codes** (NFR-310)
- [x] No `public_message` contains a path, a module name, or a framework version (NFR-209)

> ⚠️ `app/errors.py` is an **addition to `technical-environment.md` §5's layout**. Flagged, not
> assumed: §5 lists `main.py`, `api/`, `services/`, `verification/`, `llm/`, `models/`,
> `store.py`. The hierarchy is used by every layer, so it cannot live inside any one of them.
> Same for `app/log.py` (Step 4), `app/middleware.py` (Step 10) and `app/api/deps.py` (Step 10).
> **Four additions total — approve or redirect at this gate.**

*Covers*: NFR-209, NFR-303, NFR-310, US-FOUNDATION-04.

---

### Step 4 — Logging

- [x] `backend/app/log.py` — `LogEvent(StrEnum)` (14 members) and `log_event()`

**Tests** — `backend/tests/unit/test_log.py`
- [x] `log_event` accepts only `LogEvent` members — a bare string fails `mypy`, asserted by a
      typing test
- [x] No parameter accepts free text (**P-NFRD-7**) — asserted on the signature via
      `inspect.signature`, so a future parameter addition breaks the test
- [x] A grep test: no `print(` anywhere in `app/` (tech-env §7)

*Named `log.py`, not `logging.py`*, so nothing inside `app/` can shadow the stdlib module it
wraps.

*Covers*: NFR-103, SECURITY-03, P8.

---

### Step 5 — Session store *(the largest pure-logic step)*

- [x] `backend/app/store.py` — `SessionState`, `SessionStore`, `IdAllocator`

Methods, from `component-methods.md`: `create()`, `get()`, `expire_inactive()`,
**`get_with_lock()`**, `mark_dependents_stale(*, changed=)`, `clear_stale(flag)`,
`require_fresh(*flags)`, `retire_ids(*ids)`, **`set_current_step(step)`** (FR-905, added
2026-12-16).

**Tests** — `backend/tests/unit/test_store.py` (Hypothesis-heavy; clock injected, no `sleep`)
- [x] **P-ID-1** live IDs unique across any FR-130 operation sequence
- [x] **P-ID-2** no live ID is ever in the retired set — *the core PR-1 property*
- [x] **P-ID-3** `edit` never changes an ID; **P-ID-4/5/6** heading, section, text-multiset
- [x] **P-SL-1/2/3** expiry: lapsed `get()` raises; successful `get()` refreshes; an evicted
      session never returns partial state
- [x] `expire_inactive()` runs on every `create()` and `get()` (P9)
- [x] **All four `mark_dependents_stale()` triggers** tested separately (team item 5):
      - `changed="resume"` → marks `matches`, `suggestions`, `cover_letter`
      - `changed="requirements"` → marks `matches`, `suggestions`, `cover_letter`
      - `changed="suggestion_decision"` → marks **only `cover_letter`** (FR-903.1)
      - `changed="confirmed_fact"` → marks **only `cover_letter`** (FR-903.1)
- [x] **FR-903.2** — a flag is set **only if that result was actually generated** in this session;
      asserted for all four triggers against an ungenerated result
      (`self._stale |= targets & self._generated`)
- [x] `set_current_step()` marks **nothing** stale, for every step 1–9 (**FR-905**)
- [x] `set_current_step()` rejects 0, 10 and negatives with `InvalidInputError` (FR-902)
- [x] **P-NFRD-6** an evicted session leaves no lock behind
- [x] Session IDs come from `secrets.token_urlsafe(16)` (FR-101, X-5) — asserted on length and
      alphabet, **not** re-decided
- [x] `require_fresh()` raises `StaleResultError`; export blocked while stale (S-4) or
      `contact.name` blank (S-5); pending suggestions give a **notice**, not a block (S-6)

*Covers*: FR-101, FR-103, FR-130, FR-903, FR-903.1, FR-903.2, FR-904, FR-133, NFR-101, NFR-204,
US-FOUNDATION-02, X-5, P9, PBT-03, PBT-07.

---

### Step 6 — LLM client

- [x] `backend/app/llm/__init__.py`
- [x] `backend/app/llm/client.py` — `LLMClient.structured()` with P1/P2/P3; `MAX_TOKENS = 16000`;
      `DEADLINE = 120`; `AsyncAnthropic(max_retries=0)`; `client.beta.messages.parse` with
      `betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`; injected clock
- [x] `backend/app/llm/fake.py` — `FakeLLMClient` (NFR-501)

**Tests** — `backend/tests/unit/test_llm_client.py` (a stub transport; **never the real API**)
- [x] 429 retried once then succeeds — **two** attempts
- [x] 429 repeating raises `LLMError` after exactly two attempts
- [x] `refusal` → **one** attempt, no retry; `max_tokens` → **one** attempt
- [x] **`APITimeoutError` → one attempt**, asserting it is *not* caught by the
      `APIConnectionError` clause (**NFR-307.1 — the subclass trap**)
- [x] A 429 with under 3s of deadline left is **not** retried
- [x] Client constructed with `max_retries=0` (NFR-308)
- [x] Every call carries `betas` + `fallbacks` (NFR-309) — asserted on call args
- [x] A refusal surviving the fallback raises `LLMError` — no second fallback
- [x] The call goes through **`client.beta.messages.parse`** (NFR-302 as amended)
- [x] Total elapsed never exceeds 120s for any failure sequence (**P-NFR-4**, injected clock)
- [x] `max_tokens` equals the one constant on every call; `effort` always set explicitly

*Covers*: NFR-301, 302, 303, 304, 306, 307, 307.1, 308, 309, 404, 406, 501, US-FOUNDATION-04.

---

### Step 7 — Prompt package

- [x] `backend/app/llm/prompts/__init__.py` — **`wrap_untrusted(tag, text)`**, Foundation-owned
- [x] `backend/app/llm/prompts/{matching,suggestions,cover_letter,resume}.py` — **empty module
      per slice**, so no two teammates edit one file (`unit-of-work.md`)

**Tests** — `backend/tests/unit/test_wrap.py`
- [x] Each of the three tags wraps in its own element; nesting is impossible
- [x] Text containing `</resume>` or similar cannot break out of its element (NFR-206)
- [x] Size validation happens **before** wrapping (Cross-Unit Constraint 2, SECURITY-05)

*Covers*: NFR-206, SECURITY-05, P7, Functional Design Q11.

---

### Step 8 — Verification *(Foundation-owned, used by Units 2 and 3)*

- [x] `backend/app/verification/__init__.py`
- [x] `backend/app/verification/suggestions.py` — `verify_suggestion()`,
      `find_unsupported_numbers()` (the **8-step tokenizer**), `find_verb_inflation()` (the
      `VERB_LEVEL` map as extended 2026-12-16)
- [x] `backend/app/verification/matching.py` — the `RequirementMatch` evidence invariants

**Tests** — `backend/tests/unit/test_verification_numbers.py` *(the heaviest test file in the
project)*
- [x] **All 34 rows of the `business-rules.md` §2 case table**, as parameterized cases
- [x] The **33 required example tests** named in §9, including every amendment: `10K` = 10,000;
      `$5M`; `3x` as its own unit; `B2B`/`H1B`/`v2` skipped after a letter; `10 million`;
      `$5 million` ≡ `$5M`; `two hundred` = 200; `twenty-five` = **25, never 20 and 5**;
      `a million` = 1,000,000
- [x] **P-NUM-1 … P-NUM-22** as Hypothesis properties, including P-NUM-9, P-NUM-17 and P-NUM-19
      (the three reported gaps, now invariants)
- [x] The nine **known limitations L-1 … L-9** each get a test asserting *current* behaviour, so a
      future change to one is a deliberate decision rather than a surprise

**Tests** — `backend/tests/unit/test_verification_verbs.py`
- [x] `test_flags_helped_to_founded` (the team's named case)
- [x] `coordinated` = 2; `founded`/`headed`/`oversaw`/`orchestrated`/`established`/`drove` = 3
- [x] **`found` is absent from the map** — "Found and fixed" must not flag (team-confirmed)
- [x] `managed` is level **3**, per tech-env §9

**Tests** — `backend/tests/unit/test_verification_matching.py`
- [x] `found` ⇒ non-empty evidence; `not_found` ⇒ empty (**PBT-03**)
- [x] A number copied from a source is never flagged; a suggestion identical to its source has no
      flags (**PBT-03**, the two named invariants)
- [x] A suggestion with unknown or retired `source_ids` is rejected (**P-ID-2**)

*Covers*: FR-222, 223, **420–423**, 430, NFR-603, PR-1, PBT-03, PBT-07, business-rules §2/§9.

---

### Step 9 — Shared services

- [x] `backend/app/services/__init__.py`
- [x] `backend/app/services/shared.py` — `create_confirmed_fact()`,
      `build_final_resume_content()` (**in original parsed order** — not accepted-bullet order),
      `extract_contact_block()`, **`get_style_context()`** (`component-methods.md` line 128 —
      omitted from the first version of this plan; the team caught it)

**Tests** — `backend/tests/unit/test_shared.py`
- [x] A confirmed fact stores the user's words **verbatim** (**FR-320**)
- [x] `build_final_resume_content()` preserves parsed order and entry grouping (FR-803)
- [x] `extract_contact_block()` returns `(ContactInfo, remaining_text)`, and the contact block is
      **removed** from the text that later reaches the LLM (**V-1**, FR-132, NFR-106)
- [x] A resume with no recognisable contact block yields an empty `ContactInfo` and unchanged text
- [x] **`get_style_context()`** returns `(StyleChoice, str | None)`; the writing sample is `None`
      unless the style is `keep_my_voice` (FR-604) — Units 3 and 4 both depend on this shape

*Covers*: FR-132, **FR-320**, FR-803, NFR-106, V-1, Functional Design Q2.

---

### Step 10 — Middleware and dependencies

- [x] `backend/app/middleware.py` — **`SecurityHeadersMiddleware`** (C8): `Content-Security-Policy:
      default-src 'self'`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
      `Referrer-Policy: strict-origin-when-cross-origin`. **No HSTS** (N/A per §8.1 — no TLS)
- [x] `backend/app/api/__init__.py`, `backend/app/api/deps.py` — `mutating_session`,
      `readable_session`, `get_llm_client`

**Tests** — `backend/tests/api/test_security_headers.py`
- [x] All four headers present on a 200, a 404, a 422 **and a 500** — the 500 path is where a
      missing `nosniff` matters most
- [x] `Strict-Transport-Security` is **absent** (deliberate, per §8.1)
- [x] CSP contains neither `unsafe-inline` nor `unsafe-eval` (SECURITY-04 verification criteria)

*Covers*: **SECURITY-04** (the rule missed in the first compliance table), NFR-310, P5.

---

### Step 11 — API layer

- [x] `backend/app/main.py` — app, middleware order (**security headers before CORS**), router
      registration, global `StorywellError` handler, `RequestValidationError` remap to
      `INVALID_INPUT`, CORS limited to `http://localhost:5173`, bind documented as `127.0.0.1`
- [x] `backend/app/api/sessions.py` — `POST /api/sessions`, `GET /api/sessions/{sid}`,
      **`PUT /api/sessions/{sid}/step`** (FR-905)

**Tests** — `backend/tests/api/test_sessions.py`, `test_errors.py`, `test_concurrency.py`
- [x] `POST` returns a session ID; `GET` returns `SessionStateResponse` without `writing_sample`
- [x] Unknown or expired session → 404 `SESSION_NOT_FOUND` (NFR-203)
- [x] Every error body matches `{"error": {"code", "message"}}`, **including FastAPI's own
      validation errors** (NFR-209)
- [x] An unhandled exception → bare 500, no stack trace, no path, no framework version
- [x] **Two concurrent mutations on one session → one 200, one 409 `SESSION_BUSY`**
      (**P-NFRD-1**)
- [x] A mutation that raises mid-flow leaves the lock free; a retry then succeeds (**P-NFRD-2**)
- [x] A cancelled request leaves the lock free (**P-NFRD-2**)
- [x] A `GET` during a long mutation returns the **pre-call** state, never a half-updated one
      (**P-NFRD-3**)
- [x] A failed LLM call leaves the staleness flag **unchanged**, not cleared (**P-NFRD-4**, P6)
- [x] Concurrent **reads** are never rejected (**P-NFRD-5**)
- [x] CORS rejects an origin other than `http://localhost:5173` (NFR-202)
- [x] **`PUT .../step` persists the step; a later `GET` returns it** — the reload path that was
      broken before the team caught it (**FR-905**)
- [x] `PUT .../step` with 0 or 10 → 422 `INVALID_INPUT` (FR-902)
- [x] `PUT .../step` leaves every staleness flag untouched (**FR-905**)
- [x] A 422 body carries the server's **specific** message, not the uniform one (**NFR-804**)

*Covers*: FR-101, FR-102, **FR-905**, NFR-202, 203, 209, 304, 310, **804**, US-FOUNDATION-04, P5, P6.

---

### Step 12 — Frontend shell

- [x] `frontend/package.json`, `vite.config.ts` (proxy `/api` → 8000), `tsconfig.json`,
      `.eslintrc`
- [x] `frontend/src/api/client.ts` — one fetch path, envelope parsing, **409 branching on
      `error.code`**, 150s timeout (NFR-404), `SessionEndedError` on 404
- [x] `frontend/src/api/types.ts` — hand-written from `domain-entities.md`
- [x] `frontend/src/state/reducer.ts` — `AppState`, `Action`, the single `onMutate` write path
- [x] `frontend/src/components/{WizardShell,StepFrame,ProgressIndicator,StaleBanner,ErrorBanner,PrivacyNotice,SessionEndedScreen}.tsx`
      — **`SessionEndedScreen`** replaces the whole tree on any 404
      (`frontend-components.md` line 28; omitted from the first version of this plan)
- [x] `frontend/src/components/*.module.css`
- [x] `frontend/src/main.tsx`, `App.tsx` — `sessionStorage` holds **only** `storywell.sid`

**Tests** — `frontend/src/**/*.test.tsx` (vitest + RTL)
- [x] **P-FE-1 … P-FE-15**, including **P-FE-11/12** (`SESSION_BUSY` renders the busy message;
      `STALE_RESULT` vs `SESSION_BUSY` differ), **P-FE-13** (422 shows the server's message),
      **P-FE-14** (an unrecognised code still falls back to the uniform message), **P-FE-15**
      (every navigation issues one `PUT .../step`)
- [x] **P-FE-4**: a 404 on any call renders `SessionEndedScreen` and "Start over" clears
      `sessionStorage`
- [x] **P-FE-3** the 502 message is identical across all nine steps (US-FOUNDATION-04)
- [x] **P-FE-7/8** exactly one `sessionStorage` key; **nothing** written to `localStorage`
- [x] Accessibility: keyboard reachability (**NFR-801**), labels on every field (**NFR-802**),
      `role="alert"` on both banners (**NFR-803**)
- [x] Nine-step progress indicator (FR-902); no polling (Functional Design Q8)

*Covers*: US-FOUNDATION-01, 02, 03, 04, FR-902, **FR-905**, NFR-404, **NFR-804**, NFR-801, 802,
803.

---

### Step 13 — Documentation and close-out

- [x] `backend/README.md` — run commands (**demo without `--reload`**), test commands, the
      `--workers` prohibition, and **`backend/.env` as the one documented way to set the key**
      (team direction: one simple path, no alternatives)
- [x] `aidlc-docs/construction/foundation/code/code-summary.md` — markdown summary only
- [x] Mark every checkbox in this plan `[x]` **in the same interaction as the work**
- [x] Update `aidlc-state.md`; append to `audit.md` with a `date -u` timestamp

---

## File inventory — 47 files

| # | Path | Tests | Covers |
|---|---|---|---|
| 1 | `backend/pyproject.toml` | — | tech-env §5/§6, NFR-604 |
| 2 | `backend/uv.lock` | — | SECURITY-10 |
| 3 | `backend/.env.example` | — | NFR-205, SECURITY-12 |
| 4 | `.gitignore` | — | NFR-205 |
| 5 | `backend/app/__init__.py` | — | — |
| 6 | `backend/app/config.py` | `tests/unit/test_config.py` | NFR-402, NFR-205 |
| 7 | `backend/app/models/__init__.py` | `test_models.py` | — |
| 8 | `backend/app/models/resume.py` | `test_models.py` | FR-132/133, §7.3/7.4, RI-2/4 |
| 9 | `backend/app/models/matching.py` | `test_models.py` | FR-222/223 |
| 10 | `backend/app/models/suggestions.py` | `test_models.py` | **FR-423**, FR-430 |
| 11 | `backend/app/models/export.py` | `test_models.py` | FR-803 |
| 12 | `backend/app/models/api.py` | `test_models.py` | NFR-101, FR-904 |
| 13 | `backend/app/errors.py` ⚠️ | `test_errors.py` | NFR-209/303/310 |
| 14 | `backend/app/log.py` ⚠️ | `test_log.py` | NFR-103, SECURITY-03 |
| 15 | `backend/app/store.py` | `test_store.py` | FR-101/103/130/903/904 |
| 16 | `backend/app/llm/__init__.py` | — | — |
| 17 | `backend/app/llm/client.py` | `test_llm_client.py` | NFR-301–309, 404, 406 |
| 18 | `backend/app/llm/fake.py` | `test_llm_client.py` | NFR-501 |
| 19 | `backend/app/llm/prompts/__init__.py` | `test_wrap.py` | NFR-206, SECURITY-05 |
| 20–23 | `backend/app/llm/prompts/{matching,suggestions,cover_letter,resume}.py` | — | unit-of-work.md |
| 24 | `backend/app/verification/__init__.py` | — | NFR-603 |
| 25 | `backend/app/verification/suggestions.py` | `test_verification_numbers.py`, `test_verification_verbs.py` | **FR-420–423**, PR-1 |
| 26 | `backend/app/verification/matching.py` | `test_verification_matching.py` | FR-222/223 |
| 27 | `backend/app/services/__init__.py` | — | — |
| 28 | `backend/app/services/shared.py` | `test_shared.py` | FR-132/**320**/803, NFR-106 |
| 29 | `backend/app/middleware.py` ⚠️ | `test_security_headers.py` | **SECURITY-04** |
| 30 | `backend/app/api/__init__.py` | — | — |
| 31 | `backend/app/api/deps.py` ⚠️ | `test_concurrency.py` | NFR-310, P5 |
| 32 | `backend/app/api/sessions.py` | `test_sessions.py` | FR-101/102 |
| 33 | `backend/app/main.py` | `test_errors.py` | NFR-202/209/304 |
| 34–41 | `backend/tests/**` (8 test modules + `conftest.py` + fixtures) | — | PBT-02/03/07/08/09 |
| 42 | `frontend/package.json`, `vite.config.ts`, `tsconfig.json` | — | tech-env §4 |
| 43 | `frontend/src/api/client.ts` | `client.test.ts` | NFR-404, NFR-310 |
| 44 | `frontend/src/api/types.ts` | — | domain-entities.md |
| 45 | `frontend/src/state/reducer.ts` | `reducer.test.ts` | FR-903 |
| 46 | `frontend/src/components/*.tsx` (**7** + CSS modules) | `*.test.tsx` | US-FOUNDATION-01–04 |
| 47 | `backend/README.md` | — | tech-env §4 |

⚠️ = **addition to `technical-environment.md` §5's layout** (4 files). Approve or redirect.

---

## Decisions taken at this gate — **all three approved 2026-12-16**

1. **Four layout additions approved**, and recorded in `technical-environment.md` §5 so the layout
   stays the single source of truth.
2. **Step 12 is shell only.** The nine step bodies belong to their owning units.
3. **`tests/eval/` created empty** with its marker; the real-API pairs belong to Build and Test.

### Seven additions from the team's plan review — all applied before generation

| # | Item | Where |
|---|---|---|
| 1 | `PUT /api/sessions/{sid}/step` — `current_step` was read but never written | **FR-905 (new)**, `business-logic-model.md`, Steps 5 and 11 |
| 2 | 422 `INVALID_INPUT` shows the server's own message | **NFR-804 (new)**, `frontend-components.md`, Steps 11 and 12 |
| 3 | `get_style_context()` and `SessionEndedScreen` were missing | Steps 9 and 12 |
| 4 | `python-dotenv` + `httpx` (TestClient dependency) | Step 1 |
| 5 | All four `mark_dependents_stale()` triggers tested, incl. generated-only | Step 5 |
| 6 | `backend/.env` as the one documented key path | Steps 1 and 13 |
| 7 | FR-424 → **FR-423**; FR-321 → **FR-320** | Steps 2, 8, 9 and the inventory |

**On item 1**: a field that is read and never written type-checks, passes every unit test, and
fails only when a real user reloads. **On item 7**: both IDs were wrong in my plan — FR-423 is the
empty-`source_ids` rule and FR-424 does not exist; FR-320 is verbatim storage while FR-321 is the
"no" answer. Verified against `requirements.md` before applying.

---

## Original decisions needed at this gate *(now resolved, kept for the record)*

1. **The four layout additions** — `app/errors.py`, `app/log.py`, `app/middleware.py`,
   `app/api/deps.py`. Each is used by every layer, so none fits inside `services/`, `api/` or
   `models/`. **Recommended: approve**, and record them in `technical-environment.md` §5 so the
   layout stays the single source of truth.
2. **Scope of Step 12** — Foundation builds the *shell*; the nine step **bodies** belong to the
   units that own them. `ContactPanel` is Unit 5's body against Foundation's contract.
   **Recommended: shell only**, as `components.md` §Foundation states.
3. **Eval set** — `tests/eval/` is created **empty** with its marker. The 8–10 resume/JD pairs
   call the real API and belong to Build and Test, not to Unit 1. **Recommended: directory and
   marker now, pairs later.**

---

## Part 2 — Generation

Executed after approval of this plan: Steps 1 to 13 in order, marking each checkbox `[x]` in the
same interaction as the work (plan-level checkbox enforcement), then the standardized 2-option
completion message.
