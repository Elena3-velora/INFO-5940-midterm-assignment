# Build Instructions

Storywell is a local, single-user web app: a FastAPI backend and a React + Vite frontend. There is
no deployable artifact. "Building" means installing the locked dependencies and, for the frontend,
producing a production bundle with `npm run build`, which also type-checks. The README §5 has the
same steps for a teammate; this page adds what a check of the build looks at.

## Prerequisites
- Git, Node.js 20 or newer with npm, and `uv` (it downloads Python 3.12 if it is missing).
- An Anthropic API key, for running the app and the opt-in real-API checks only. The build and
  every default test need no key and no network (NFR-501).
- Tested on macOS (Darwin, arm64). Frontend tests passed on Node 20.20.2, 22.24.0, 24.24.0 and
  26.15.0.

## Build Steps

### 1. Install dependencies (from the repository folder)
```bash
cd backend
uv sync --extra dev
cp .env.example .env
cd ../frontend
npm ci
cd ..
```
`uv sync` installs from `uv.lock`; `npm ci` installs from `package-lock.json` and fails if the lock
file and `package.json` disagree (SECURITY-10, NFR-604).

### 2. Configure the environment
Put the key in `backend/.env` (`ANTHROPIC_API_KEY=...`). This is the only supported place. The file
is git-ignored, and the app never prints or logs the key (NFR-205). `LLM_MODEL` chooses the model
(`claude-opus-5-5` by default, `claude-sonnet-5-5` to save cost).

### 3. Build
```bash
cd frontend
npm run build
cd ..
```
Runs `tsc -b`, then `vite build`, and writes `frontend/dist/` (git-ignored). The backend has no
build step. It runs from source with `uv run uvicorn ...` (README §5).

### 4. Verify the build
- `npm run build` exits 0 and prints the `dist/assets/*.js` and `*.css` sizes.
- From `backend/`, `uv lock --check` exits 0, so the lock file matches `pyproject.toml`.
- Start both servers (README §5, backend first). `http://localhost:5173` returns the page, and
  `POST /api/sessions` through the Vite proxy returns 201.

## Troubleshooting

### `uv: command not found`
Install uv (README §5) and open a new terminal. If uv is installed but not on PATH, the backend's
tools can be run directly from `backend/.venv/bin/` once `uv sync` has run.

### The page says it cannot reach the server
The backend is not running yet, or it is still starting. Start it first and wait for
`Application startup complete`. During this check, a request sent before that line returned 500
from the Vite proxy (ECONNREFUSED), and the same request succeeded once the backend was up.

### Dependency errors
Do not `pip install` packages by hand, because that bypasses the lock. Delete `backend/.venv` or
`frontend/node_modules` and repeat step 1.
