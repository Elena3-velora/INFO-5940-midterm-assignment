"""Shared fixtures. No test in this suite needs an API key or a network."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest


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
