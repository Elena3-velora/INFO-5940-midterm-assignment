"""Step 6: the Unit 3 routes through the real app, plus the changed POST /facts.

Every refusal asserts the MESSAGE the user sees, not only the status: Unit 2's
walkthrough defect 3.7 was a 422 from the wrong cause that a status-only check
reported as a pass.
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
from app.models import ProposedRewrites
from app.store import store
from tests.unit.suggestion_fixtures import FACT, ITEMS, JD, MATCHES, REQUIREMENTS, rewrite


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


async def matched_session(client: AsyncClient, *, matched: bool = True) -> str:
    sid = str((await client.post("/api/sessions")).json()["session_id"])
    state = store.get(sid)
    state.resume_items = list(ITEMS)
    state.matches = list(MATCHES)
    state.facts = [FACT]
    state.jd_text = JD
    state.requirements = list(REQUIREMENTS)
    if matched:
        state.mark_generated("matches")
    return sid


async def generate(client: AsyncClient, llm: FakeLLMClient, sid: str, *rewrites: Any) -> Any:
    llm.register(ProposedRewrites, ProposedRewrites(rewrites=list(rewrites)))
    return await client.post(f"/api/sessions/{sid}/suggestions")


def message(response: Any) -> str:
    return str(response.json()["error"]["message"])


async def generated(client: AsyncClient, llm: FakeLLMClient) -> tuple[str, dict[str, Any]]:
    """A clean suggestion (exp1.b2) and a flagged one (exp2.b1, AWS)."""
    sid = await matched_session(client)
    response = await generate(
        client,
        llm,
        sid,
        rewrite("exp1.b2", "Cleaned survey data"),
        rewrite("exp2.b1", "Tutored students on AWS"),
    )
    assert response.status_code == 200, response.text
    return sid, response.json()


# --- POST /suggestions ---------------------------------------------------------------


async def test_generate_returns_the_whole_session(client: AsyncClient, llm: FakeLLMClient) -> None:
    _, body = await generated(client, llm)
    assert body["suggestions_generated"] is True
    assert body["withheld_suggestion_count"] == 0
    assert [(s["original_id"], s["group"], s["flags"]) for s in body["suggestions"]] == [
        ("exp1.b2", "wording", []),
        ("exp2.b1", "wording", ["unsupported_term:AWS"]),
    ]


async def test_generate_before_matching_is_409(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await matched_session(client, matched=False)
    response = await client.post(f"/api/sessions/{sid}/suggestions")
    assert response.status_code == 409
    assert message(response) == "Please check your requirements first."


async def test_unknown_session_is_404(client: AsyncClient, llm: FakeLLMClient) -> None:
    assert (await client.post("/api/sessions/nope/suggestions")).status_code == 404


async def test_a_failed_call_is_502_and_keeps_the_old_suggestions(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, before = await generated(client, llm)
    llm.register(ProposedRewrites, LLMError("boom"))
    response = await client.post(f"/api/sessions/{sid}/suggestions")
    assert response.status_code == 502
    assert message(response) == "We could not generate that. Please retry."
    after = (await client.get(f"/api/sessions/{sid}")).json()
    assert after["suggestions"] == before["suggestions"]


# --- PATCH /suggestions/{id} ----------------------------------------------------------


async def test_accept_a_clean_suggestion(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid, body = await generated(client, llm)
    clean = body["suggestions"][0]["id"]
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{clean}", json={"decision": "accept"}
    )
    assert response.status_code == 200
    assert response.json()["suggestions"][0]["status"] == "accepted"


async def test_accepting_a_flagged_suggestion_is_refused(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    flagged = body["suggestions"][1]["id"]
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{flagged}", json={"decision": "accept"}
    )
    assert response.status_code == 422
    assert message(response) == "Please edit this suggestion before accepting it."


async def test_saving_flagged_text_unchanged_is_refused(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    flagged = body["suggestions"][1]
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{flagged['id']}",
        json={"decision": "edit", "text": flagged["proposed_text"]},
    )
    assert response.status_code == 422
    assert message(response) == "Please change the flagged part, or reject this suggestion."


async def test_an_edit_clears_flags(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid, body = await generated(client, llm)
    flagged = body["suggestions"][1]["id"]
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{flagged}",
        json={"decision": "edit", "text": "Tutored students in statistics"},
    )
    edited = response.json()["suggestions"][1]
    assert (edited["status"], edited["flags"]) == ("edited", [])


async def test_an_old_id_after_regeneration_is_refused(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    old = body["suggestions"][0]["id"]
    await generate(client, llm, sid, rewrite("exp1.b2", "Cleaned survey data"))
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{old}", json={"decision": "reject"}
    )
    assert response.status_code == 422
    assert message(response) == "That suggestion no longer exists. Please reload."


async def test_deciding_on_out_of_date_suggestions_is_409(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    store.get(sid).mark_dependents_stale(changed="resume")
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{body['suggestions'][0]['id']}",
        json={"decision": "reject"},
    )
    assert response.status_code == 409


async def test_an_unknown_decision_is_a_shape_error(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{body['suggestions'][0]['id']}",
        json={"decision": "approve"},
    )
    assert response.status_code == 422


async def test_an_edit_over_1000_characters_is_refused_by_the_body_model(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """E3 after change 4: the request model caps the text; nothing changes."""
    sid, body = await generated(client, llm)
    first = body["suggestions"][0]
    response = await client.patch(
        f"/api/sessions/{sid}/suggestions/{first['id']}",
        json={"decision": "edit", "text": "x" * 1_001},
    )
    assert response.status_code == 422
    after = (await client.get(f"/api/sessions/{sid}")).json()["suggestions"][0]
    assert after == first


# --- POST /facts (moved from test_requirements.py; body changed by F1) ----------------


async def test_confirm_with_a_real_detail_clears_the_flag(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    flagged = body["suggestions"][1]["id"]
    response = await client.post(
        f"/api/sessions/{sid}/facts",
        json={"suggestion_id": flagged, "answer": "I taught an AWS workshop"},
    )
    assert response.status_code == 200
    after = response.json()
    fact = after["facts"][-1]
    assert fact["answer"] == "I taught an AWS workshop"
    assert fact["requirement"] is None
    assert after["suggestions"][1]["flags"] == []
    assert after["suggestions"][1]["source_ids"][-1] == fact["id"]


async def test_confirm_with_yes_leaves_the_flag(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid, body = await generated(client, llm)
    flagged = body["suggestions"][1]["id"]
    response = await client.post(
        f"/api/sessions/{sid}/facts", json={"suggestion_id": flagged, "answer": "yes"}
    )
    assert response.json()["suggestions"][1]["flags"] == ["unsupported_term:AWS"]


async def test_confirming_a_clean_suggestion_is_refused(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    response = await client.post(
        f"/api/sessions/{sid}/facts",
        json={"suggestion_id": body["suggestions"][0]["id"], "answer": "It is true"},
    )
    assert response.status_code == 422
    assert message(response) == "This suggestion has no warning to confirm."


@pytest.mark.parametrize(
    "payload", [{"answer": "no suggestion named"}, {"suggestion_id": "sug1", "answer": "a" * 1_001}]
)
async def test_fact_body_shape_is_enforced(
    client: AsyncClient, llm: FakeLLMClient, payload: dict[str, str]
) -> None:
    sid, _ = await generated(client, llm)
    assert (await client.post(f"/api/sessions/{sid}/facts", json=payload)).status_code == 422


# --- Round trip: what the server hands out must be accepted back ----------------------


async def test_every_suggestion_id_and_source_round_trips(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid, body = await generated(client, llm)
    live = {item["id"] for item in body["resume_items"]} | {f["id"] for f in body["facts"]}
    for suggestion in body["suggestions"]:
        assert set(suggestion["source_ids"]) <= live
        response = await client.patch(
            f"/api/sessions/{sid}/suggestions/{suggestion['id']}", json={"decision": "reject"}
        )
        assert response.status_code == 200, response.text
