"""POST /api/sessions/{sid}/facts (FR-330 to FR-333).

Owned by Unit 2 and SHARED WITH UNIT 3: the suggestions screen's "this is true,
let me confirm it" control posts here, and nothing else does.

CHANGED 2026-12-16 (Unit 3 F1 / D-1, team-approved). The body now names the
suggestion, and the handler creates the fact AND re-checks that suggestion in
one locked request. Before, the route created a fact and re-checked nothing, so
FR-331 could only be met with a second request -- and a failure between the two
would leave a fact with its suggestion still flagged. `question` is no longer
sent: code writes it from the suggestion (business-rules.md section 3).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import mutating_session
from app.models import SessionStateResponse
from app.services.suggestions import MAX_ANSWER_CHARS, confirm_flagged_suggestion_fact
from app.store import SessionState

router = APIRouter(prefix="/api/sessions", tags=["facts"])


class FactInput(BaseModel):
    """What the suggestions screen sends (FR-330)."""

    suggestion_id: str = Field(max_length=100)
    answer: str = Field(max_length=MAX_ANSWER_CHARS)


@router.post("/{session_id}/facts", response_model=SessionStateResponse)
async def create_fact(
    session: Annotated[SessionState, Depends(mutating_session)],
    body: FactInput,
) -> SessionStateResponse:
    """FR-330 to FR-332, FR-432. No LLM call. The answer is stored verbatim (A4)."""
    confirm_flagged_suggestion_fact(session, body.suggestion_id, body.answer)
    return session.to_response()
