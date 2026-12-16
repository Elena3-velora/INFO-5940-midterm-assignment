"""SECURITY-04 tests - the rule the first compliance table wrongly filed as N/A."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.main import app
from app.middleware import SECURITY_HEADERS
from app.store import store

# A route that raises, so the 500 path can be checked too. Registered once at
# import: the 500 case is exactly where a missing nosniff matters most.
_boom = APIRouter()


@_boom.get("/api/_test_boom")
async def _raise() -> None:
    raise RuntimeError("deliberate")


app.include_router(_boom)


@pytest.fixture
def client() -> Iterator[TestClient]:
    # raise_server_exceptions=False so the handler's response is observed rather
    # than the exception being re-raised into the test.
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


REQUIRED = [
    "Content-Security-Policy",
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
]


def _responses(client: TestClient) -> dict[str, object]:
    session_id = str(client.post("/api/sessions").json()["session_id"])
    return {
        "200": client.get("/api/health"),
        "201": client.post("/api/sessions"),
        "404": client.get("/api/sessions/nope"),
        "422": client.put(f"/api/sessions/{session_id}/step", json={"step": 99}),
        "500": client.get("/api/_test_boom"),
    }


@pytest.mark.parametrize("header", REQUIRED)
def test_header_present_on_every_status(client: TestClient, header: str) -> None:
    for status, response in _responses(client).items():
        assert header in response.headers, f"{header} missing on {status}"  # type: ignore[union-attr]


def test_header_values_are_the_required_ones(client: TestClient) -> None:
    headers = client.get("/api/health").headers
    assert headers["Content-Security-Policy"] == "default-src 'self'"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_hsts_is_deliberately_absent(client: TestClient) -> None:
    """Section 8.1 marks the HSTS sub-bullet N/A: no TLS locally, and sending
    HSTS over plain HTTP is both ignored and wrong."""
    for response in _responses(client).values():
        assert "Strict-Transport-Security" not in response.headers  # type: ignore[union-attr]


def test_csp_has_no_unsafe_directives(client: TestClient) -> None:
    """SECURITY-04 verification criteria: no unsafe-inline, no unsafe-eval
    without a documented justification - so there is none to document."""
    csp = client.get("/api/health").headers["Content-Security-Policy"]
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp


def test_the_500_response_carries_no_internals(client: TestClient) -> None:
    """NFR-209, on the path most likely to leak."""
    response = client.get("/api/_test_boom")
    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "INTERNAL_ERROR", "message": "Something went wrong."}
    }
    body = response.text
    for token in ("Traceback", "RuntimeError", "deliberate", "/Users", ".py", "fastapi"):
        assert token not in body


def test_the_documented_header_set_is_what_ships(client: TestClient) -> None:
    assert set(SECURITY_HEADERS) == set(REQUIRED)
    store._sessions.clear()
