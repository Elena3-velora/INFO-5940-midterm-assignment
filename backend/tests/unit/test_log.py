"""Logging tests (NFR-103, SECURITY-03, P8, P-NFRD-7)."""

from __future__ import annotations

import ast
import inspect
import logging
from pathlib import Path
from typing import get_type_hints

import pytest

from app.log import LogEvent, log_event

APP_DIR = Path(__file__).resolve().parents[2] / "app"


# --- P-NFRD-7: log_event cannot be called with content ---------------------


def test_no_parameter_accepts_free_text() -> None:
    """The guarantee is the signature, not a convention.

    This test fails if someone later adds a `str` parameter, which is the exact
    change that would silently reopen the content-leak path.
    """
    sig = inspect.signature(log_event)
    # `from __future__ import annotations` stringizes annotations, so resolve them.
    hints = get_type_hints(log_event)
    expected = {
        "event": LogEvent,
        "session_id": str | None,
        "item_id": str | None,
        "count": int | None,
        "chars": int | None,
        "ms": int | None,
        "return": type(None),
    }
    assert hints == expected
    for name in ("session_id", "item_id", "count", "chars", "ms"):
        assert sig.parameters[name].kind is inspect.Parameter.KEYWORD_ONLY


def test_event_is_a_closed_vocabulary() -> None:
    assert len(list(LogEvent)) == 15
    for member in LogEvent:
        assert member.value == member.name


def test_log_event_emits_only_permitted_fields(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="storywell"):
        log_event(LogEvent.resume_parsed, session_id="abc123", count=12, chars=4096, ms=87)
    line = caplog.records[0].getMessage()
    assert line == "event=resume_parsed session=abc123 count=12 chars=4096 ms=87"


def test_log_event_omits_absent_fields(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="storywell"):
        log_event(LogEvent.session_created, session_id="abc")
    assert caplog.records[0].getMessage() == "event=session_created session=abc"


@pytest.mark.parametrize("event", list(LogEvent))
def test_every_event_logs(event: LogEvent, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="storywell"):
        log_event(event)
    assert f"event={event.value}" in caplog.records[0].getMessage()


# --- tech-env section 7: print() is prohibited -----------------------------


def test_no_print_anywhere_in_app() -> None:
    """Walk the AST: a substring search also matches docstrings that mention print()."""
    offenders = []
    for path in APP_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
            ):
                offenders.append(f"{path.relative_to(APP_DIR)}:{node.lineno}")
    assert not offenders, f"print() found: {offenders}"
