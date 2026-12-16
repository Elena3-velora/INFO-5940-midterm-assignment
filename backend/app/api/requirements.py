"""JD & Matching routes (FR-201, FR-210 to FR-224, FR-301, FR-310 to FR-321).

All five return SessionStateResponse, so the shell stores one shape and a reload
through GET loses nothing -- the rule the team set at the Unit 5 review, and the
reason `questions` was added to that model (F1).

Neither matching nor question generation is started by a screen-open effect: both
are behind a button the user pressed (correction 6). React StrictMode runs effects
twice in development, so an auto-start would send a second request, hit the
per-session lock, and show SESSION_BUSY on a screen that is working correctly.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_llm_client, mutating_session
from app.llm.client import LLMClient
from app.models import SessionStateResponse
from app.models.api import AnswerInput, JDInput, RequirementEdit
from app.services.follow_up import generate_follow_up_questions, record_answer
from app.services.matching import (
    apply_requirement_edits,
    extract_requirements,
    run_matching,
    set_jd,
    validate_jd_text,
)
from app.store import SessionState

router = APIRouter(prefix="/api/sessions", tags=["requirements"])


@router.post("/{session_id}/jd", response_model=SessionStateResponse)
async def submit_jd(
    session: Annotated[SessionState, Depends(mutating_session)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
    body: JDInput,
) -> SessionStateResponse:
    """FR-201, FR-210. One LLM call; replaces the requirement list (decision 6).

    Validation runs BEFORE the call, so an oversized JD costs nothing.
    """
    validate_jd_text(body.text)
    requirements = await extract_requirements(llm, body.text)
    # One synchronous block after the call returns (P6): readers are unlocked, so
    # correctness for them rests on the write being atomic.
    set_jd(session, body.text, requirements)
    return session.to_response()


@router.patch("/{session_id}/requirements", response_model=SessionStateResponse)
async def edit_requirements(
    session: Annotated[SessionState, Depends(mutating_session)],
    edits: list[RequirementEdit],
) -> SessionStateResponse:
    """FR-211, FR-212. No LLM call. All-or-nothing, pre-batch indices (R9)."""
    apply_requirement_edits(session, edits)
    return session.to_response()


@router.post("/{session_id}/requirements/match", response_model=SessionStateResponse)
async def match(
    session: Annotated[SessionState, Depends(mutating_session)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
) -> SessionStateResponse:
    """FR-220 to FR-224. One LLM call.

    On success, clears the old questions and marks suggestions and the cover
    letter stale -- both were built from the previous matches (team addition).
    """
    await run_matching(session, llm=llm)
    return session.to_response()


@router.post("/{session_id}/questions", response_model=SessionStateResponse)
async def generate_questions(
    session: Annotated[SessionState, Depends(mutating_session)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
) -> SessionStateResponse:
    """FR-301, FR-310. One LLM call -- or none, when there are no gaps."""
    await generate_follow_up_questions(session, llm=llm)
    return session.to_response()


@router.post("/{session_id}/questions/{question_id}/answer", response_model=SessionStateResponse)
async def answer_question(
    session: Annotated[SessionState, Depends(mutating_session)],
    question_id: str,
    body: AnswerInput,
) -> SessionStateResponse:
    """FR-320, FR-321. No LLM call.

    Separate from POST /facts, which they resemble and are not: that route takes
    free-typed supporting detail for a SUGGESTION (FR-330, Unit 3's screen), while
    this one takes one of three outcomes and must update the question's state
    whether or not a fact results. Folding them together would make the "no" case
    -- a fact-less POST to a facts endpoint -- incoherent.
    """
    record_answer(session, question_id, body)
    return session.to_response()
