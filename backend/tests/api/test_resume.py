"""API tests for the Resume Pipeline routes (US-RESUME-01, US-RESUME-02)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.errors import LLMError
from app.llm.fake import FakeLLMClient
from app.main import app
from app.middleware import SECURITY_HEADERS
from app.models.parsing import ParsedGrouping, ProposedItem
from app.store import store
from tests.fixtures.documents import make_docx, make_pdf

RESUME = """\
Alex Chen
Ithaca, NY | alex@example.com | (607) 555-0199
EDUCATION
Cornell University, Ithaca NY
BA in Economics, expected May 2027
EXPERIENCE
Research Assistant, Campus Policy Lab
• Cleaned and merged 12 survey datasets covering 3,400 responses
• Wrote a weekly summary read by 8 staff members
SKILLS
Python, SQL, Stata, Excel
"""

# Line numbers refer to the text AFTER the contact block is removed:
#   1 EDUCATION  2 Cornell  3 BA  4 EXPERIENCE  5 Research Assistant
#   6 Cleaned...  7 Wrote...  8 SKILLS  9 Python, SQL...
GROUPING = ParsedGrouping(
    items=[
        ProposedItem(lines=[2, 3], section="education", kind="heading"),
        ProposedItem(lines=[5], section="experience", kind="heading"),
        ProposedItem(lines=[6], section="experience", kind="bullet"),
        ProposedItem(lines=[7], section="experience", kind="bullet"),
        ProposedItem(lines=[9], section="skills", kind="bullet"),
    ],
    section_title_lines=[1, 4, 8],
)


@pytest.fixture(autouse=True)
def _clean_store() -> Iterator[None]:
    store._sessions.clear()
    store._locks.clear()
    yield
    store._sessions.clear()
    store._locks.clear()


@pytest.fixture
def fake() -> Iterator[FakeLLMClient]:
    """Override the injected client. No test here reaches the network."""
    client = FakeLLMClient()
    app.dependency_overrides[deps.get_llm_client] = lambda: client
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


def new_session(client: TestClient) -> str:
    return str(client.post("/api/sessions").json()["session_id"])


def submit_text(client: TestClient, sid: str, text: str = RESUME):  # type: ignore[no-untyped-def]
    return client.post(f"/api/sessions/{sid}/resume", data={"text": text})


# --- POST .../resume -----------------------------------------------------------


def test_pasted_text_is_accepted_and_returns_the_session_state(
    client: TestClient, fake: FakeLLMClient
) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)

    response = submit_text(client, sid)

    assert response.status_code == 200
    body = response.json()
    assert [i["id"] for i in body["resume_items"]] == [
        "edu1.h",
        "exp1.h",
        "exp1.b1",
        "exp1.b2",
        "skl1",
    ]
    assert body["grouping_failed"] is False
    assert body["contact"]["email"] == "alex@example.com"
    assert body["contact"]["phone"] == "(607) 555-0199"


def test_a_pdf_upload_is_accepted(client: TestClient, fake: FakeLLMClient) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)

    response = client.post(
        f"/api/sessions/{sid}/resume",
        files={"file": ("resume.pdf", make_pdf(RESUME), "application/pdf")},
    )

    assert response.status_code == 200, response.text
    assert response.json()["resume_items"]


def test_a_docx_upload_is_accepted(client: TestClient, fake: FakeLLMClient) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)

    response = client.post(
        f"/api/sessions/{sid}/resume",
        files={
            "file": (
                "resume.docx",
                make_docx(RESUME),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["resume_items"]


def test_entries_lists_the_live_headings(client: TestClient, fake: FakeLLMClient) -> None:
    """RP-7, and addition 1 of the code-plan approval: the browser can never
    offer a heading the server has retired."""
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)

    entries = submit_text(client, sid).json()["entries"]

    assert [e["id"] for e in entries] == ["edu1", "exp1"]
    assert entries[1]["heading_text"] == "Research Assistant, Campus Policy Lab"
    assert entries[1]["section"] == "experience"


def test_every_entry_id_is_usable_as_a_move_destination(
    client: TestClient, fake: FakeLLMClient
) -> None:
    """The two halves of FR-134 must agree on what an entry is called.

    They did not: `entries` returned the heading ITEM's id (`exp1.h`) while
    `_move` matches `to_entry_id` against `item.entry_id` (`exp1`), so every
    move offered by the UI would have failed 422 with "That heading no longer
    exists". No unit test could catch it -- each half was correct alone.
    """
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)
    entries = submit_text(client, sid).json()["entries"]
    assert entries

    # A move re-mints the item, so its ID changes each time: follow it by text.
    current = "exp1.b1"
    for entry in entries:
        response = client.patch(
            f"/api/sessions/{sid}/items",
            json=[{"operation": "move", "item_ids": [current], "to_entry_id": entry["id"]}],
        )
        assert response.status_code == 200, (entry["id"], response.text)
        moved = next(
            i for i in response.json()["resume_items"] if i["text"].startswith("Cleaned and merged")
        )
        assert moved["entry_id"] == entry["id"]
        assert moved["section"] == entry["section"]  # RI-4
        current = moved["id"]


def test_entries_is_empty_when_no_heading_exists(client: TestClient, fake: FakeLLMClient) -> None:
    fake.register(ParsedGrouping, ParsedGrouping(items=[], section_title_lines=[]))
    sid = new_session(client)
    assert submit_text(client, sid).json()["entries"] == []


def test_a_second_submission_replaces_the_first(client: TestClient, fake: FakeLLMClient) -> None:
    fake.register(ParsedGrouping, GROUPING)
    fake.register(ParsedGrouping, ParsedGrouping(items=[], section_title_lines=[]))
    sid = new_session(client)

    first = submit_text(client, sid).json()
    second = submit_text(client, sid, "Alex Chen\n" + "A line about work. " * 20).json()

    assert {i["id"] for i in first["resume_items"]} & {
        i["id"] for i in second["resume_items"]
    } == set()


# --- Intake rejections (NFR-804: the server's own message) ------------------------


def test_an_unsupported_extension_is_422_with_the_servers_message(client: TestClient) -> None:
    sid = new_session(client)
    response = client.post(
        f"/api/sessions/{sid}/resume",
        files={"file": ("resume.pages", b"whatever", "application/octet-stream")},
    )
    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "INVALID_INPUT",
            "message": "Please upload a PDF or DOCX file, or paste your resume text.",
        }
    }


def test_a_pdf_extension_with_a_zip_signature_is_422(client: TestClient) -> None:
    sid = new_session(client)
    response = client.post(
        f"/api/sessions/{sid}/resume",
        files={"file": ("resume.pdf", make_docx(RESUME), "application/pdf")},
    )
    assert response.status_code == 422
    assert "isn't a valid PDF" in response.json()["error"]["message"]


def test_short_pasted_text_is_422_with_the_paste_message(client: TestClient) -> None:
    sid = new_session(client)
    response = submit_text(client, sid, "Alex Chen")
    assert response.status_code == 422
    assert response.json()["error"]["message"] == (
        "That's too short to be a resume. Please paste your full resume text."
    )


def test_submitting_nothing_is_422(client: TestClient) -> None:
    sid = new_session(client)
    response = client.post(f"/api/sessions/{sid}/resume", data={})
    assert response.status_code == 422
    assert "upload a PDF or DOCX file, or paste" in response.json()["error"]["message"]


def test_submitting_both_a_file_and_text_is_422(client: TestClient) -> None:
    sid = new_session(client)
    response = client.post(
        f"/api/sessions/{sid}/resume",
        data={"text": RESUME},
        files={"file": ("resume.pdf", make_pdf(RESUME), "application/pdf")},
    )
    assert response.status_code == 422
    assert "not both" in response.json()["error"]["message"]


# --- Q2 = A: a failed grouping is a fallback, not a 502 ---------------------------


def test_an_llm_error_surfaces_as_the_fallback_not_a_502(
    client: TestClient, fake: FakeLLMClient
) -> None:
    """The user is never stuck on the upload screen (§3)."""
    fake.register(ParsedGrouping, LLMError("timeout"))
    sid = new_session(client)

    response = submit_text(client, sid)

    assert response.status_code == 200
    body = response.json()
    assert body["grouping_failed"] is True
    assert len(body["resume_items"]) == 9
    assert all(i["section"] == "other" for i in body["resume_items"])
    assert body["entries"] == []


# --- PATCH .../items -------------------------------------------------------------


def test_a_correction_is_applied_and_returns_the_updated_state(
    client: TestClient, fake: FakeLLMClient
) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)
    submit_text(client, sid)

    response = client.patch(
        f"/api/sessions/{sid}/items",
        json=[{"operation": "edit", "item_ids": ["exp1.b1"], "text": "Cleaned 40 datasets"}],
    )

    assert response.status_code == 200
    items = {i["id"]: i["text"] for i in response.json()["resume_items"]}
    assert items["exp1.b1"] == "Cleaned 40 datasets"
    assert response.json()["stale"]["matches"] is False  # nothing generated yet


def test_a_move_is_applied_through_the_api(client: TestClient, fake: FakeLLMClient) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)
    submit_text(client, sid)

    response = client.patch(
        f"/api/sessions/{sid}/items",
        json=[{"operation": "move", "item_ids": ["skl1"], "to_entry_id": "exp1"}],
    )

    assert response.status_code == 200
    moved = next(i for i in response.json()["resume_items"] if i["text"].startswith("Python"))
    assert moved["entry_id"] == "exp1"
    assert moved["section"] == "experience"  # RI-4


def test_a_rejected_correction_is_422_and_changes_nothing(
    client: TestClient, fake: FakeLLMClient
) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)
    before = submit_text(client, sid).json()["resume_items"]

    response = client.patch(
        f"/api/sessions/{sid}/items",
        json=[{"operation": "merge", "item_ids": ["exp1.b1", "skl1"]}],
    )

    assert response.status_code == 422
    assert "different entries" in response.json()["error"]["message"]
    assert client.get(f"/api/sessions/{sid}").json()["resume_items"] == before


def test_a_malformed_edit_is_422_from_the_schema(client: TestClient) -> None:
    """RP-4: to_entry_id is set if and only if the operation is `move`."""
    sid = new_session(client)
    response = client.patch(
        f"/api/sessions/{sid}/items",
        json=[{"operation": "edit", "item_ids": ["exp1.b1"], "to_entry_id": "exp2"}],
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_INPUT"


# --- PATCH .../contact ------------------------------------------------------------


def test_saving_contact_returns_200_and_leaves_stale_unchanged(
    client: TestClient, fake: FakeLLMClient
) -> None:
    """P-RP-12."""
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)
    before = submit_text(client, sid).json()["stale"]

    response = client.patch(f"/api/sessions/{sid}/contact", json={"phone": "(607) 555-0200"})

    assert response.status_code == 200
    assert response.json()["contact"]["phone"] == "(607) 555-0200"
    assert response.json()["contact"]["email"] == "alex@example.com"
    assert response.json()["stale"] == before


def test_clearing_the_name_blocks_export_in_the_same_response(
    client: TestClient, fake: FakeLLMClient
) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)
    submit_text(client, sid)

    body = client.patch(f"/api/sessions/{sid}/contact", json={"name": ""}).json()

    assert body["export_blocked"] is True
    assert any("name" in reason.lower() for reason in body["export_block_reasons"])


# --- NFR-203, NFR-310, SECURITY-04 --------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("post", "resume", {"data": {"text": RESUME}}),
        ("patch", "items", {"json": [{"operation": "delete", "item_ids": ["exp1.b1"]}]}),
        ("patch", "contact", {"json": {"name": "Alex"}}),
    ],
)
def test_an_unknown_session_is_404_on_every_route(
    client: TestClient, method: str, path: str, kwargs: dict[str, object]
) -> None:
    """NFR-203."""
    response = getattr(client, method)(f"/api/sessions/nosuchsession/{path}", **kwargs)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SESSION_NOT_FOUND"


def test_security_headers_are_present_on_a_422(client: TestClient) -> None:
    sid = new_session(client)
    response = submit_text(client, sid, "too short")
    assert response.status_code == 422
    for header, value in SECURITY_HEADERS.items():
        assert response.headers[header] == value


def test_security_headers_are_present_on_a_success(client: TestClient, fake: FakeLLMClient) -> None:
    fake.register(ParsedGrouping, GROUPING)
    sid = new_session(client)
    response = submit_text(client, sid)
    for header, value in SECURITY_HEADERS.items():
        assert response.headers[header] == value


def test_a_concurrent_mutation_is_409_session_busy(client: TestClient, fake: FakeLLMClient) -> None:
    """NFR-310. The lock is held for the whole request, so a second mutation
    arriving mid-flight is rejected rather than queued behind an LLM call."""
    import asyncio

    sid = new_session(client)
    _, lock = store.get_with_lock(sid)

    async def hold_then_patch() -> int:
        async with lock:
            # TestClient runs the request on its own loop thread; the lock is
            # held here, so the route's dependency must see it locked.
            from httpx import ASGITransport, AsyncClient

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as ac:
                response = await ac.patch(f"/api/sessions/{sid}/contact", json={"name": "Alex"})
                return response.status_code

    assert asyncio.run(hold_then_patch()) == 409
