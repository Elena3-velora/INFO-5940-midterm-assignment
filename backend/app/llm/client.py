"""The LLM boundary - the only module that imports `anthropic` (NFR-301).

Three patterns live here because one constraint puts them here: there is one call
site to get right, not six.

  P1  single-owner timeout      - one 120s budget for the whole call (NFR-404)
  P2  bounded retry             - at most one, transient only (NFR-307, NFR-308)
  P3  server-side refusal fallback - betas + fallbacks (NFR-309, NFR-302)

No caller passes a timeout and no caller can extend the deadline.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol

import anthropic
from anthropic import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)
from anthropic.types.beta import BetaOutputConfigParam
from pydantic import BaseModel

from app.config import ANTHROPIC_BASE_URL, settings
from app.errors import LLMError
from app.log import LogEvent, log_event

#: NFR-406: one named constant, every call. On claude-opus-5-5 thinking is always
#: on and counts toward max_tokens, so a smaller ceiling truncates a high-effort
#: response mid-sentence - which NFR-303 would then report as a generic failure.
MAX_TOKENS = 16_000

#: NFR-404: one total budget covering the first attempt, the retry delay, the
#: retry, and any NFR-309 fallback. The frontend gives up at 150s, so the server
#: always fails first.
DEADLINE_SECONDS = 120.0

#: NFR-307: one retry, after a short delay.
RETRY_DELAY_SECONDS = 2.0

#: Do not start a retry that the deadline cannot accommodate.
MIN_ATTEMPT_SECONDS = 3.0

#: NFR-309: the server-side refusal fallback.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

#: Transient failures worth one retry. APITimeoutError is deliberately absent -
#: see the ordering note in structured().
_TRANSIENT = (APIConnectionError, RateLimitError, InternalServerError)

#: The SDK's own effort vocabulary. Typing it rules out a silent typo such as
#: "higth", which would otherwise reach the API as an invalid value at runtime.
Effort = Literal["low", "medium", "high", "xhigh", "max"]


def _utcnow() -> datetime:
    return datetime.now(UTC)


class SupportsStructured(Protocol):
    """What services depend on. Both LLMClient and FakeLLMClient satisfy it."""

    async def structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T], effort: Effort = "medium"
    ) -> T: ...


class LLMClient:
    """One structured-output call, with the deadline, the retry and the fallback."""

    def __init__(
        self,
        clock: Callable[[], datetime] = _utcnow,
        client: Any | None = None,
    ) -> None:
        # NFR-308: max_retries=0. The SDK default is 2 AND it retries timeouts,
        # so leaving it alone would stack with the retry below: a 120s attempt
        # times 3 is 360s, three times the whole budget.
        # api_key and base_url are passed EXPLICITLY, so the SDK cannot fall
        # back to ANTHROPIC_AUTH_TOKEN or a redirected ANTHROPIC_BASE_URL left
        # in the shell: backend/.env is the only thing that decides which key
        # goes where (NFR-403, team review 2026-12-16).
        self._client = client or anthropic.AsyncAnthropic(
            api_key=settings.api_key,
            base_url=ANTHROPIC_BASE_URL,
            max_retries=0,
        )
        # Injected for the same reason the store's is: a deadline test that
        # actually waited 120 seconds would never be run.
        self._clock = clock

    def _remaining(self, deadline: datetime) -> float:
        return (deadline - self._clock()).total_seconds()

    async def structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T], effort: Effort = "medium"
    ) -> T:
        """Issue one structured call and return the parsed model.

        Raises LLMError on every failure path. Never returns partial data
        (NFR-304).
        """
        deadline = self._clock() + timedelta(seconds=DEADLINE_SECONDS)
        attempt = 0
        log_event(LogEvent.llm_call_started, chars=len(system) + len(user))

        while True:
            attempt += 1
            remaining = self._remaining(deadline)
            if remaining <= 0:
                raise LLMError("deadline exhausted before attempt")

            try:
                response = await self._call(
                    system=system, user=user, schema=schema, effort=effort, timeout=remaining
                )
            # ORDERING IS LOAD-BEARING (NFR-307.1): APITimeoutError is a SUBCLASS
            # of APIConnectionError. Put the parent clause first and timeouts are
            # retried silently - which passes review and every test that does not
            # simulate a timeout.
            except APITimeoutError:
                log_event(LogEvent.llm_call_failed, count=attempt)
                raise LLMError("timeout") from None
            except _TRANSIENT as exc:
                if attempt > 1 or not self._can_retry(deadline):
                    log_event(LogEvent.llm_call_failed, count=attempt)
                    raise LLMError(f"transient failure: {type(exc).__name__}") from None
                log_event(LogEvent.llm_call_retried, count=attempt)
                await asyncio.sleep(RETRY_DELAY_SECONDS)
                continue
            # Everything else the SDK can raise -- 401, 403, 400, an unknown
            # 5xx shape, a client-side encoding error -- is permanent, so it is
            # not retried, but it IS an LLMError.
            #
            # ADDED 2026-12-16 (Unit 5 Step 13.5, found by running the app
            # against a rejected key). The docstring above already promised
            # "Raises LLMError on every failure path" and NFR-303 requires one
            # uniform message; without this clause an AuthenticationError
            # escaped as a bare 500, and the FR-120 fallback -- which exists so
            # the user is never stuck on the upload screen -- never fired. No
            # test caught it: every test simulated a failure the tuples above
            # already name.
            except Exception as exc:
                log_event(LogEvent.llm_call_failed, count=attempt)
                raise LLMError(f"permanent failure: {type(exc).__name__}") from None

            return self._parse(response, schema=schema, attempt=attempt)

    def _can_retry(self, deadline: datetime) -> bool:
        """NFR-307: retry only if enough of the budget remains for it to finish."""
        return self._remaining(deadline) > RETRY_DELAY_SECONDS + MIN_ATTEMPT_SECONDS

    async def _call(
        self,
        *,
        system: str,
        user: str,
        schema: type[BaseModel],
        effort: Effort,
        timeout: float,
    ) -> Any:
        # NFR-302 as amended: the BETA parse method. `betas` and `fallbacks` do
        # not exist on client.messages.parse - switching back raises TypeError.
        return await self._client.beta.messages.parse(
            model=settings.llm_model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=schema,
            # NFR-306: the default effort on claude-opus-5-5 is "medium", so
            # "high" must be passed explicitly - it is never inherited.
            output_config=BetaOutputConfigParam(effort=effort),
            betas=[FALLBACK_BETA],  # NFR-309
            fallbacks="default",
            timeout=timeout,  # P1: always the remaining budget, never a fixed number
        )

    def _parse[T: BaseModel](self, response: Any, *, schema: type[T], attempt: int) -> T:
        stop_reason = getattr(response, "stop_reason", None)
        parsed = getattr(response, "parsed_output", None)

        if stop_reason == "refusal":
            # NFR-309's fallback already ran server-side inside this call. A
            # refusal here means the fallback refused too: no second fallback,
            # no retry, straight to NFR-303's uniform message.
            log_event(LogEvent.llm_refusal_fallback, count=attempt)
            raise LLMError("refusal survived the fallback")
        if stop_reason == "max_tokens":
            raise LLMError("max_tokens")
        if parsed is None:
            raise LLMError("no parsed output")

        if not isinstance(parsed, schema):
            # Structured output is schema-validated by the SDK, so this should be
            # unreachable. Checking anyway keeps NFR-304 true by construction
            # rather than by trust: nothing unvalidated leaves this method.
            raise LLMError(f"parsed output was {type(parsed).__name__}, expected {schema.__name__}")

        log_event(LogEvent.llm_call_succeeded, count=attempt)
        return parsed
