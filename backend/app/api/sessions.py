"""Session routes (FR-101, FR-102, FR-905)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import mutating_session, readable_session
from app.models import CreateSessionResponse, SessionStateResponse, SetStepRequest
from app.store import SessionState, store

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("", response_model=CreateSessionResponse, status_code=201)
async def create_session() -> CreateSessionResponse:
    """FR-101. The ID is secrets.token_urlsafe(16); it is the session's only credential."""
    return CreateSessionResponse(session_id=store.create().session_id)


@router.get("/{session_id}", response_model=SessionStateResponse)
async def get_session(
    session: Annotated[SessionState, Depends(readable_session)],
) -> SessionStateResponse:
    """The single read model (Q9). Unlocked - reads never contend."""
    return session.to_response()


@router.put("/{session_id}/step", response_model=SessionStateResponse)
async def set_step(
    body: SetStepRequest,
    session: Annotated[SessionState, Depends(mutating_session)],
) -> SessionStateResponse:
    """FR-905: persist the wizard step so a reload restores the user's position.

    Marks nothing stale. Navigation is not a content change, and routing it
    through mark_dependents_stale() would invalidate every dependent result each
    time the user pressed Back.
    """
    session.set_current_step(body.step)
    return session.to_response()
