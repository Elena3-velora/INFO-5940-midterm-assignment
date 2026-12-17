"""Export route (Unit 6; business-rules.md section 1 and F6).

No logic here (NFR-602): the handler calls export_files(). It takes NO session
lock (F7): export only reads, and the whole path is synchronous with nothing
awaited, so no edit can interleave with it (NFR-310 "reads never contend").
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import readable_session
from app.models import ExportRequest
from app.services.export import export_files
from app.store import SessionState

router = APIRouter(prefix="/api/sessions", tags=["export"])


@router.post("/{session_id}/export", response_class=Response)
async def export(
    session: Annotated[SessionState, Depends(readable_session)],
    body: ExportRequest,
) -> Response:
    """FR-801 to FR-811. Returns the file's bytes, never JSON, on success."""
    result = export_files(session, body.contents, body.format)
    return Response(
        content=result.data,
        media_type=result.media_type,
        headers={
            # file_stem() leaves only ASCII letters, digits, "-" and "_", so the
            # name cannot break out of the quotes or the header (F6, SECURITY-05).
            "Content-Disposition": f'attachment; filename="{result.filename}"',
            "Cache-Control": "no-store",
        },
    )
