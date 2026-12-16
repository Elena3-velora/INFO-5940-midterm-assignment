"""FakeLLMClient (NFR-501, Functional Design Q10).

Unit and API tests use this. They never require an API key or a network.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable

from pydantic import BaseModel

from app.errors import LLMError
from app.llm.client import Effort


class FakeLLMClient:
    """Returns pre-registered Pydantic objects, one per call.

    Register either a model instance (returned) or an LLMError (raised), so a
    test can script a success, a failure, or a sequence of both.
    """

    def __init__(self, results: Iterable[BaseModel | LLMError] = ()) -> None:
        self._results: deque[BaseModel | LLMError] = deque(results)
        self.calls: list[dict[str, object]] = []

    def register(self, *results: BaseModel | LLMError) -> None:
        self._results.extend(results)

    async def structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T], effort: Effort = "medium"
    ) -> T:
        self.calls.append(
            {"system": system, "user": user, "schema": schema, "effort": effort}
        )
        if not self._results:
            raise AssertionError(
                f"FakeLLMClient had no result registered for a {schema.__name__} call"
            )
        result = self._results.popleft()
        if isinstance(result, LLMError):
            raise result
        if not isinstance(result, schema):
            raise AssertionError(
                f"FakeLLMClient was asked for {schema.__name__} "
                f"but holds {type(result).__name__}"
            )
        return result

    @property
    def call_count(self) -> int:
        return len(self.calls)
