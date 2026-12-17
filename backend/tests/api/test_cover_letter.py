"""Step 5: the Unit 4 routes through the real app.

Every refusal asserts the MESSAGE the user sees, not only the status (Unit 2
walkthrough defect 3.7).
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api import deps
from app.errors import LLMError
from app.llm.fake import FakeLLMClient
from app.main import app
from app.models import ProposedLetter
from app.store import store
from tests.unit.letter_fixtures import CLOSING, OPENING, SKILLS, good_letter, para
from tests.unit.letter_fixtures import session as fixture_session


@pytest.fixture
def llm() -> Iterator[FakeLLMClient]:
    fake = FakeLLMClient()
    app.dependency_overrides[deps.get_llm_client] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def ready_session(client: AsyncClient, *, suggestions: bool = True) -> str:
    """A session holding Unit 3's fixture state: matched, suggestions generated."""
    sid = str((await client.post("/api/sessions")).json()["session_id"])
    state = store.get(sid)
    source = fixture_session(suggestions=suggestions)
    state.resume_items = source.resume_items
    state.matches = source.matches
    state.facts = source.facts
    state.jd_text = source.jd_text
    state.requirements = source.requirements
    state.suggestions = source.suggestions
    state.contact = source.contact
    state.mark_generated("matches")
    if suggestions:
        state.mark_generated("suggestions")
    return sid


def message(response: Any) -> str:
    return str(response.json()["error"]["message"])


async def generate(
    client: AsyncClient, llm: FakeLLMClient, sid: str, letter: ProposedLetter, **body: Any
) -> Any:
    llm.register(ProposedLetter, letter)
    return await client.post(f"/api/sessions/{sid}/cover-letter", json=body)


def flagged_letter() -> ProposedLetter:
    return ProposedLetter(
        paragraphs=[
            para(OPENING),
            para("I led 12 analysts in AWS.", "sk1"),
            para(SKILLS, "sk1"),
            para(CLOSING),
        ]  # fmt: skip
    )


# --- POST /cover-letter ----------------------------------------------------------------


async def test_generate_returns_the_session_with_the_letter(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    response = await generate(client, llm, sid, good_letter(), company="Lakeside",
                              role_title=None)  # fmt: skip
    assert response.status_code == 200, response.text
    letter = response.json()["cover_letter"]
    assert letter["greeting"] == "Dear Hiring Manager,"
    assert letter["closing"] == "Sincerely,"
    assert letter["company"] == "Lakeside" and letter["role_title"] is None
    assert [p["id"] for p in letter["paragraphs"]] == ["para1", "para2", "para3", "para4"]
    # Reload keeps it (one read model).
    assert (await client.get(f"/api/sessions/{sid}")).json()["cover_letter"] == letter


async def test_final_resume_items_are_on_the_response(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    body = (await generate(client, llm, sid, good_letter())).json()
    final = {i["id"]: i["text"] for i in body["final_resume_items"]}
    assert final["exp1.b2"] == "Helped clean and merge survey data"


async def test_generate_before_suggestions_is_409(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await ready_session(client, suggestions=False)
    response = await generate(client, llm, sid, good_letter())
    assert response.status_code == 409
    assert message(response) == "Please review the suggestions first."


async def test_a_failed_call_is_502_and_keeps_the_old_letter(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    first = (await generate(client, llm, sid, good_letter())).json()["cover_letter"]
    llm.register(ProposedLetter, LLMError())
    response = await client.post(f"/api/sessions/{sid}/cover-letter", json={})
    assert response.status_code == 502
    assert message(response) == "We could not generate that. Please retry."
    assert (await client.get(f"/api/sessions/{sid}")).json()["cover_letter"] == first


async def test_a_wrong_shaped_letter_is_502(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await ready_session(client)
    response = await generate(client, llm, sid, ProposedLetter(paragraphs=[para(OPENING)]))
    assert response.status_code == 502
    assert (await client.get(f"/api/sessions/{sid}")).json()["cover_letter"] is None


@pytest.mark.parametrize("field", ["company", "role_title"])
async def test_company_or_role_over_100_is_422(
    client: AsyncClient, llm: FakeLLMClient, field: str
) -> None:
    sid = await ready_session(client)
    response = await generate(client, llm, sid, good_letter(), **{field: "x" * 101})
    assert response.status_code == 422
    assert llm.calls() == []


# --- PATCH /cover-letter/paragraphs/{id} ----------------------------------------------


async def test_edit_clears_flags_and_marks_edited(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await ready_session(client)
    body = (await generate(client, llm, sid, flagged_letter())).json()
    assert body["cover_letter"]["paragraphs"][1]["flags"]
    assert body["letter_export_block_reasons"] == ["Your cover letter has warnings to resolve."]
    assert "Your cover letter has warnings to resolve." not in body["export_block_reasons"]
    response = await client.patch(
        f"/api/sessions/{sid}/cover-letter/paragraphs/para2",
        json={"text": "I helped a team of analysts."},
    )
    assert response.status_code == 200
    after = response.json()
    paragraph = after["cover_letter"]["paragraphs"][1]
    assert (paragraph["text"], paragraph["flags"], paragraph["edited"]) == (
        "I helped a team of analysts.", [], True)  # fmt: skip
    assert after["letter_export_block_reasons"] == []


async def test_saving_flagged_text_unchanged_is_refused(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    await generate(client, llm, sid, flagged_letter())
    response = await client.patch(
        f"/api/sessions/{sid}/cover-letter/paragraphs/para2",
        json={"text": "I led 12 analysts in AWS."},
    )
    assert response.status_code == 422
    assert message(response) == "Please change the flagged part, or regenerate the letter."


async def test_an_empty_edit_is_refused(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await ready_session(client)
    await generate(client, llm, sid, good_letter())
    response = await client.patch(
        f"/api/sessions/{sid}/cover-letter/paragraphs/para1", json={"text": "  "}
    )
    assert response.status_code == 422
    assert message(response) == "Please type your version of this paragraph."


async def test_an_edit_over_1000_characters_is_refused_and_changes_nothing(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    first = (await generate(client, llm, sid, good_letter())).json()["cover_letter"]
    response = await client.patch(
        f"/api/sessions/{sid}/cover-letter/paragraphs/para1", json={"text": "x" * 1_001}
    )
    assert response.status_code == 422
    assert (await client.get(f"/api/sessions/{sid}")).json()["cover_letter"] == first


async def test_editing_an_out_of_date_letter_is_409(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    await generate(client, llm, sid, good_letter())
    store.get(sid).mark_dependents_stale(changed="suggestion_decision")
    response = await client.patch(
        f"/api/sessions/{sid}/cover-letter/paragraphs/para1", json={"text": "New words."}
    )
    assert response.status_code == 409
    assert message(response) == "Your letter is out of date. Please regenerate it first."


async def test_an_old_id_after_regeneration_is_refused(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    await generate(client, llm, sid, good_letter())
    await generate(client, llm, sid, good_letter())
    response = await client.patch(
        f"/api/sessions/{sid}/cover-letter/paragraphs/para1", json={"text": "New words."}
    )
    assert response.status_code == 422
    assert message(response) == "That paragraph no longer exists. Please reload."


# --- DELETE /cover-letter -------------------------------------------------------------


async def test_remove_clears_the_letter_and_its_export_reasons(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    await generate(client, llm, sid, flagged_letter())
    store.get(sid).mark_dependents_stale(changed="confirmed_fact")
    before = (await client.get(f"/api/sessions/{sid}")).json()
    assert "Your cover letter is out of date." in before["letter_export_block_reasons"]
    assert "Your cover letter is out of date." not in before["export_block_reasons"]
    response = await client.delete(f"/api/sessions/{sid}/cover-letter")
    assert response.status_code == 200
    after = response.json()
    assert after["cover_letter"] is None
    assert after["stale"]["cover_letter"] is False
    assert after["export_block_reasons"] == []
    assert after["letter_export_block_reasons"] == []


# --- Round trip ------------------------------------------------------------------------


async def test_every_returned_paragraph_id_can_be_edited_back(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await ready_session(client)
    body = (await generate(client, llm, sid, good_letter())).json()
    for paragraph in body["cover_letter"]["paragraphs"]:
        response = await client.patch(
            f"/api/sessions/{sid}/cover-letter/paragraphs/{paragraph['id']}",
            json={"text": paragraph["text"]},  # an unflagged paragraph may be saved unchanged
        )
        assert response.status_code == 200, response.text
