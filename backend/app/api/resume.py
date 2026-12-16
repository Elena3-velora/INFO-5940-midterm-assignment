"""Resume Pipeline routes (FR-110 to FR-134).

All three return SessionStateResponse, per the team's instruction of
2026-12-16: the frontend stores every mutation result as the session state, and
a route returning a narrower model would make a reload lose `entries` and
`grouping_failed`.

PATCH .../contact lives here rather than in Foundation's sessions.py because
only the step 2 review screen uses it (ownership resolved 2026-12-16).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.deps import get_llm_client, mutating_session
from app.errors import InvalidInputError
from app.llm.client import LLMClient
from app.log import LogEvent, log_event
from app.models import SessionStateResponse
from app.models.api import ResumeItemEdit
from app.models.resume import ContactUpdate
from app.services.resume import (
    apply_corrections,
    extract_text,
    normalise_newlines,
    parse_resume,
    replace_resume,
    save_contact,
    validate_pasted,
    validate_upload,
)
from app.services.shared import extract_contact_block
from app.store import SessionState

router = APIRouter(prefix="/api/sessions", tags=["resume"])

_NEITHER = "Please upload a PDF or DOCX file, or paste your resume text."
_BOTH = "Please either upload a file or paste your text, not both."


@router.post("/{session_id}/resume", response_model=SessionStateResponse)
async def submit_resume(
    session: Annotated[SessionState, Depends(mutating_session)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str | None, Form()] = None,
) -> SessionStateResponse:
    """FR-110 to FR-120. One LLM call; replaces any previous resume.

    Multipart for both routes, so the browser sends one content type and the
    server has one code path. The file's bytes stay a BytesIO and never enter a
    Pydantic model (FR-115, NFR-102).
    """
    if file is not None and text is not None and text.strip():
        raise InvalidInputError(_BOTH)

    if file is not None and file.filename:
        content = await file.read()
        source = validate_upload(file.filename, content)
        raw = extract_text(content, source)
    elif text is not None:
        validate_pasted(text)
        raw = text
    else:
        raise InvalidInputError(_NEITHER)

    raw = normalise_newlines(raw)
    log_event(LogEvent.resume_extracted, session_id=session.session_id, chars=len(raw))

    # Deterministic steps 1-3 all precede the LLM call, which is what makes
    # NFR-106 hold by construction: no contact detail can reach the prompt
    # because it is no longer in the text the prompt is built from.
    contact, remaining = extract_contact_block(raw)
    items, grouping_failed = await parse_resume(session, remaining, llm=llm)

    # P6: one synchronous commit after the call returns.
    replace_resume(session, items, contact, grouping_failed=grouping_failed)
    return session.to_response()


@router.patch("/{session_id}/items", response_model=SessionStateResponse)
async def correct_items(
    edits: list[ResumeItemEdit],
    session: Annotated[SessionState, Depends(mutating_session)],
) -> SessionStateResponse:
    """FR-130, FR-134. All or nothing: a rejected batch changes nothing."""
    apply_corrections(session, edits)
    return session.to_response()


@router.patch("/{session_id}/contact", response_model=SessionStateResponse)
async def update_contact(
    update: ContactUpdate,
    session: Annotated[SessionState, Depends(mutating_session)],
) -> SessionStateResponse:
    """FR-133. Marks nothing stale (P-RP-12).

    Takes the mutation lock even so: it writes to the session, and a write that
    skipped the lock could interleave with a resume replacement and lose either
    the contact edit or the new items.
    """
    save_contact(session, update)
    return session.to_response()
