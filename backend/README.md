# Storywell — backend

FastAPI backend. Local only: the server binds to `127.0.0.1` and is not reachable
from other machines (NFR-201).

## Setup

```bash
cd backend
uv venv --python 3.12
uv sync --extra dev         # installs the exact versions in uv.lock
cp .env.example .env        # then put your key in .env
```

`backend/.env` is **the one way to supply the API key**. It is git-ignored; only
`.env.example`, with an empty value, is committed. The key is never logged, never
returned in a response, and never printed (NFR-205, SECURITY-12).

```
ANTHROPIC_API_KEY=your-key-here
LLM_MODEL=claude-opus-5-5
```

`LLM_MODEL` is the budget switch (NFR-402): set it to `claude-sonnet-5-5` to cut
cost without touching code.

## Running

Two commands. **The demo command omits `--reload` on purpose:** session state
lives in memory in a single process, so a file save during a demo would restart
the server and drop the session mid-wizard.

| Use | Command |
|---|---|
| **Demo** | `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` |
| **Development** | `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload` |

**Never add `--workers`.** The session store is an in-process dict, so a second
worker process would serve requests for sessions it has never seen and 404 at
random. A single worker is load-bearing, not a default.

The frontend runs separately: `cd ../frontend && npm run dev` (port 5173, proxies
`/api` to port 8000).

## Tests

```bash
uv run pytest              # the whole suite; no API key, no network
uv run pytest --cov=app    # with coverage
uv run ruff check . && uv run ruff format --check .
uv run mypy app
```

Unit and API tests use `FakeLLMClient` and never call the real API. The
truthfulness evaluation in `tests/eval/` is opt-in and **does** call the real
API — it is excluded by default and runs only with `uv run pytest -m eval`.

There is no CI service for the MVP. Run the four commands above locally before
opening a pull request.

## Layout

```
app/
  main.py          FastAPI app, middleware order, global error handlers
  config.py        settings from backend/.env
  errors.py        the StorywellError hierarchy
  log.py           LogEvent enum + log_event()
  middleware.py    SecurityHeadersMiddleware (SECURITY-04)
  store.py         SessionState, SessionStore, per-session locks
  models/          Pydantic models - the single source of truth for every type
  api/             route handlers only; deps.py holds the session dependencies
  llm/             client.py is the ONLY module importing anthropic (NFR-301)
  llm/prompts/     wrap_untrusted() plus one empty module per unit
  verification/    deterministic truthfulness checks, isolated per NFR-603
  services/        shared.py (Foundation), resume.py + grouping.py (Unit 5),
                   matching.py + follow_up.py (Unit 2)
```

## Routes

| Method | Path | Owner | Notes |
|---|---|---|---|
| POST | `/api/sessions` | Foundation | Creates a session; the ID is its only credential |
| GET | `/api/sessions/{sid}` | Foundation | The single read model |
| PUT | `/api/sessions/{sid}/step` | Foundation | FR-905; marks nothing stale |
| POST | `/api/sessions/{sid}/resume` | **Unit 5** | Multipart: `file` *or* `text`. One LLM call. **Replaces** any previous resume and retires its IDs |
| PATCH | `/api/sessions/{sid}/items` | **Unit 5** | FR-130, FR-134 corrections. All or nothing |
| PATCH | `/api/sessions/{sid}/contact` | **Unit 5** | FR-133. Marks nothing stale |
| POST | `/api/sessions/{sid}/jd` | **Unit 2** | One LLM call. JD ≤ **15,000** chars; returns ≤ **20** requirements. **Replaces** requirements, matches and questions; keeps facts |
| PATCH | `/api/sessions/{sid}/requirements` | **Unit 2** | Edit batch. Every index is resolved against the list **as it was before the batch**. All or nothing. Requirement ≤ **300** chars, list ≤ **20**, no duplicates |
| POST | `/api/sessions/{sid}/requirements/match` | **Unit 2** | One LLM call. Button-driven, never automatic. On success retires the old questions and marks suggestions and the cover letter stale |
| POST | `/api/sessions/{sid}/questions` | **Unit 2** | One LLM call — **or none**, when no gap needs asking about. Button-driven |
| POST | `/api/sessions/{sid}/questions/{qid}/answer` | **Unit 2** | `answer` / `no` / `skip`. Answer ≤ **1,000** chars. Only `answer` creates a fact. Never changes a match status |
| POST | `/api/sessions/{sid}/facts` | **Unit 2** | FR-330. Foundation's service unchanged; `requirement` is optional, so a suggestion-screen fact carries none |

Every route in this table returns `SessionStateResponse`, so the browser stores
one shape and a reload never loses `entries`, `grouping_failed` or `questions`.

### Uploads

A file arrives as a multipart `UploadFile` and stays a `BytesIO`. It never
enters a Pydantic model, because that would materialise the file into a second
place NFR-102 then has to cover. `ResumeUpload` in `models/resume.py` therefore
has a `text` field and no bytes field — deliberately.

The browser must **not** set `Content-Type` on a multipart request: it sets it
itself, with the boundary the server needs. `frontend/src/api/client.ts` omits
the header when the body is `FormData`.

## What Foundation owns

Five other units build against these, so changing a signature here breaks
someone else's work:

- `SessionState` / `SessionStore` — including the staleness rules (FR-903)
- the Pydantic model set
- `LLMClient.structured()` and `FakeLLMClient`
- `wrap_untrusted()` — the only sanctioned wrapper (NFR-206)
- `verification/` — `verify_suggestion()` and the matching invariants
- `services/shared.py`
- the `StorywellError` hierarchy and the `{"error": {code, message}}` envelope
- `log_event()` and the `LogEvent` vocabulary

### Rules every unit inherits

- All session writes happen **after** the LLM call returns, in one synchronous
  block with no `await` between the first write and the last (NFR-310)
- Mutating endpoints use `Depends(mutating_session)`; reads use
  `Depends(readable_session)`
- No module besides `app/llm/client.py` imports `anthropic`
- One LLM call per flow — no per-item fan-out (NFR-405)
- `effort` set explicitly per call; the default is `medium`, so `high` is never
  inherited (NFR-306)
- Untrusted text goes through `wrap_untrusted()`, after size validation
- No `print()` — diagnostics go through `log_event()`
- No file paths and no temp files: `BytesIO` only (NFR-102)
- New error codes subclass `StorywellError` with a `SCREAMING_SNAKE` code
