"""FastAPI application.

Run from backend/:
  demo         uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
  development  uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

Never add --workers: the session store is an in-process dict, so a second worker
would serve requests for sessions it has never seen and 404 at random.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import cover_letter, export, facts, requirements, resume, sessions, suggestions
from app.config import ALLOWED_ORIGINS
from app.errors import InvalidInputError, StorywellError
from app.middleware import SECURITY_HEADERS, SecurityHeadersMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="Storywell", version="0.1.0", docs_url=None, redoc_url=None)

# Registered BEFORE CORS so the headers reach error responses too - including the
# 500 path, which is exactly where a missing nosniff matters.
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,  # NFR-202: the Vite dev server, and nothing else
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH"],
    allow_headers=["Content-Type"],
)

app.include_router(sessions.router)
app.include_router(resume.router)
app.include_router(requirements.router)
app.include_router(facts.router)
app.include_router(suggestions.router)
app.include_router(cover_letter.router)
app.include_router(export.router)


def _envelope(code: str, message: str, status: int) -> JSONResponse:
    """Build the one error body - and attach SECURITY-04's headers to it.

    The headers are set here as well as in SecurityHeadersMiddleware because
    Starlette's ServerErrorMiddleware sits OUTSIDE user middleware: a response
    produced by the Exception handler never passes back through
    SecurityHeadersMiddleware, so a 500 would otherwise ship bare. Attaching
    them at the single point where every error body is constructed covers every
    handler without repeating the dict in each one.
    """
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message}},
        headers=dict(SECURITY_HEADERS),
    )


@app.exception_handler(StorywellError)
async def storywell_error_handler(_request: Request, exc: StorywellError) -> JSONResponse:
    """Every deliberate error, in the one envelope."""
    return _envelope(exc.code, exc.public_message, exc.http_status)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    """Remap FastAPI's own validation errors into the same envelope.

    FastAPI's default {"detail": [...]} body both breaks the contract and echoes
    internal field paths, which NFR-209 forbids. The field paths are dropped
    deliberately: they name internal model attributes, not anything the user
    typed.
    """
    return _envelope(
        InvalidInputError.code,
        "That request could not be processed. Please check the values and try again.",
        422,
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
    """Anything unanticipated becomes a bare 500 with no detail (NFR-209).

    No stack trace, no internal path, no framework version.
    """
    return _envelope("INTERNAL_ERROR", "Something went wrong.", 500)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
