"""FakeLLMClient (NFR-501, Functional Design Q10).

Unit and API tests use this. They never require an API key or a network.

CORRECTED 2026-12-16 (code review). The first implementation registered results
in one FIFO queue regardless of schema, and exposed `calls` as a list of dicts.
Both contradicted the approved design (business-logic-model.md section 4), and
the queue was the more damaging of the two: Q10 chose registration BY SCHEMA
TYPE precisely so a unit with two LLM calls -- Unit 2 extracts requirements and
then matches them -- can register each independently and not have its tests
break when the call order changes.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass

from pydantic import BaseModel

from app.errors import LLMError
from app.llm.client import Effort


@dataclass(frozen=True)
class FakeCall:
    """One structured() call as received.

    Makes property P-CI-1 testable: a test can run a whole flow and assert that
    no contact detail appears in any prompt actually sent.
    """

    system: str
    user: str
    schema: type[BaseModel]
    effort: Effort


class FakeLLMClient:
    """Returns pre-registered Pydantic objects, keyed by schema.

    Register either a model instance (returned) or an LLMError (raised), so a
    test can script a success, a failure, or a sequence of both.
    """

    def __init__(self) -> None:
        self._results: dict[type[BaseModel], deque[BaseModel | LLMError]] = defaultdict(deque)
        self._calls: list[FakeCall] = []

    def register(self, schema: type[BaseModel], result: BaseModel | LLMError) -> None:
        """Queue `result` for the next structured() call with this schema.

        Two registrations for one schema queue in order (Q10 = A).
        """
        self._results[schema].append(result)

    def calls(self) -> list[FakeCall]:
        """Every (system, user, schema, effort) received."""
        return list(self._calls)

    async def structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T], effort: Effort = "medium"
    ) -> T:
        self._calls.append(FakeCall(system=system, user=user, schema=schema, effort=effort))
        queue = self._results.get(schema)
        if not queue:
            # Failing loud matters more than it looks: returning None for an
            # unregistered schema would let a test that never exercised the call
            # it believed it was testing still pass green.
            raise AssertionError(
                f"FakeLLMClient had no result registered for a {schema.__name__} call"
            )
        result = queue.popleft()
        if isinstance(result, LLMError):
            raise result
        if not isinstance(result, schema):
            raise AssertionError(
                f"FakeLLMClient was asked for {schema.__name__} but holds {type(result).__name__}"
            )
        return result

    @property
    def call_count(self) -> int:
        return len(self._calls)
