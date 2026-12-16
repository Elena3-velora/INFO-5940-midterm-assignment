"""Configuration, loaded from backend/.env (NFR-205, NFR-402).

`backend/.env` is the single documented way to supply the API key. It is
git-ignored; only `.env.example`, with an empty value, is committed.

The key is never logged, never returned in a response, and never printed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# backend/.env — one documented path, no alternatives.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# NFR-402: the budget fallback is a config change, not a code change.
DEFAULT_MODEL = "claude-opus-5-5"

# NFR-201: loopback only. The server must not be reachable from other machines.
HOST = "127.0.0.1"
PORT = 8000

# NFR-202: the Vite dev server is the only permitted origin.
ALLOWED_ORIGINS = ["http://localhost:5173"]

# FR-103: sessions expire after 2 hours of inactivity.
SESSION_TTL_SECONDS = 2 * 60 * 60


@dataclass(frozen=True)
class Settings:
    """Runtime settings. `api_key` is read on demand and never stored in a log."""

    llm_model: str
    session_ttl_seconds: int = SESSION_TTL_SECONDS

    @property
    def api_key(self) -> str | None:
        """Read the key at call time so it is never captured in a repr."""
        return os.environ.get("ANTHROPIC_API_KEY") or None

    def __repr__(self) -> str:  # pragma: no cover - defensive
        # Never let a Settings repr carry the key into a log or traceback.
        return (
            f"Settings(llm_model={self.llm_model!r}, "
            f"session_ttl_seconds={self.session_ttl_seconds})"
        )


settings = Settings(llm_model=os.environ.get("LLM_MODEL", DEFAULT_MODEL))
