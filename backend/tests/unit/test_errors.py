"""Error hierarchy tests (NFR-209, NFR-303, NFR-310, NFR-804)."""

from __future__ import annotations

import inspect

import pytest

from app import errors
from app.errors import (
    InvalidInputError,
    LLMError,
    SessionBusyError,
    SessionNotFound,
    StaleResultError,
    StorywellError,
)

ALL_ERRORS = [
    cls
    for _, cls in inspect.getmembers(errors, inspect.isclass)
    if issubclass(cls, StorywellError) and cls is not StorywellError
]


def test_every_subclass_declares_the_three_attributes() -> None:
    assert ALL_ERRORS, "no subclasses found"
    for cls in ALL_ERRORS:
        assert cls.code and cls.code.isupper()
        assert 400 <= cls.http_status <= 599
        assert cls.public_message


def test_codes_are_unique() -> None:
    codes = [c.code for c in ALL_ERRORS]
    assert len(codes) == len(set(codes))


def test_codes_are_screaming_snake() -> None:
    for cls in ALL_ERRORS:
        assert cls.code.replace("_", "").isalnum() and cls.code == cls.code.upper()


# --- US-FOUNDATION-04 / NFR-303: one uniform message ------------------------


def test_llm_error_message_is_fixed_in_one_place() -> None:
    assert LLMError().public_message == "We could not generate that. Please retry."


def test_llm_error_never_leaks_caller_detail_to_the_client() -> None:
    """The guarantee is structural: detail is kept for logs, not for the user."""
    e = LLMError("stop_reason=refusal category=cyber")
    assert e.public_message == "We could not generate that. Please retry."
    assert e.detail == "stop_reason=refusal category=cyber"


def test_llm_error_identical_across_call_sites() -> None:
    messages = {LLMError(f"triggered at step {i}").public_message for i in range(1, 10)}
    assert len(messages) == 1


# --- NFR-310: two 409s with different codes --------------------------------


def test_stale_and_busy_share_409_but_not_code() -> None:
    assert StaleResultError.http_status == SessionBusyError.http_status == 409
    assert StaleResultError.code != SessionBusyError.code


def test_session_busy_message_is_the_approved_text() -> None:
    assert (
        SessionBusyError().public_message
        == "Your last request is still running. Please wait a moment and try again."
    )


# --- NFR-804: InvalidInputError carries the server's own message ------------


def test_invalid_input_keeps_a_specific_message() -> None:
    e = InvalidInputError("That file is not a PDF or DOCX.")
    assert e.public_message == "That file is not a PDF or DOCX."


def test_invalid_input_falls_back_to_a_default() -> None:
    assert InvalidInputError().public_message == "That input could not be used."


# --- NFR-209: no internals in any public message ---------------------------


FORBIDDEN = ("/Users", "backend/", "app.", "Traceback", "fastapi", "pydantic", ".py", "0x")


@pytest.mark.parametrize("cls", ALL_ERRORS)
def test_no_public_message_exposes_internals(cls: type[StorywellError]) -> None:
    message = cls.public_message
    for token in FORBIDDEN:
        assert token not in message, f"{cls.__name__} leaks {token!r}"


def test_status_mapping_matches_the_design() -> None:
    assert SessionNotFound.http_status == 404
    assert LLMError.http_status == 502  # 502, not 503 - services.md and tech-env section 9
    assert InvalidInputError.http_status == 422
