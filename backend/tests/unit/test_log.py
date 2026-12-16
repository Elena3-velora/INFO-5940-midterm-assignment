"""Logging tests (NFR-103, SECURITY-03, P8, P-NFRD-7)."""

from __future__ import annotations

import ast
import inspect
import logging
from collections.abc import Mapping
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

    #: The only annotations a parameter may have. `str | None` appears twice and
    #: both are IDs the server minted, named so in ID_PARAMS below -- no other
    #: parameter may be a string at all. A new `str` parameter, which is the exact
    #: change that would reopen the content-leak path, is still rejected here.
    ID_PARAMS = {"session_id", "item_id"}
    allowed = {
        "event": LogEvent,
        "return": type(None),
        **dict.fromkeys(ID_PARAMS, str | None),
    }

    for name, hint in hints.items():
        if name in allowed:
            assert hint == allowed[name], f"{name} changed type"
        else:
            # Everything else is a number, or a mapping of names to numbers.
            assert hint in (int | None, Mapping[str, int] | None), (
                f"{name}: {hint} could carry user content (NFR-103)"
            )

    for name in hints:
        if name not in {"event", "return"}:
            assert sig.parameters[name].kind is inspect.Parameter.KEYWORD_ONLY


def test_counts_can_only_carry_numbers() -> None:
    """`counts` is the one structured parameter; its values are ints by type.

    Added 2026-12-16 for Unit 2, which logs several named figures per flow. Keys
    are developer-written literals at the call site, exactly like the parameter
    names; values are typed, so logging text through it is a type error.
    """
    value_type = get_type_hints(log_event)["counts"]
    assert value_type == Mapping[str, int] | None


#: The 15 events Foundation defined. A later unit may ADD members -- the enum is
#: the extension point -- but removing one would break whoever logs it.
FOUNDATION_EVENTS = frozenset(
    {
        "session_created",
        "session_expired",
        "session_busy",
        "resume_parsed",
        "jd_received",
        "llm_call_started",
        "llm_call_succeeded",
        "llm_call_retried",
        "llm_call_failed",
        "llm_refusal_fallback",
        "verification_run",
        "suggestion_flagged",
        "export_built",
        "export_blocked",
        "step_changed",
    }
)


def test_event_is_a_closed_vocabulary() -> None:
    """CHANGED 2026-12-16: was `len(list(LogEvent)) == 15`.

    A hardcoded count made every unit's first log event a test failure, which
    teaches the next person to edit the number rather than think. The property
    that actually matters is that `event` is a closed enum of snake_case names
    with no free-text escape hatch -- so that is what is asserted, plus that
    Foundation's 15 are all still present.
    """
    for member in LogEvent:
        assert member.value == member.name
        assert member.name.islower()
        assert member.name.replace("_", "").isalnum()
    assert {m.name for m in LogEvent} >= FOUNDATION_EVENTS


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
