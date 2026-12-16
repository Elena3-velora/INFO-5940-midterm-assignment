"""Step 8: the six Unit 2 routes, through the real app.

Includes the round-trip tests: every value the server hands the browser is fed
back in and must be accepted. That is the shape of test that would have caught
Unit 5's EntryRef bug, where both halves were individually correct and nothing
checked the join.
"""

from __future__ import annotations

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api import deps
from app.llm.fake import FakeLLMClient
from app.main import app
from app.models.jd import (
    ProposedMatch,
    ProposedMatches,
    ProposedQuestion,
    ProposedQuestions,
    ProposedRequirements,
)

JD = "We need a data analyst. Python required. SQL required. AWS required. Docker required."
RESUME_ITEMS = [
    {"id": "exp1.h", "text": "Data Analyst Intern", "section": "experience", "kind": "heading"},
]


@pytest.fixture
def llm() -> FakeLLMClient:
    fake = FakeLLMClient()
    app.dependency_overrides[deps.get_llm_client] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
async def client() -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def new_session(client: AsyncClient) -> str:
    response = await client.post("/api/sessions")
    return str(response.json()["session_id"])


async def submit_jd(
    client: AsyncClient, llm: FakeLLMClient, sid: str, *requirements: str
) -> dict[str, Any]:
    llm.register(ProposedRequirements, ProposedRequirements(requirements=list(requirements)))
    response = await client.post(f"/api/sessions/{sid}/jd", json={"text": JD})
    assert response.status_code == 200, response.text
    return dict(response.json())


# --- POST /jd -------------------------------------------------------------------


async def test_submitting_a_jd_returns_the_requirements(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await new_session(client)

    body = await submit_jd(client, llm, sid, "Python", "SQL")

    assert body["requirements"] == ["Python", "SQL"]
    assert body["jd_text"] == JD


async def test_an_empty_jd_is_a_422(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)

    response = await client.post(f"/api/sessions/{sid}/jd", json={"text": "   "})

    assert response.status_code == 422
    assert "paste the job description" in response.json()["error"]["message"]


async def test_an_oversized_jd_is_a_422(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)

    response = await client.post(f"/api/sessions/{sid}/jd", json={"text": "a" * 15_001})

    assert response.status_code == 422
    assert "15,000" in response.json()["error"]["message"]


async def test_an_unknown_session_is_a_404(client: AsyncClient, llm: FakeLLMClient) -> None:
    """NFR-203: the API never confirms whether a session ID exists."""
    response = await client.post("/api/sessions/nope/jd", json={"text": JD})

    assert response.status_code == 404


async def test_a_new_jd_replaces_the_requirements(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Old")

    body = await submit_jd(client, llm, sid, "New")

    assert body["requirements"] == ["New"]


# --- PATCH /requirements ----------------------------------------------------------


async def test_editing_the_requirement_list(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python", "SQL", "Docker")

    response = await client.patch(
        f"/api/sessions/{sid}/requirements",
        json=[{"op": "delete", "index": 0}, {"op": "delete", "index": 1}],
    )

    assert response.status_code == 200
    assert response.json()["requirements"] == ["Docker"]


async def test_a_duplicate_edit_is_a_422(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python", "SQL")

    response = await client.patch(
        f"/api/sessions/{sid}/requirements", json=[{"op": "add", "text": "python"}]
    )

    assert response.status_code == 422
    assert "already have that requirement" in response.json()["error"]["message"]


async def test_emptying_the_list_is_a_422(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")

    response = await client.patch(
        f"/api/sessions/{sid}/requirements", json=[{"op": "delete", "index": 0}]
    )

    assert response.status_code == 422
    assert "at least one requirement" in response.json()["error"]["message"]


async def test_an_overlong_requirement_is_rejected(client: AsyncClient, llm: FakeLLMClient) -> None:
    """R7 at the edge, by the Pydantic max_length."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")

    response = await client.patch(
        f"/api/sessions/{sid}/requirements", json=[{"op": "add", "text": "a" * 301}]
    )

    assert response.status_code == 422


async def test_a_malformed_edit_is_rejected(client: AsyncClient, llm: FakeLLMClient) -> None:
    """R1: add without text."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")

    response = await client.patch(f"/api/sessions/{sid}/requirements", json=[{"op": "add"}])

    assert response.status_code == 422


# --- POST /requirements/match -------------------------------------------------------


async def run_match(
    client: AsyncClient, llm: FakeLLMClient, sid: str, *matches: ProposedMatch
) -> dict[str, Any]:
    llm.register(ProposedMatches, ProposedMatches(matches=list(matches)))
    response = await client.post(f"/api/sessions/{sid}/requirements/match")
    assert response.status_code == 200, response.text
    return dict(response.json())


async def test_matching_returns_one_match_per_requirement(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """MI-1 through the real app."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python", "SQL", "AWS")

    body = await run_match(
        client, llm, sid, ProposedMatch(requirement_number=1, status="not_found")
    )

    assert [m["requirement"] for m in body["matches"]] == ["Python", "SQL", "AWS"]
    assert body["stale"]["matches"] is False


async def test_matching_without_requirements_is_a_422(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await new_session(client)

    response = await client.post(f"/api/sessions/{sid}/requirements/match")

    assert response.status_code == 422


async def test_a_rerun_marks_suggestions_and_the_cover_letter(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """The team's addition, through the real app."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")
    await run_match(client, llm, sid, ProposedMatch(requirement_number=1, status="not_found"))
    # Pretend both downstream results exist.
    deps.store.get(sid).mark_generated("suggestions")
    deps.store.get(sid).mark_generated("cover_letter")

    body = await run_match(
        client, llm, sid, ProposedMatch(requirement_number=1, status="not_found")
    )

    assert body["stale"]["suggestions"] is True
    assert body["stale"]["cover_letter"] is True
    assert body["stale"]["matches"] is False


# --- POST /questions and the answer route ---------------------------------------------


async def generate(
    client: AsyncClient, llm: FakeLLMClient, sid: str, *questions: ProposedQuestion
) -> dict[str, Any]:
    llm.register(ProposedQuestions, ProposedQuestions(questions=list(questions)))
    response = await client.post(f"/api/sessions/{sid}/questions")
    assert response.status_code == 200, response.text
    return dict(response.json())


async def test_questions_are_returned_in_the_session_state(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """F1: the field the response was missing. Without it, a reload loses these."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python", "SQL")
    await run_match(client, llm, sid, ProposedMatch(requirement_number=1, status="not_found"))

    body = await generate(
        client, llm, sid, ProposedQuestion(requirement_number=1, question="Used Python?")
    )

    assert [q["question"] for q in body["questions"]] == [
        "Used Python?",
        "Do you have experience with this: SQL?",
    ]
    assert body["questions"][0]["state"] == "unanswered"


async def test_a_reload_keeps_the_questions(client: AsyncClient, llm: FakeLLMClient) -> None:
    """The whole point of F1, asserted through GET rather than the mutation."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")
    await run_match(client, llm, sid, ProposedMatch(requirement_number=1, status="not_found"))
    await generate(client, llm, sid, ProposedQuestion(requirement_number=1, question="Used it?"))

    reloaded = await client.get(f"/api/sessions/{sid}")

    assert [q["question"] for q in reloaded.json()["questions"]] == ["Used it?"]


async def test_answering_creates_a_fact_linked_to_its_requirement(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")
    await run_match(client, llm, sid, ProposedMatch(requirement_number=1, status="not_found"))
    body = await generate(
        client, llm, sid, ProposedQuestion(requirement_number=1, question="Used Python?")
    )
    question_id = body["questions"][0]["id"]

    response = await client.post(
        f"/api/sessions/{sid}/questions/{question_id}/answer",
        json={"outcome": "answer", "answer": "Yes, at my internship."},
    )

    assert response.status_code == 200
    fact = response.json()["facts"][0]
    assert fact["requirement"] == "Python"
    assert fact["answer"] == "Yes, at my internship."
    assert response.json()["questions"][0]["state"] == "answered"


async def test_the_match_status_is_unchanged_by_an_answer(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """Decision 5, through the real app."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")
    await run_match(client, llm, sid, ProposedMatch(requirement_number=1, status="not_found"))
    body = await generate(
        client, llm, sid, ProposedQuestion(requirement_number=1, question="Used Python?")
    )

    response = await client.post(
        f"/api/sessions/{sid}/questions/{body['questions'][0]['id']}/answer",
        json={"outcome": "answer", "answer": "Yes"},
    )

    assert response.json()["matches"][0]["status"] == "not_found"


async def test_answering_twice_is_a_422(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python")
    await run_match(client, llm, sid, ProposedMatch(requirement_number=1, status="not_found"))
    body = await generate(
        client, llm, sid, ProposedQuestion(requirement_number=1, question="Used Python?")
    )
    question_id = body["questions"][0]["id"]
    path = f"/api/sessions/{sid}/questions/{question_id}/answer"
    await client.post(path, json={"outcome": "no"})

    response = await client.post(path, json={"outcome": "no"})

    assert response.status_code == 422
    assert "already answered" in response.json()["error"]["message"]


async def test_an_unknown_question_id_is_a_422(client: AsyncClient, llm: FakeLLMClient) -> None:
    sid = await new_session(client)

    response = await client.post(
        f"/api/sessions/{sid}/questions/q99/answer", json={"outcome": "skip"}
    )

    assert response.status_code == 422
    assert "no longer available" in response.json()["error"]["message"]


async def test_an_answer_over_the_cap_is_rejected(client: AsyncClient, llm: FakeLLMClient) -> None:
    """A6 at the edge."""
    sid = await new_session(client)

    response = await client.post(
        f"/api/sessions/{sid}/questions/q1/answer",
        json={"outcome": "answer", "answer": "a" * 1_001},
    )

    assert response.status_code == 422


async def test_no_with_an_answer_is_rejected(client: AsyncClient, llm: FakeLLMClient) -> None:
    """A5."""
    sid = await new_session(client)

    response = await client.post(
        f"/api/sessions/{sid}/questions/q1/answer",
        json={"outcome": "no", "answer": "something"},
    )

    assert response.status_code == 422


# --- POST /facts (FR-330, shared with Unit 3) ------------------------------------------


async def test_creating_a_fact_from_the_suggestions_screen(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await new_session(client)

    response = await client.post(
        f"/api/sessions/{sid}/facts",
        json={"question": "Is this true?", "answer": "Yes, I led that project."},
    )

    assert response.status_code == 200
    fact = response.json()["facts"][0]
    assert fact["answer"] == "Yes, I led that project."
    # No requirement: a fact from a suggestion is not raised against one.
    assert fact["requirement"] is None


async def test_a_fact_over_the_answer_cap_is_rejected(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    sid = await new_session(client)

    response = await client.post(
        f"/api/sessions/{sid}/facts", json={"question": "?", "answer": "a" * 1_001}
    )

    assert response.status_code == 422


# --- Round trips: the server's own output must be acceptable back ------------------------


async def test_every_requirement_index_is_usable_as_an_edit_index(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """Round trip. Feeds each rendered position straight back as an edit index."""
    sid = await new_session(client)
    body = await submit_jd(client, llm, sid, "Python", "SQL", "AWS")

    for index in range(len(body["requirements"])):
        response = await client.patch(
            f"/api/sessions/{sid}/requirements",
            json=[{"op": "edit", "index": index, "text": f"Edited {index}"}],
        )
        assert response.status_code == 200, f"index {index} was rejected: {response.text}"


async def test_every_question_id_is_usable_as_an_answer_target(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """Round trip. The Unit 5 EntryRef bug was exactly this test, absent."""
    sid = await new_session(client)
    await submit_jd(client, llm, sid, "Python", "SQL", "AWS")
    await run_match(client, llm, sid, ProposedMatch(requirement_number=1, status="not_found"))
    body = await generate(client, llm, sid)

    assert body["questions"], "the fixture must produce questions for this to mean anything"
    for question in body["questions"]:
        response = await client.post(
            f"/api/sessions/{sid}/questions/{question['id']}/answer", json={"outcome": "skip"}
        )
        assert response.status_code == 200, f"{question['id']} was rejected: {response.text}"


async def test_every_evidence_id_resolves_to_a_live_item(
    client: AsyncClient, llm: FakeLLMClient
) -> None:
    """MI-4 from the outside: the browser is never handed a citation it cannot show."""
    sid = await new_session(client)
    state = deps.store.get(sid)
    from app.models import ResumeItem

    state.resume_items = [
        ResumeItem(
            id="exp1.h",
            text="Data Analyst Intern",
            section="experience",
            kind="heading",
            entry_id="exp1",
        )
    ]
    await submit_jd(client, llm, sid, "Python")

    body = await run_match(
        client,
        llm,
        sid,
        ProposedMatch(requirement_number=1, status="found", evidence_ids=["exp1.h", "ghost1"]),
    )

    live = {item["id"] for item in body["resume_items"]} | {f["id"] for f in body["facts"]}
    for match in body["matches"]:
        assert all(evidence in live for evidence in match["evidence_ids"])
