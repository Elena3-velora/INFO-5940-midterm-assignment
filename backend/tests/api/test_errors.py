"""The error envelope contract (NFR-209, NFR-303, NFR-804, business-rules section 8)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store


@pytest.fixture(autouse=True)
def _clean_store() -> Iterator[None]:
    store._sessions.clear()
    store._locks.clear()
    yield
    store._sessions.clear()
    store._locks.clear()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_every_error_uses_the_same_envelope(client: TestClient) -> None:
    session_id = str(client.post("/api/sessions").json()["session_id"])
    for response in (
        client.get("/api/sessions/nope"),
        client.put(f"/api/sessions/{session_id}/step", json={"step": 99}),
        client.put(f"/api/sessions/{session_id}/step", json={}),
        client.get("/api/_test_boom"),
    ):
        body = response.json()
        assert set(body) == {"error"}, response.url
        assert set(body["error"]) == {"code", "message"}
        assert isinstance(body["error"]["code"], str)
        assert isinstance(body["error"]["message"], str)


def test_fastapi_validation_errors_are_remapped(client: TestClient) -> None:
    """FastAPI's default {"detail": [...]} both breaks the contract and echoes
    internal field paths, which NFR-209 forbids."""
    session_id = str(client.post("/api/sessions").json()["session_id"])
    body = client.put(f"/api/sessions/{session_id}/step", json={}).json()
    assert "detail" not in body
    assert body["error"]["code"] == "INVALID_INPUT"


def test_no_error_response_exposes_internals(client: TestClient) -> None:
    session_id = str(client.post("/api/sessions").json()["session_id"])
    for response in (
        client.get("/api/sessions/nope"),
        client.put(f"/api/sessions/{session_id}/step", json={"step": -5}),
        client.get("/api/_test_boom"),
    ):
        text = response.text
        for token in (
            "Traceback",
            "/Users",
            "site-packages",
            "fastapi/",
            "pydantic",
            '.py"',
            "starlette",
        ):
            assert token not in text, f"{token} leaked on {response.url}"


def test_unhandled_exception_is_a_bare_500(client: TestClient) -> None:
    response = client.get("/api/_test_boom")
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "INTERNAL_ERROR",
        "message": "Something went wrong.",
    }


def test_codes_match_the_documented_vocabulary(client: TestClient) -> None:
    """business-rules.md section 8."""
    session_id = str(client.post("/api/sessions").json()["session_id"])
    assert client.get("/api/sessions/x").json()["error"]["code"] == "SESSION_NOT_FOUND"
    assert (
        client.put(f"/api/sessions/{session_id}/step", json={"step": 0}).json()["error"]["code"]
        == "INVALID_INPUT"
    )
    assert client.get("/api/_test_boom").json()["error"]["code"] == "INTERNAL_ERROR"


# --- NFR-202: CORS ----------------------------------------------------------


def test_the_vite_origin_is_allowed(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_any_other_origin_gets_no_cors_grant(client: TestClient) -> None:
    for origin in ("http://evil.example", "http://localhost:3000", "https://localhost:5173"):
        response = client.get("/api/health", headers={"Origin": origin})
        assert "access-control-allow-origin" not in response.headers, origin


def test_credentials_are_not_allowed(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert "access-control-allow-credentials" not in response.headers
