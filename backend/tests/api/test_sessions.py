"""API tests for the session routes (FR-101, FR-102, FR-905, NFR-203, NFR-804)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store


@pytest.fixture(autouse=True)
def _clean_store() -> Iterator[None]:
    """Each test gets a fresh store; sessions never leak between tests."""
    store._sessions.clear()
    store._locks.clear()
    yield
    store._sessions.clear()
    store._locks.clear()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


def _new_session(client: TestClient) -> str:
    response = client.post("/api/sessions")
    assert response.status_code == 201
    return str(response.json()["session_id"])


# --- FR-101: session creation ----------------------------------------------


def test_create_session_returns_an_id(client: TestClient) -> None:
    session_id = _new_session(client)
    assert len(session_id) == 22  # token_urlsafe(16)


def test_each_session_is_distinct(client: TestClient) -> None:
    assert _new_session(client) != _new_session(client)


# --- The read model ---------------------------------------------------------


def test_get_returns_the_session_state(client: TestClient) -> None:
    session_id = _new_session(client)
    body = client.get(f"/api/sessions/{session_id}").json()
    assert body["session_id"] == session_id
    assert body["current_step"] == 1
    assert body["resume_items"] == []


def test_get_never_returns_the_writing_sample(client: TestClient) -> None:
    """NFR-101: accepted on the way in, never echoed back."""
    session_id = _new_session(client)
    store.get(session_id).writing_sample = "a paragraph the user pasted"
    body = client.get(f"/api/sessions/{session_id}").json()
    assert "writing_sample" not in body
    assert "a paragraph the user pasted" not in str(body)


def test_export_block_is_computed_server_side(client: TestClient) -> None:
    """NFR-210: the browser is never asked to decide whether export is permitted."""
    session_id = _new_session(client)
    body = client.get(f"/api/sessions/{session_id}").json()
    assert body["export_blocked"] is True  # no name yet (FR-133)
    assert body["export_block_reasons"]


# --- NFR-203: unknown sessions ----------------------------------------------


def test_unknown_session_is_404_with_the_right_code(client: TestClient) -> None:
    response = client.get("/api/sessions/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SESSION_NOT_FOUND"


def test_404_body_uses_the_envelope(client: TestClient) -> None:
    body = client.get("/api/sessions/nope").json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}


# --- FR-905: the wizard step ------------------------------------------------


def test_put_step_persists_and_get_returns_it(client: TestClient) -> None:
    """The reload path that was broken until the team caught it: current_step
    was declared and returned, but nothing ever wrote it."""
    session_id = _new_session(client)
    response = client.put(f"/api/sessions/{session_id}/step", json={"step": 7})
    assert response.status_code == 200
    assert response.json()["current_step"] == 7
    # A fresh GET - the reload - returns the saved position, not step 1.
    assert client.get(f"/api/sessions/{session_id}").json()["current_step"] == 7


@pytest.mark.parametrize("step", [1, 2, 5, 8, 9])
def test_every_valid_step_is_accepted(client: TestClient, step: int) -> None:
    session_id = _new_session(client)
    response = client.put(f"/api/sessions/{session_id}/step", json={"step": step})
    assert response.status_code == 200
    assert response.json()["current_step"] == step


@pytest.mark.parametrize("step", [0, 10, -1, 100])
def test_out_of_range_step_is_422_invalid_input(client: TestClient, step: int) -> None:
    session_id = _new_session(client)
    response = client.put(f"/api/sessions/{session_id}/step", json={"step": step})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_INPUT"


def test_step_change_marks_nothing_stale(client: TestClient) -> None:
    """FR-905: navigation is not a content change."""
    session_id = _new_session(client)
    state = store.get(session_id)
    for flag in ("matches", "suggestions", "cover_letter"):
        state.mark_generated(flag)  # type: ignore[arg-type]

    for step in (2, 5, 9, 3):
        body = client.put(f"/api/sessions/{session_id}/step", json={"step": step}).json()
        assert body["stale"] == {"matches": False, "suggestions": False, "cover_letter": False}


def test_back_navigation_does_not_invalidate_results(client: TestClient) -> None:
    session_id = _new_session(client)
    state = store.get(session_id)
    state.mark_generated("matches")
    client.put(f"/api/sessions/{session_id}/step", json={"step": 9})
    client.put(f"/api/sessions/{session_id}/step", json={"step": 2})  # Back
    assert client.get(f"/api/sessions/{session_id}").json()["stale"]["matches"] is False


def test_step_on_an_unknown_session_is_404(client: TestClient) -> None:
    response = client.put("/api/sessions/nope/step", json={"step": 3})
    assert response.status_code == 404


# --- NFR-804: a 422 carries the server's own message -------------------------


def test_422_message_is_specific_not_the_uniform_one(client: TestClient) -> None:
    """The uniform message belongs to LLM_UNAVAILABLE (502), not to 422."""
    session_id = _new_session(client)
    message = client.put(f"/api/sessions/{session_id}/step", json={"step": 42}).json()["error"][
        "message"
    ]
    assert message != "We could not generate that. Please retry."
    assert message  # something actionable was said


def test_422_message_exposes_no_field_paths(client: TestClient) -> None:
    """NFR-209: FastAPI's default body echoes internal model attribute names."""
    session_id = _new_session(client)
    body = client.put(f"/api/sessions/{session_id}/step", json={"nope": 1}).json()
    message = body["error"]["message"]
    for token in ("body", "loc", "pydantic", "ctx", "step", "/Users", ".py"):
        assert token not in message


def test_malformed_body_still_uses_the_envelope(client: TestClient) -> None:
    session_id = _new_session(client)
    body = client.put(f"/api/sessions/{session_id}/step", json={"step": "seven"}).json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "INVALID_INPUT"


# --- SECURITY-04 is checked in its own module; smoke-check one route here ----


def test_health_is_reachable(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_interactive_docs_are_disabled(client: TestClient) -> None:
    """SECURITY-09: no framework surface that was not asked for."""
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
