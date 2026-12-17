# Unit Test Execution

## Run the unit tests
From the repository folder. No API key and no network are needed: every LLM call in these tests
goes to `FakeLLMClient` (NFR-501).

```bash
cd backend
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy app
cd ../frontend
npm test
npm run lint
npm run typecheck
cd ..
```

What each covers:

| Command | Covers |
|---|---|
| `uv run pytest` | Backend unit tests (`tests/unit`) and API tests (`tests/api`). The opt-in `eval` tests that call the real API are deselected by default |
| `uv run ruff check .` / `ruff format --check .` | Lint and formatting (NFR-503) |
| `uv run mypy app` | Static types for the backend (NFR-503) |
| `npm test` | Vitest + React Testing Library: the API client and every wizard screen (NFR-507) |
| `npm run lint` / `npm run typecheck` | ESLint and `tsc --noEmit` (NFR-503) |

Coverage (NFR-502, at least 80% for `app/services` and `app/verification`):
```bash
cd backend
uv run pytest --cov=app --cov-report=term
cd ..
```

### Other Node versions
To run the frontend tests on a specific Node version without installing it, from `frontend/`:
```bash
npx -y node@20 node_modules/vitest/vitest.mjs run
```
Replace `20` with `22`, `24` or `26`.

## Property-based tests (PBT-08)
The backend has 90 Hypothesis properties in 31 test files, and they run inside `uv run pytest`.
- **Shrinking** is never disabled. A failure prints the smallest failing input it found.
- **Replay**: `tests/conftest.py` loads a profile with `print_blob=True`, so every failure also
  prints `You can reproduce this test case by temporarily adding @reproduce_failure(...)`. Paste
  that decorator on the test to replay the exact case. To replay a whole run, use
  `uv run pytest --hypothesis-seed=<n>`. Hypothesis also keeps failing examples in
  `backend/.hypothesis/` (git-ignored), which replay first on the next run.
- **CI**: there is no CI service for the MVP (NFR-508). This part of PBT-08 is waived with a
  documented reason (requirements.md §8.2, C1 = A). The properties run on every local
  `uv run pytest`.
- Added at Build and Test, 2026-12-17. Before this, a failure printed only the shrunk input and no
  seed or replay line, although requirements.md §8.2 said a seed was printed. That was checked
  with a deliberately failing property and fixed in `tests/conftest.py`.

## Review the results
- pytest ends with `N passed, M deselected`. The `M` deselected tests are the opt-in real-API
  `eval` tests.
- Vitest ends with `Test Files 14 passed (14)` and the test count.
- Every lint and type command exits 0 and reports no errors.

## Fix a failing test
Read the assertion message first. Many tests here check a contract value exactly. Fix the code
when it broke the contract. Change the test only when the design document changed first
(standing rule 2). Then run the whole suite again, not just the one file.
