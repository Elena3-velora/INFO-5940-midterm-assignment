# Integration Test Instructions

## Purpose
Storywell has six units but one process: the units are Python modules and React screens, not
separate services. Integration therefore means two things:
1. **Unit to unit inside the backend, through the real HTTP routes.** The API tests drive the
   FastAPI app with `TestClient` and a `FakeLLMClient`, so each route's output feeds the next
   unit exactly as in the product.
2. **Frontend to backend through the Vite proxy, with the real model.** Four scripted
   walkthroughs send the same requests the screens send to the live servers.

## Scenarios

| Scenario | Units | Covered by |
|---|---|---|
| Resume parse → review corrections → entries used downstream | Foundation → Resume Pipeline | `tests/api/test_resume.py`; `walkthrough.py` |
| JD → requirements → matching → questions → confirmed facts | Resume Pipeline → JD & Matching | `tests/api/test_requirements.py`; `walkthrough.py` |
| Matches and facts → suggestions → accept, reject, edit; a re-run marks later results stale | JD & Matching → Suggestions & Verification | `tests/api/test_suggestions.py`; `walkthrough_suggestions.py` |
| Accepted content and facts → cover letter → edit; stale and flagged letters | Suggestions → Cover Letter | `tests/api/test_cover_letter.py`; `walkthrough_cover_letter.py` |
| Final content → export preview → DOCX, PDF, ZIP; block reasons | All → Export | `tests/api/test_export.py`; `walkthrough_export.py` |
| Error envelope, security headers, one request at a time per session | Foundation, every route | `test_errors.py`, `test_security_headers.py`, `test_concurrency.py` |

## Run

### 1. API tests (no key, no network)
```bash
cd backend
uv run pytest tests/api
cd ..
```

### 2. Live walkthroughs (real API key in `backend/.env`; costs a few cents each)
Start both servers as in README §5: backend in terminal 1 (wait for
`Application startup complete`), frontend in terminal 2. Then, in a third terminal from the
repository folder:
```bash
cd backend
uv run python -m tests.eval.walkthrough
uv run python -m tests.eval.walkthrough_suggestions
uv run python -m tests.eval.walkthrough_cover_letter
uv run python -m tests.eval.walkthrough_export
cd ..
```
**Start Vite with `npm run dev -- --host 127.0.0.1` for the three proxy walkthroughs.** They call
`http://127.0.0.1:5173`, but plain `npm run dev` can listen on `localhost` resolved to IPv6 only
(seen on 2026-12-17 with Node 25), which refuses an IPv4 connection. The browser at
`http://localhost:5173` is not affected.

`walkthrough.py` talks to the backend on port 8000 directly. The other three go through the
Vite proxy on port 5173, as the browser does. Each one prints PASS or FAIL per check and a total.
Some checks depend on what the model writes, for example whether any paragraph gets a flag.
When the model writes nothing to check, those checks print that they were not exercised, so they
neither pass nor fail.

### 3. Clean up
Stop both servers with `Ctrl+C`. Nothing is written to disk except by
`tests.eval.save_sample_exports`, which writes to the git-ignored `exports/` folder.
