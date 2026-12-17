"""Unit 6 Step 7: POST /api/sessions/{sid}/export (FR-801 to FR-811, rules B1-B6 and F6)."""

from __future__ import annotations

import zipfile
from collections.abc import AsyncIterator
from io import BytesIO
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.middleware import SECURITY_HEADERS
from app.services.export import MEDIA_TYPES
from app.store import store
from tests.unit.export_fixtures import session as fixture_session
from tests.unit.export_readback import assert_docx_matches, assert_pdf_matches


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def ready_session(
    client: AsyncClient, *, with_letter: bool = True, name: str = "Priya Natarajan"
) -> str:
    sid = str((await client.post("/api/sessions")).json()["session_id"])
    state = store.get(sid)
    source = fixture_session(with_letter=with_letter, name=name)
    state.contact = source.contact
    state.resume_items = source.resume_items
    state.cover_letter = source.cover_letter
    if with_letter:
        state.mark_generated("cover_letter")
    return sid


async def export(client: AsyncClient, sid: str, contents: str, fmt: str) -> Any:
    return await client.post(f"/api/sessions/{sid}/export",
                             json={"contents": contents, "format": fmt})  # fmt: skip


def error(response: Any) -> tuple[int, str, str]:
    body = response.json()["error"]
    return response.status_code, body["code"], body["message"]


def preview(body: dict[str, Any], key: str) -> list[Any]:
    from app.models import DocLine

    return [DocLine(**line) for line in body["export_preview"][key]]


# --- Success: bytes, headers, read back --------------------------------------------------


@pytest.mark.parametrize("fmt", ["docx", "pdf"])
async def test_resume_export_returns_the_file_and_it_reads_back_as_the_preview(
    client: AsyncClient, fmt: str
) -> None:
    sid = await ready_session(client)
    state = (await client.get(f"/api/sessions/{sid}")).json()
    response = await export(client, sid, "resume", fmt)
    assert response.status_code == 200
    assert response.headers["content-type"] == MEDIA_TYPES[fmt]
    assert response.headers["content-disposition"] == (
        f'attachment; filename="Priya_Natarajan_Resume.{fmt}"')  # fmt: skip
    assert response.headers["cache-control"] == "no-store"
    for header, value in SECURITY_HEADERS.items():
        assert response.headers[header.lower()] == value
    check = assert_pdf_matches if fmt == "pdf" else assert_docx_matches
    check(response.content, preview(state, "resume"))


async def test_both_returns_a_zip_of_the_two_previews(client: AsyncClient) -> None:
    sid = await ready_session(client)
    state = (await client.get(f"/api/sessions/{sid}")).json()
    response = await export(client, sid, "both", "pdf")
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-disposition"] == (
        'attachment; filename="Priya_Natarajan_Application.zip"')  # fmt: skip
    with zipfile.ZipFile(BytesIO(response.content)) as archive:
        assert archive.namelist() == ["Priya_Natarajan_Resume.pdf",
                                      "Priya_Natarajan_Cover_Letter.pdf"]  # fmt: skip
        assert_pdf_matches(archive.read("Priya_Natarajan_Resume.pdf"), preview(state, "resume"))
        assert_pdf_matches(archive.read("Priya_Natarajan_Cover_Letter.pdf"),
                           preview(state, "cover_letter"))  # fmt: skip


async def test_letter_only_export(client: AsyncClient) -> None:
    sid = await ready_session(client)
    state = (await client.get(f"/api/sessions/{sid}")).json()
    response = await export(client, sid, "cover_letter", "docx")
    assert response.headers["content-disposition"].endswith('"Priya_Natarajan_Cover_Letter.docx"')
    assert_docx_matches(response.content, preview(state, "cover_letter"))


async def test_fallback_file_name_in_the_header(client: AsyncClient) -> None:
    sid = await ready_session(client, name="李明")
    response = await export(client, sid, "resume", "docx")
    assert response.headers["content-disposition"] == 'attachment; filename="Resume.docx"'


# --- Refusals: messages, not only statuses -----------------------------------------------


async def test_empty_name_is_409_export_blocked_with_the_reason(client: AsyncClient) -> None:
    sid = await ready_session(client, name="")
    assert error(await export(client, sid, "resume", "pdf")) == (
        409, "EXPORT_BLOCKED", "Your name is required before export.")  # fmt: skip


async def test_stale_letter_blocks_both_but_not_resume(client: AsyncClient) -> None:
    sid = await ready_session(client)
    store.get(sid).mark_dependents_stale(changed="suggestion_decision")
    assert error(await export(client, sid, "both", "docx")) == (
        409, "EXPORT_BLOCKED", "Your cover letter is out of date.")  # fmt: skip
    assert (await export(client, sid, "resume", "docx")).status_code == 200


async def test_a_character_the_pdf_font_lacks_is_422_naming_it(client: AsyncClient) -> None:
    sid = await ready_session(client, name="李明")
    assert error(await export(client, sid, "resume", "pdf")) == (
        422, "INVALID_INPUT",
        'The PDF font cannot show "李" (U+674E), "明" (U+660E) in "李明". '
        "Please export as DOCX instead.")  # fmt: skip
    assert (await export(client, sid, "resume", "docx")).status_code == 200


async def test_no_letter_is_422_with_its_message(client: AsyncClient) -> None:
    sid = await ready_session(client, with_letter=False)
    assert error(await export(client, sid, "both", "pdf")) == (
        422,
        "INVALID_INPUT",
        "There is no cover letter to export. Choose the resume only.",
    )


@pytest.mark.parametrize(
    "body",
    [{"contents": "resume", "format": "txt"}, {"contents": "letter", "format": "pdf"}, {}],
)
async def test_bad_body_is_a_generic_422(client: AsyncClient, body: dict[str, str]) -> None:
    sid = await ready_session(client)
    response = await client.post(f"/api/sessions/{sid}/export", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_INPUT"


async def test_unknown_session_is_404(client: AsyncClient) -> None:
    response = await export(client, "no-such-session", "resume", "pdf")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SESSION_NOT_FOUND"


async def test_export_succeeds_while_another_request_holds_the_lock(client: AsyncClient) -> None:
    """F7: export only reads, so it never contends (NFR-310)."""
    sid = await ready_session(client)
    _, lock = store.get_with_lock(sid)
    async with lock:
        response = await export(client, sid, "resume", "pdf")
    assert response.status_code == 200


async def test_export_changes_nothing_the_session_returns(client: AsyncClient) -> None:
    sid = await ready_session(client)
    before = (await client.get(f"/api/sessions/{sid}")).json()
    await export(client, sid, "both", "docx")
    assert (await client.get(f"/api/sessions/{sid}")).json() == before
