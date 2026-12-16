"""FastAPI dependencies (NFR Design component C2).

Two dependencies rather than one with a flag, so the choice is visible in each
endpoint's signature and a reviewer can see at a glance which endpoints mutate.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from app.errors import SessionBusyError
from app.llm.client import LLMClient
from app.log import LogEvent, log_event
from app.store import SessionState, store

#: One client for the process, injected into services.
_llm_client = LLMClient()


def get_llm_client() -> LLMClient:
    return _llm_client


async def mutating_session(session_id: str) -> AsyncIterator[SessionState]:
    """Resolve a session and hold its mutation lock (NFR-310, P5).

    Rejects rather than queues: a queued waiter can sit behind a 120-second LLM
    call and then start its own, outliving the browser's 150-second lock - the
    user would see a timeout on a request that is still running and will still
    mutate their session. An immediate 409 is both faster and honest.
    """
    state, lock = store.get_with_lock(session_id)
    if lock.locked():
        log_event(LogEvent.session_busy, session_id=session_id)
        raise SessionBusyError()
    # `async with` releases on every path - success, error, timeout, and
    # cancellation (NFR-310). A manual acquire/release pair would leak the lock
    # on the error path and wedge the session for its full two-hour life.
    async with lock:
        yield state


async def readable_session(session_id: str) -> SessionState:
    """Resolve a session without locking. Reads never contend (NFR-310).

    This is deliberately unlocked, which is precisely why every write must land
    in one synchronous block after its LLM call returns (P6): correctness for
    readers rests on writes being atomic, not merely serialised.
    """
    return store.get(session_id)
