"""POST /api/sessions/{sid}/facts (FR-330).

Owned by Unit 2 and SHARED WITH UNIT 3: the suggestions screen's "this is true,
let me confirm it" control posts here. `unit-of-work.md` lists this file under
Unit 2, and ownership was confirmed by the 2026-12-16 transfer out of Foundation.

Calls Foundation's create_confirmed_fact() unchanged. `requirement` is left at
its default of None here: a fact raised from a flagged suggestion is linked to a
suggestion, not to a JD requirement, which is exactly why that parameter is
optional.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import mutating_session
from app.models import SessionStateResponse
from app.services.shared import create_confirmed_fact
from app.store import SessionState

router = APIRouter(prefix="/api/sessions", tags=["facts"])

#: A6 / SECURITY-05, the same cap an answer to a follow-up question gets.
MAX_ANSWER_CHARS = 1_000


class FactInput(BaseModel):
    """What the suggestions screen sends (FR-330)."""

    question: str = Field(max_length=500)
    answer: str = Field(max_length=MAX_ANSWER_CHARS)


@router.post("/{session_id}/facts", response_model=SessionStateResponse)
async def create_fact(
    session: Annotated[SessionState, Depends(mutating_session)],
    body: FactInput,
) -> SessionStateResponse:
    """FR-330. No LLM call. The answer is stored byte-identically (A4)."""
    create_confirmed_fact(session, question=body.question, answer=body.answer)
    return session.to_response()
