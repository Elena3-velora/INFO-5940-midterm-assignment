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
  services/        shared.py now; one module per unit as they are built
```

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
