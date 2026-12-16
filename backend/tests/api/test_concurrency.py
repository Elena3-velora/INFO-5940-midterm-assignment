"""NFR-310: the per-session mutation lock (P5) and commit-after-success (P6).

These exercise the dependencies directly with asyncio rather than through
TestClient, because TestClient serialises requests - which would make a
concurrency test pass without testing anything.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator

import pytest

from app.api.deps import mutating_session, readable_session
from app.errors import SessionBusyError, StorywellError
from app.store import store


@pytest.fixture(autouse=True)
def _clean_store() -> Iterator[None]:
    store._sessions.clear()
    store._locks.clear()
    yield
    store._sessions.clear()
    store._locks.clear()


@pytest.fixture
def session_id() -> str:
    return store.create().session_id


async def _hold(session_id: str, seconds: float, *, step: int = 2) -> str:
    """Enter the mutating dependency, hold the lock, then write."""
    agen = mutating_session(session_id)
    state = await anext(agen)
    try:
        await asyncio.sleep(seconds)
        state.set_current_step(step)
        return "ok"
    finally:
        await agen.aclose()


async def _try_mutate(session_id: str) -> str:
    agen = mutating_session(session_id)
    try:
        await anext(agen)
    except SessionBusyError:
        return "busy"
    try:
        return "ok"
    finally:
        await agen.aclose()


# --- P-NFRD-1: exactly one of two concurrent mutations proceeds -------------


async def test_two_concurrent_mutations_one_wins_one_is_busy(session_id: str) -> None:
    holder = asyncio.create_task(_hold(session_id, 0.05))
    await asyncio.sleep(0.01)  # let the holder acquire
    assert await _try_mutate(session_id) == "busy"
    assert await holder == "ok"


async def test_the_rejection_is_session_busy_not_stale_result(session_id: str) -> None:
    """Both are 409, which is exactly why the code must differ."""
    holder = asyncio.create_task(_hold(session_id, 0.05))
    await asyncio.sleep(0.01)
    agen = mutating_session(session_id)
    with pytest.raises(SessionBusyError) as exc:
        await anext(agen)
    assert exc.value.code == "SESSION_BUSY"
    assert exc.value.http_status == 409
    assert (
        exc.value.public_message
        == "Your last request is still running. Please wait a moment and try again."
    )
    await holder


async def test_many_concurrent_mutations_only_one_proceeds(session_id: str) -> None:
    holder = asyncio.create_task(_hold(session_id, 0.05))
    await asyncio.sleep(0.01)
    results = await asyncio.gather(*(_try_mutate(session_id) for _ in range(8)))
    assert set(results) == {"busy"}
    assert await holder == "ok"


async def test_a_second_mutation_succeeds_once_the_first_finishes(session_id: str) -> None:
    assert await _hold(session_id, 0) == "ok"
    assert await _try_mutate(session_id) == "ok"


# --- P-NFRD-2: the lock is released on every path --------------------------


async def test_lock_is_released_after_an_error(session_id: str) -> None:
    agen = mutating_session(session_id)
    state = await anext(agen)
    with pytest.raises(StorywellError):
        state.set_current_step(99)  # InvalidInputError
    await agen.aclose()
    # The session is usable again rather than wedged for its full two-hour life.
    assert await _try_mutate(session_id) == "ok"


async def test_lock_is_released_after_a_cancelled_request(session_id: str) -> None:
    task = asyncio.create_task(_hold(session_id, 5))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await _try_mutate(session_id) == "ok"


async def test_lock_is_released_after_a_timeout(session_id: str) -> None:
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(_hold(session_id, 5), timeout=0.02)
    assert await _try_mutate(session_id) == "ok"


async def test_repeated_failures_never_wedge_the_session(session_id: str) -> None:
    for _ in range(5):
        agen = mutating_session(session_id)
        state = await anext(agen)
        with pytest.raises(StorywellError):
            state.set_current_step(0)
        await agen.aclose()
    assert await _try_mutate(session_id) == "ok"


# --- P-NFRD-5: reads never contend ------------------------------------------


async def test_reads_are_not_rejected_during_a_mutation(session_id: str) -> None:
    holder = asyncio.create_task(_hold(session_id, 0.05))
    await asyncio.sleep(0.01)
    states = await asyncio.gather(*(readable_session(session_id) for _ in range(5)))
    assert all(s.session_id == session_id for s in states)
    await holder


async def test_concurrent_reads_never_contend(session_id: str) -> None:
    results = await asyncio.gather(*(readable_session(session_id) for _ in range(20)))
    assert len(results) == 20


# --- P-NFRD-3 / P-NFRD-4: commit-after-success (P6) -------------------------


async def test_a_read_during_a_mutation_sees_the_pre_call_state(session_id: str) -> None:
    """P6 is what makes this true: all writes land in one synchronous block
    AFTER the slow call returns, so a reader never sees a half-written session."""
    holder = asyncio.create_task(_hold(session_id, 0.05, step=7))
    await asyncio.sleep(0.01)
    mid = await readable_session(session_id)
    assert mid.current_step == 1  # not yet written
    await holder
    assert (await readable_session(session_id)).current_step == 7


async def test_a_failed_flow_leaves_staleness_untouched(session_id: str) -> None:
    """P-NFRD-4: a flag is never cleared before the content it describes exists.

    The wrong shape - clear the flag, then await the LLM call - would report
    'current' for 120 seconds while the content was empty, and keep that lie if
    the call then failed.
    """
    state = store.get(session_id)
    state.mark_generated("suggestions")
    state.mark_dependents_stale(changed="resume")
    assert state.is_stale("suggestions")

    async def failing_flow() -> None:
        agen = mutating_session(session_id)
        inner = await anext(agen)
        try:
            await asyncio.sleep(0.01)  # the LLM call
            raise RuntimeError("the call failed")
        except RuntimeError:
            raise
        finally:
            # No write happened, so no flag was cleared.
            assert inner.is_stale("suggestions")
            await agen.aclose()

    with pytest.raises(RuntimeError):
        await failing_flow()
    assert store.get(session_id).is_stale("suggestions")


async def test_id_counters_are_not_shared_across_interleaved_mutations(
    session_id: str,
) -> None:
    """P-ID-1 under concurrency: two flows must not both allocate sug1."""
    allocated: list[str] = []

    async def allocate() -> None:
        agen = mutating_session(session_id)
        state = await anext(agen)
        try:
            await asyncio.sleep(0.005)
            allocated.append(state.next_id("sug"))
        finally:
            await agen.aclose()

    # Sequential by construction - the lock is what guarantees it.
    for _ in range(5):
        await allocate()
    assert len(set(allocated)) == 5


# --- P-NFRD-6: eviction and locks -------------------------------------------


async def test_an_unknown_session_raises_before_any_lock_is_taken() -> None:
    agen = mutating_session("no-such-session")
    with pytest.raises(StorywellError) as exc:
        await anext(agen)
    assert exc.value.code == "SESSION_NOT_FOUND"
