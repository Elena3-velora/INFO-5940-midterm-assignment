"""Shared fixtures. No test in this suite needs an API key or a network."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import settings

# PBT-08 (Build and Test, 2026-12-17): on every failure Hypothesis prints the
# shrunk failing input AND a `@reproduce_failure(...)` line that replays that
# exact case. Without print_blob it printed only the input, never a seed, which
# requirements.md §8.2 had claimed. A whole run can also be replayed with
# `pytest --hypothesis-seed=<n>`. Shrinking is left on (never disabled).
settings.register_profile("storywell", print_blob=True)
settings.load_profile("storywell")


@pytest.fixture
def clock() -> Callable[[], datetime]:
    """A controllable clock, so TTL and deadline tests never sleep."""

    class Clock:
        def __init__(self) -> None:
            self.now = datetime(2026, 12, 16, 12, 0, 0, tzinfo=UTC)

        def __call__(self) -> datetime:
            return self.now

        def advance(self, **kwargs: float) -> None:
            self.now += timedelta(**kwargs)

    return Clock()
