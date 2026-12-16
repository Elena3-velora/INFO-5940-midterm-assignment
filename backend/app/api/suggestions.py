"""Suggestions routes (Unit 3; business-logic-model.md section 1).

Both return SessionStateResponse, like every other mutation, so the shell stores
one shape and a reload loses nothing. No logic here (NFR-602): each handler calls
one function in services/suggestions.py under the per-session lock (NFR-310).

Generation is started by a button, never by a screen-open effect: StrictMode
would send a second request and show SESSION_BUSY on a working screen.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_llm_client, mutating_session
from app.llm.client import LLMClient
from app.models import SessionStateResponse, SuggestionDecision
from app.services.suggestions import decide_suggestion, generate_suggestions
from app.store import SessionState

router = APIRouter(prefix="/api/sessions", tags=["suggestions"])


@router.post("/{session_id}/suggestions", response_model=SessionStateResponse)
async def generate(
    session: Annotated[SessionState, Depends(mutating_session)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
) -> SessionStateResponse:
    """FR-401 to FR-430. One LLM call; replaces every suggestion (FR-440)."""
    await generate_suggestions(llm, session)
    return session.to_response()


@router.patch("/{session_id}/suggestions/{suggestion_id}", response_model=SessionStateResponse)
async def decide(
    session: Annotated[SessionState, Depends(mutating_session)],
    suggestion_id: str,
    body: SuggestionDecision,
) -> SessionStateResponse:
    """FR-431, FR-440, FR-441. No LLM call."""
    decide_suggestion(session, suggestion_id, body.decision, body.text)
    return session.to_response()
