"""Cover letter routes (Unit 4; business-rules.md sections 1, 4 and 6).

All three return SessionStateResponse, like every other mutation, so the shell
stores one shape and a reload loses nothing. No logic here (NFR-602): each
handler calls one function in services/cover_letter.py under the per-session
lock (NFR-310). Generation is started by a button, never by a screen effect.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_llm_client, mutating_session
from app.llm.client import LLMClient
from app.models import CoverLetterRequest, ParagraphEdit, SessionStateResponse
from app.services.cover_letter import (
    discard_cover_letter,
    draft_cover_letter,
    edit_letter_paragraph,
)
from app.store import SessionState

router = APIRouter(prefix="/api/sessions", tags=["cover_letter"])


@router.post("/{session_id}/cover-letter", response_model=SessionStateResponse)
async def generate(
    session: Annotated[SessionState, Depends(mutating_session)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
    body: CoverLetterRequest,
) -> SessionStateResponse:
    """FR-701 to FR-704, FR-707. One LLM call; replaces any previous letter."""
    await draft_cover_letter(llm, session, body.company, body.role_title)
    return session.to_response()


@router.patch(
    "/{session_id}/cover-letter/paragraphs/{paragraph_id}", response_model=SessionStateResponse
)
async def edit(
    session: Annotated[SessionState, Depends(mutating_session)],
    paragraph_id: str,
    body: ParagraphEdit,
) -> SessionStateResponse:
    """FR-706. No LLM call."""
    edit_letter_paragraph(session, paragraph_id, body.text)
    return session.to_response()


@router.delete("/{session_id}/cover-letter", response_model=SessionStateResponse)
async def remove(
    session: Annotated[SessionState, Depends(mutating_session)],
) -> SessionStateResponse:
    """FR-708, D-5. No LLM call."""
    discard_cover_letter(session)
    return session.to_response()
