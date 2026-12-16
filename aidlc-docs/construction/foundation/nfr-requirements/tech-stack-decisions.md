# Tech Stack Decisions: Unit 1 — Foundation (binding on all six units)

**Stage**: CONSTRUCTION — NFR Requirements
**Scope**: **EXECUTED ONCE, BINDING ON ALL SIX UNITS** (2026-12-16 workflow amendment)
**Date**: 2026-12-16

---

## 1. Standing position: the stack was already chosen

Every framework, library, package manager and model was fixed in `technical-environment.md`
before Construction began, and `requirements.md` NFR-701 makes the prohibition list a
requirement. **That is the team's own stated reason for consolidating the NFR stages into one
pass**, so this document records decisions and their sources rather than re-opening them.

Three kinds of entry appear below:

| Marker | Meaning |
|---|---|
| **Fixed** | Decided in an approved document. Recorded, not re-decided. |
| **Decided here** | Genuinely open before this stage; settled by the team's answers. |
| **Verified** | A claim about SDK or model behaviour that was checked against primary sources, because a design depends on it being true. |

---

## 2. Fixed choices

### Languages and tooling

| Area | Choice | Source |
|---|---|---|
| Backend language | Python 3.12+, type hints on all public functions | tech-env §1, NFR-601 |
| Backend packaging | `uv` only; `pyproject.toml`; `uv.lock` committed | tech-env §1, NFR-604 |
| Frontend language | TypeScript strict; no `.js` in `frontend/src` | tech-env §1, NFR-601 |
| Frontend runtime | Node.js 22 LTS, `npm`, `package-lock.json` committed | tech-env §1, NFR-604 |
| Lint / format / types | `ruff`, `mypy`, `eslint`, `tsc --noEmit` — no errors | tech-env §6, NFR-503 |

### Backend libraries

| Library | Purpose | Source |
|---|---|---|
| FastAPI | REST API under `/api`; handlers carry no business logic | tech-env §2, NFR-602 |
| Pydantic v2 | Request/response models and LLM output schemas | tech-env §2 |
| `anthropic` | All LLM calls — **only** in `app/llm/client.py` | tech-env §2, NFR-301 |
| `pdfplumber` | PDF text layer | tech-env §2 |
| `python-docx` | Read DOCX, write DOCX export | tech-env §2 |
| `fpdf2` | Write PDF export | tech-env §2 |
| `uvicorn` | Local ASGI server, `127.0.0.1` only | tech-env §4, NFR-201 |
| `python-multipart` | File uploads | tech-env §2 |
| `python-dotenv` | Load `backend/.env` | tech-env §2, NFR-205 |

### Frontend libraries

| Library | Purpose | Source |
|---|---|---|
| React 19 + Vite | SPA, dev server on `localhost:5173` | tech-env §2, §4 |
| Native `fetch` | Wrapped in `src/api/client.ts` — the only module calling it | tech-env §2 |
| `useState` / `useReducer` | UI state; **no global state library** | tech-env §2, NFR-701 |
| Plain CSS modules | Styling; **no UI kit** | tech-env §2, NFR-701 |

### Testing

| Area | Choice | Source |
|---|---|---|
| Backend | `pytest`, `pytest-asyncio`, FastAPI `TestClient` | tech-env §6 |
| Properties | **Hypothesis with pytest** — PBT-09's recommended Python framework | requirements.md §8.2 |
| Coverage | ≥ 80% on `app/services` and `app/verification` | NFR-502 |
| Frontend | `vitest` + React Testing Library | NFR-507 |
| Eval | `pytest -m eval`, 8–10 resume/JD pairs, real API, run manually | NFR-505 |
| CI | **None.** PBT-08's CI sub-requirement waived with documented justification | NFR-508 |

### Not used, and why

Nineteen prohibitions are listed in tech-env §7 and bound by NFR-701. The four that a developer
is most likely to reach for mid-build:

| Tempting | Prohibited because | Use instead |
|---|---|---|
| SQLite "just for sessions" | No accounts, no saved history (NFR-105) | In-memory `SessionStore` with TTL |
| `requests` in a service | Blocks the async event loop | `httpx`, and only in tests |
| A temp file for the DOCX export | Resume content is personal data (NFR-102) | `BytesIO` — Cross-Unit Constraint 3 |
| Zustand for wizard state | Unneeded at this state size | One `useReducer` in `App` |

---

## 3. Model configuration

| Item | Value | Status |
|---|---|---|
| Provider | Anthropic Claude API (hosted) | **Fixed** — tech-env §3 |
| Primary model | **`claude-opus-5-5`** | **Fixed** — NFR-402 |
| Budget fallback | `claude-sonnet-5-5` via the `LLM_MODEL` config value | **Fixed** — NFR-402 |
| Structured output | **`client.beta.messages.parse(..., output_format=<PydanticModel>)`** | **Verified** — §4, amended by the refusal-fallback row below |
| Effort | Per call: `medium` extraction/matching, `high` rewriting/cover letters | **Fixed** — NFR-306; table in `nfr-requirements.md` Constraint 1 |
| `max_tokens` | **16,000, one named constant, every call** | **Decided here** — NFR-406 |
| Per-call deadline | **120 seconds total, including retry** | **Decided here** — NFR-404 |
| SDK retries | **`max_retries=0`** | **Decided here** — NFR-308 |
| Application retry | **One, on transient errors only** | **Decided here** — NFR-307 |
| Refusal fallback | Server-side `fallbacks="default"` with `betas=["server-side-fallback-2026-07-01"]`, on the **beta** `parse` method | **Adopted** — NFR-309, 2026-12-16 |
| Streaming | **Not used.** `parse()` is non-streaming; 16,000 `max_tokens` is the documented safe ceiling for non-streaming requests | **Decided here** |

### Why effort must be set explicitly, not left to default

**On `claude-opus-5-5` the default effort is `medium`**, where Claude Opus 5 defaulted to `high`.
NFR-306 requires `high` for rewriting and cover letters, so those two calls must pass it
explicitly or they will silently run a level below the requirement. The reference client in
tech-env §9 defaults its parameter to `"medium"`, which matches NFR-306's extraction case; the
two `high` call sites are Unit 3's `generate_suggestions()` and Unit 4's
`draft_cover_letter()`.

---

## 4. Verified claims

Four claims underpin §3's decisions. Each was checked against a primary source rather than
assumed, because a wrong one changes the design.

| # | Claim | Verified against | Result |
|---|---|---|---|
| 1 | The SDK's `max_retries` defaults to **2**, and it retries **timeouts** as well as transient errors | Anthropic SDK client-config reference | **Confirmed.** Wall clock can reach `timeout × (max_retries + 1)` — the basis for NFR-308 |
| 2 | `APITimeoutError` is a **subclass of** `APIConnectionError` | `anthropic-sdk-python`, `src/anthropic/_exceptions.py` | **Confirmed.** Chain: `APITimeoutError → APIConnectionError → APIError → AnthropicError`. A "retry on connection errors" predicate catches timeouts unless the subclass is excluded first — the basis for NFR-307.1 |
| 3 | On `claude-opus-5-5` thinking is **always on** and **counts toward `max_tokens`** | Claude Opus 5.5 model documentation and migration guide | **Confirmed.** `{type: "disabled"}` and `budget_tokens` both return 400 at every effort level; thinking tokens count toward `max_tokens` even though their text is not returned under the default `display: "omitted"` — the basis for NFR-406 |
| 4 | `client.messages.parse(..., output_format=Model)` is the current shape, not a deprecated one | Anthropic Python SDK structured-output reference | **Confirmed.** The deprecation applies to `output_format` on `messages.create()`, which this project does not use |
| 5 | `betas` and `fallbacks` exist on `client.beta.messages.parse` | `src/anthropic/resources/beta/messages/messages.py` | **Confirmed.** It accepts `betas`, `fallbacks`, `output_format`, `output_config`, `max_tokens` and `timeout` |
| 6 | `betas` and `fallbacks` do **not** exist on `client.messages.parse` | `src/anthropic/resources/messages/messages.py` | **Confirmed.** Neither appears in its parameter list. The team raised this; it is why NFR-302 was amended to the beta method and why `technical-environment.md` §3 and §9 changed |

Claim 4 was checked because the overview documentation describes `output_format` as deprecated,
which could have been read as invalidating tech-env §9's reference code and NFR-302. It does not:
`.parse()` keeps the parameter. Recorded so the same alarm is not raised again in a later unit.

Claims 1, 2 and 3 all originated with the **team**, in their answers to Questions 1, 3 and 4.
All three were correct, and two of them corrected recommendations in the plan that would
otherwise have shipped: a 60-second timeout that could not accommodate a retry inside the
client's 90-second limit, and a 4,000-token cover-letter ceiling that would have truncated
`effort="high"` output mid-sentence.

---

## 5. Deliberate non-adoptions

Features available on this model and SDK that this project does **not** use, each with its
reason — recorded so a later reader does not read the absence as an oversight.

| Feature | Not used because |
|---|---|
| Streaming | The `parse()` methods are non-streaming and NFR-302 mandates one of them. 16,000 `max_tokens` sits inside the safe non-streaming range. |
| Prompt caching | Each session sends a different resume and JD, so there is no stable prefix to cache across calls. Within one session, calls differ by system prompt and schema. |
| Message Batches | Interactive flow; NFR-401 is a latency target, and batches trade latency for cost. |
| Fast mode | Doubles the per-token price for throughput this product does not need; NFR-401's budget is already met. |
| Task budgets | Designed for agentic loops. Storywell makes single, independent structured calls (NFR-405). |
| Tool use | No tool-calling anywhere. The LLM proposes text; deterministic code verifies (PR-1). |
| Managed Agents | No agent loop. Every call is one request, one structured response. |
| Files API | Uploads are parsed locally by `pdfplumber` / `python-docx` and never sent as files; only extracted text reaches a prompt, and never the contact block (NFR-106). |
| Compaction / context editing | No multi-turn conversation state. Each call is independent. |

The last two are privacy-relevant, not merely architectural: the Files API would place resume
documents on Anthropic infrastructure, and conversation state would retain resume text across
calls. Both are incompatible with NFR-101's in-memory-only rule, and neither is needed.

---

## 6. Configuration surface

One `app/config.py`, read from `backend/.env` via `python-dotenv`.

| Setting | Default | Notes |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Required. Git-ignored; only `.env.example` with an empty value is committed. **Never logged or returned** (NFR-205). |
| `LLM_MODEL` | `claude-opus-5-5` | The one value to change for the NFR-402 budget switch |
| `LLM_TIMEOUT_SECONDS` | `120` | NFR-404 |
| `LLM_MAX_TOKENS` | `16000` | NFR-406 — the single named constant |
| `SESSION_TTL_HOURS` | `2` | FR-103 |
| `CORS_ORIGIN` | `http://localhost:5173` | NFR-202 — exact origin, wildcards prohibited |

`LLM_TIMEOUT_SECONDS` and `LLM_MAX_TOKENS` are configuration rather than literals so the team can
act on their own planned measurement — timing every flow against the real API before Build and
Test — without editing code under deadline pressure.

### Authentication for local development

Each teammate needs their own credential.

**AMENDED 2026-12-16 (team's instruction, code-plan review and code review): `backend/.env` is the
only documented path.** This section previously offered a browser sign-in (`ant auth login`) as an
alternative. Two documented paths meant two ways for a teammate's setup to be wrong and two things
for the README to explain, for no gain on a local-only app. One path it is:

- `ANTHROPIC_API_KEY=...` in `backend/.env`, read by `python-dotenv` in `app/config.py` and picked
  up by the zero-argument `anthropic.AsyncAnthropic()` constructor that tech-env §9 specifies.

Each teammate runs this themselves. **No key is ever pasted into a document, a prompt, a commit,
or this repository** (NFR-205); `.env` stays in `.gitignore` and only `.env.example` is
committed.
