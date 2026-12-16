"""LLM client tests - the retry, the deadline, the fallback.

A stub transport stands in for the SDK. No test here touches the real API, and
none needs a key (tech-env section 6).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from anthropic import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import BaseModel

from app.config import ANTHROPIC_BASE_URL, settings
from app.errors import LLMError
from app.llm import client as client_module
from app.llm.client import DEADLINE_SECONDS, MAX_TOKENS, LLMClient
from app.llm.fake import FakeLLMClient

T0 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=UTC)


class Answer(BaseModel):
    value: str


class Other(BaseModel):
    """A second schema, so per-schema registration can be told from a FIFO queue."""

    label: str


class FakeClock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


class StubResponse:
    def __init__(self, stop_reason: str | None = "end_turn", parsed: Any = None) -> None:
        self.stop_reason = stop_reason
        self.parsed_output = parsed


class StubParse:
    """Records call kwargs and plays a scripted list of outcomes."""

    def __init__(self, outcomes: list[Any], clock: FakeClock, elapsed: float = 1.0) -> None:
        self._outcomes = list(outcomes)
        self._clock = clock
        self._elapsed = elapsed
        self.calls: list[dict[str, Any]] = []

    async def parse(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        # Honour `timeout` the way the SDK does: an attempt cannot outlive the
        # timeout it was given. Without this the stub can spend more than the
        # whole budget, which no real call can do - and the deadline guarantee
        # would look broken when it is actually enforced through this parameter.
        budget = float(kwargs["timeout"])
        if self._elapsed > budget:
            self._clock.advance(budget)
            raise timeout_error()
        self._clock.advance(self._elapsed)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class StubSDK:
    def __init__(self, parse: StubParse) -> None:
        self.beta = type("Beta", (), {"messages": parse})()


def _request() -> httpx.Request:
    return httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def _response(status: int) -> httpx.Response:
    return httpx.Response(status_code=status, request=_request())


def rate_limit() -> RateLimitError:
    return RateLimitError("429", response=_response(429), body=None)


def server_error() -> InternalServerError:
    return InternalServerError("500", response=_response(500), body=None)


def connection_error() -> APIConnectionError:
    return APIConnectionError(request=_request())


def timeout_error() -> APITimeoutError:
    return APITimeoutError(request=_request())


def build(outcomes: list[Any], elapsed: float = 1.0) -> tuple[LLMClient, StubParse, FakeClock]:
    clock = FakeClock()
    parse = StubParse(outcomes, clock, elapsed=elapsed)
    return LLMClient(clock=clock, client=StubSDK(parse)), parse, clock


@pytest.fixture(autouse=True)
def _no_real_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """The 2-second retry delay is real in production and pointless in a test."""

    async def instant(_seconds: float) -> None:
        return None

    monkeypatch.setattr(client_module.asyncio, "sleep", instant)


OK = StubResponse(parsed=Answer(value="ok"))


# --- NFR-307: at most one retry, transient only ----------------------------


async def test_transient_then_success_is_two_attempts() -> None:
    llm, parse, _ = build([rate_limit(), OK])
    result = await llm.structured(system="s", user="u", schema=Answer)
    assert result.value == "ok"
    assert len(parse.calls) == 2


async def test_repeated_transient_raises_after_exactly_two_attempts() -> None:
    llm, parse, _ = build([rate_limit(), rate_limit()])
    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)
    assert len(parse.calls) == 2


@pytest.mark.parametrize("failure", [rate_limit, server_error, connection_error])
async def test_each_transient_kind_is_retried_once(failure: Any) -> None:
    llm, parse, _ = build([failure(), OK])
    await llm.structured(system="s", user="u", schema=Answer)
    assert len(parse.calls) == 2


# --- NFR-307.1: the subclass trap ------------------------------------------


async def test_timeout_is_never_retried() -> None:
    """APITimeoutError subclasses APIConnectionError.

    If the parent clause came first it would swallow timeouts and retry them,
    turning a 120s ceiling into 240s. This test is the guard, and it is the one
    that would otherwise be missed: it passes either way unless a timeout is
    actually simulated.
    """
    llm, parse, _ = build([timeout_error(), OK])
    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)
    assert len(parse.calls) == 1


def test_timeout_really_is_a_subclass_of_connection_error() -> None:
    """Pin the SDK fact the ordering depends on, so an SDK change is visible."""
    assert issubclass(APITimeoutError, APIConnectionError)


# --- Terminal stop reasons: one attempt each -------------------------------


async def test_refusal_raises_immediately() -> None:
    llm, parse, _ = build([StubResponse(stop_reason="refusal")])
    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)
    assert len(parse.calls) == 1


async def test_max_tokens_raises_immediately() -> None:
    llm, parse, _ = build([StubResponse(stop_reason="max_tokens")])
    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)
    assert len(parse.calls) == 1


async def test_missing_parsed_output_raises() -> None:
    llm, _, _ = build([StubResponse(parsed=None)])
    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)


async def test_every_failure_path_raises_the_uniform_message() -> None:
    """NFR-303, NFR-304: fail closed, one message, nothing partial."""
    for outcomes in (
        [StubResponse(stop_reason="refusal")],
        [StubResponse(stop_reason="max_tokens")],
        [timeout_error()],
        [rate_limit(), rate_limit()],
        [StubResponse(parsed=None)],
    ):
        llm, _, _ = build(outcomes)
        with pytest.raises(LLMError) as exc:
            await llm.structured(system="s", user="u", schema=Answer)
        assert exc.value.public_message == "We could not generate that. Please retry."


# --- NFR-404: one total deadline -------------------------------------------


async def test_retry_is_skipped_when_the_deadline_is_nearly_spent() -> None:
    """A 429 arriving with under 3s left is not retried."""
    llm, parse, _ = build([rate_limit(), OK], elapsed=DEADLINE_SECONDS - 2)
    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)
    assert len(parse.calls) == 1


async def test_retry_happens_when_budget_remains() -> None:
    llm, parse, _ = build([rate_limit(), OK], elapsed=10)
    await llm.structured(system="s", user="u", schema=Answer)
    assert len(parse.calls) == 2


@pytest.mark.parametrize("elapsed", [1, 10, 59, 100, 119])
async def test_total_elapsed_never_exceeds_the_deadline(elapsed: float) -> None:
    """P-NFR-4 across attempt durations.

    The deadline is enforced through the per-attempt `timeout`, which is always
    the remaining budget - so a long first attempt shortens the second rather
    than extending the total.
    """
    clock = FakeClock()
    parse = StubParse([rate_limit(), rate_limit()], clock, elapsed=elapsed)
    llm = LLMClient(clock=clock, client=StubSDK(parse))
    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)
    assert (clock.now - T0).total_seconds() <= DEADLINE_SECONDS


async def test_timeout_passed_to_the_sdk_is_the_remaining_budget() -> None:
    """P1: never a fixed per-attempt number."""
    llm, parse, _ = build([rate_limit(), OK], elapsed=30)
    await llm.structured(system="s", user="u", schema=Answer)
    assert parse.calls[0]["timeout"] == pytest.approx(DEADLINE_SECONDS)
    # The second attempt sees the budget the first one already spent.
    assert parse.calls[1]["timeout"] == pytest.approx(DEADLINE_SECONDS - 30)


# --- NFR-308 / NFR-309 / NFR-302: the call arguments ------------------------


def test_client_is_constructed_with_max_retries_zero() -> None:
    """NFR-308. The SDK default is 2 and it retries timeouts."""
    captured: dict[str, Any] = {}

    class Recorder:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    import anthropic

    original = anthropic.AsyncAnthropic
    anthropic.AsyncAnthropic = Recorder  # type: ignore[misc, assignment]
    try:
        LLMClient()
    finally:
        anthropic.AsyncAnthropic = original  # type: ignore[misc]
    assert captured["max_retries"] == 0


async def test_every_call_carries_the_fallback_parameters() -> None:
    """NFR-309, asserted on the call arguments - not on a live response."""
    llm, parse, _ = build([OK])
    await llm.structured(system="s", user="u", schema=Answer)
    assert parse.calls[0]["betas"] == ["server-side-fallback-2026-07-01"]
    assert parse.calls[0]["fallbacks"] == "default"


async def test_the_call_goes_through_the_beta_parse_method() -> None:
    """NFR-302 as amended.

    The non-beta client.messages.parse accepts neither `betas` nor `fallbacks`,
    so a future "simplification" back to it would raise TypeError. This test
    makes that regression visible here instead of in production.
    """
    llm, _, _ = build([OK])
    await llm.structured(system="s", user="u", schema=Answer)
    assert hasattr(llm._client.beta.messages, "parse")


async def test_max_tokens_is_the_single_constant_on_every_call() -> None:
    """NFR-406."""
    llm, parse, _ = build([rate_limit(), OK])
    await llm.structured(system="s", user="u", schema=Answer)
    assert {c["max_tokens"] for c in parse.calls} == {MAX_TOKENS}
    assert MAX_TOKENS == 16_000


async def test_effort_is_always_set_explicitly() -> None:
    """NFR-306: the default on claude-opus-5-5 is 'medium', so 'high' is never inherited."""
    llm, parse, _ = build([OK])
    await llm.structured(system="s", user="u", schema=Answer, effort="high")
    assert parse.calls[0]["output_config"] == {"effort": "high"}

    llm2, parse2, _ = build([OK])
    await llm2.structured(system="s", user="u", schema=Answer)
    assert parse2.calls[0]["output_config"] == {"effort": "medium"}


async def test_schema_is_passed_as_output_format() -> None:
    """NFR-302: no free-text parsing, no json.loads."""
    llm, parse, _ = build([OK])
    await llm.structured(system="s", user="u", schema=Answer)
    assert parse.calls[0]["output_format"] is Answer


# --- FakeLLMClient (NFR-501) ------------------------------------------------


async def test_fake_returns_registered_models() -> None:
    """Two registrations for one schema queue in order (Q10 = A)."""
    fake = FakeLLMClient()
    fake.register(Answer, Answer(value="one"))
    fake.register(Answer, Answer(value="two"))
    assert (await fake.structured(system="s", user="u", schema=Answer)).value == "one"
    assert (await fake.structured(system="s", user="u", schema=Answer)).value == "two"
    assert fake.call_count == 2


async def test_fake_registers_by_schema_not_call_order() -> None:
    """Q10 = A. The whole point: a unit with two LLM calls registers each
    independently, and its tests do not break when the call order changes."""
    fake = FakeLLMClient()
    fake.register(Other, Other(label="second"))
    fake.register(Answer, Answer(value="first"))
    assert (await fake.structured(system="s", user="u", schema=Answer)).value == "first"
    assert (await fake.structured(system="s", user="u", schema=Other)).label == "second"


async def test_fake_raises_registered_errors() -> None:
    fake = FakeLLMClient()
    fake.register(Answer, LLMError("scripted"))
    with pytest.raises(LLMError):
        await fake.structured(system="s", user="u", schema=Answer)


async def test_fake_complains_when_another_schema_is_registered() -> None:
    """A result queued for one schema must not satisfy a call for another."""
    fake = FakeLLMClient()
    fake.register(Other, Other(label="x"))
    with pytest.raises(AssertionError, match="no result registered"):
        await fake.structured(system="s", user="u", schema=Answer)


async def test_fake_records_effort_so_callers_can_be_checked() -> None:
    fake = FakeLLMClient()
    fake.register(Answer, Answer(value="x"))
    await fake.structured(system="s", user="u", schema=Answer, effort="high")
    assert fake.calls()[0].effort == "high"


async def test_fake_records_the_prompt_it_was_sent() -> None:
    """P-CI-1: a test can assert no contact detail appears in any prompt sent."""
    fake = FakeLLMClient()
    fake.register(Answer, Answer(value="x"))
    await fake.structured(system="sys text", user="user text", schema=Answer)
    call = fake.calls()[0]
    assert call.system == "sys text"
    assert call.user == "user text"
    assert call.schema is Answer


async def test_fake_complains_when_unscripted() -> None:
    with pytest.raises(AssertionError, match="no result registered"):
        await FakeLLMClient().structured(system="s", user="u", schema=Answer)


# --- NFR-301: one import ----------------------------------------------------


def test_only_the_client_module_imports_anthropic() -> None:
    import ast
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[2] / "app"
    offenders = []
    for path in app_dir.rglob("*.py"):
        if path.name == "client.py" and path.parent.name == "llm":
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                a.name.split(".")[0] == "anthropic" for a in node.names
            ):
                offenders.append(f"{path.relative_to(app_dir)}:{node.lineno}")
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("anthropic"):
                offenders.append(f"{path.relative_to(app_dir)}:{node.lineno}")
    assert not offenders, f"anthropic imported outside app/llm/client.py: {offenders}"


# --- Every failure path is an LLMError (NFR-303, NFR-304) ---------------------


def _status_error(cls: type[Any], status: int) -> Any:
    return cls(
        str(status),
        response=httpx.Response(status, request=httpx.Request("POST", "http://x")),
        body=None,
    )


@pytest.mark.parametrize(
    "error",
    [
        _status_error(AuthenticationError, 401),
        _status_error(PermissionDeniedError, 403),
        _status_error(BadRequestError, 400),
        ValueError("something the SDK does not document"),
    ],
    ids=["401", "403", "400", "undocumented"],
)
async def test_a_permanent_failure_becomes_an_llm_error(error: Exception) -> None:
    """Found by RUNNING the app against a rejected key (Unit 5 Step 13.5).

    structured()'s docstring already promised "Raises LLMError on every failure
    path" and NFR-303 requires one uniform message, but an AuthenticationError
    escaped as a bare 500 -- so the FR-120 fallback, which exists precisely so
    the user is never stuck on the upload screen, never fired.

    No test caught it because every test simulated a failure the transient
    tuples already name. The gap was in what was never asked.
    """
    llm, _parse, _clock = build([error])

    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)


async def test_a_permanent_failure_is_not_retried() -> None:
    """A 401 will be a 401 again. Retrying costs two seconds of the user's wait
    and one attempt of the budget, for nothing (NFR-307, NFR-405)."""
    llm, parse, _clock = build([_status_error(AuthenticationError, 401)])

    with pytest.raises(LLMError):
        await llm.structured(system="s", user="u", schema=Answer)

    assert len(parse.calls) == 1


async def test_a_permanent_failure_keeps_the_uniform_public_message() -> None:
    """NFR-303: the user is told the same thing whatever went wrong, and a
    provider's wording never reaches them."""
    llm, _parse, _clock = build([_status_error(AuthenticationError, 401)])

    with pytest.raises(LLMError) as raised:
        await llm.structured(system="s", user="u", schema=Answer)

    assert raised.value.public_message == "We could not generate that. Please retry."
    assert "401" not in raised.value.public_message


# --- NFR-403: backend/.env is the only thing that decides (team review) -------


def test_the_client_is_pinned_to_the_official_endpoint() -> None:
    """An ANTHROPIC_BASE_URL left in the shell must not redirect the key.

    This cost the Unit 5 walkthrough real time: a gateway base URL and an
    ANTHROPIC_AUTH_TOKEN were both exported in the shell, so the SDK sent the
    backend/.env key to an endpoint that did not know it and returned 401.
    """
    client = LLMClient()
    assert str(client._client.base_url).rstrip("/") == ANTHROPIC_BASE_URL


def test_the_base_url_is_the_official_one() -> None:
    assert ANTHROPIC_BASE_URL == "https://api.anthropic.com"


def test_an_auth_token_in_the_shell_is_not_used(monkeypatch: pytest.MonkeyPatch) -> None:
    """api_key is passed explicitly, so the SDK cannot fall back to
    ANTHROPIC_AUTH_TOKEN -- which would bill a different account."""
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "a-token-the-shell-exported")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-from-dot-env")

    client = LLMClient()

    assert client._client.api_key == "sk-ant-from-dot-env"
    assert client._client.auth_token is None


def test_dotenv_overrides_the_shell() -> None:
    """NFR-403. load_dotenv leaves an already-set variable alone by default, so
    a developer whose shell exports ANTHROPIC_API_KEY for something else would
    silently bill that account. `override=True` is what stops that."""
    source = (Path(__file__).resolve().parents[2] / "app" / "config.py").read_text()
    assert "override=True" in source


def test_nothing_prints_the_key() -> None:
    """NFR-205, re-asserted after the client constructor changed."""
    assert "sk-ant" not in repr(settings)
    assert "api_key" not in repr(settings)
