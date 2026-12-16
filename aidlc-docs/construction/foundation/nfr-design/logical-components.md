# Logical Components — Unit 1: Foundation

**Scope**: Executed **once**, covering all six units. Units 2 to 6 read this as a binding
contract.

**What this document is**: the set of logical components the NFR patterns require, and the
integration points between them. The *functional* component set is already fixed by
`application-design/components.md` and `services.md`; this document adds only what the NFRs make
necessary, and marks clearly which components are new.

---

## 1. Component map

```
                         ┌─────────────────────────────┐
  browser  ──HTTP──▶     │  FastAPI app (one worker)   │
                         │                             │
                         │  ┌───────────────────────┐  │
                         │  │ C1 error handler      │  │  NFR-209, NFR-303
                         │  └───────────────────────┘  │
                         │  ┌───────────────────────┐  │
                         │  │ C2 session dependency │  │  P5 lock  (NEW)
                         │  └───────────┬───────────┘  │
                         │              ▼              │
                         │  ┌───────────────────────┐  │
                         │  │ C3 SessionStore       │  │  P9 expiry, P5 locks
                         │  └───────────┬───────────┘  │
                         │              ▼              │
                         │  ┌───────────────────────┐  │
                         │  │ C4 services (per unit)│  │  P6 commit-after-success
                         │  └───────────┬───────────┘  │
                         │              ▼              │
                         │  ┌───────────────────────┐  │
                         │  │ C5 verification       │  │  PR-1, deterministic
                         │  └───────────┬───────────┘  │
                         │              ▼              │
                         │  ┌───────────────────────┐  │
                         │  │ C6 LLMClient          │  │  P1 P2 P3 — only anthropic import
                         │  └───────────┬───────────┘  │
                         │              │              │
                         │  ┌───────────────────────┐  │
                         │  │ C7 log_event()        │  │  P8 — no content, by signature
                         │  └───────────────────────┘  │
                         └──────────────┼──────────────┘
                                        ▼
                               Anthropic API (the only external call)
```

**Text alternative.** A browser makes HTTP requests to a single-worker FastAPI app. Inside it,
seven logical components form a chain. C1 (error handler) wraps everything and converts any
`StorywellError` to the uniform envelope. C2 (session dependency) resolves the session ID and
acquires the per-session mutation lock before any handler body runs. C3 (`SessionStore`) holds
session state and the locks, and sweeps expired sessions. C4 (per-unit services) contain the
business logic and perform all session writes in one synchronous commit after their LLM call
returns. C5 (verification) runs deterministic source checks. C6 (`LLMClient`) is the only module
importing `anthropic` and owns the timeout, the single retry, and the refusal fallback. C7
(`log_event`) is the only logging call site and accepts no content fields. The only external
network call is from C6 to the Anthropic API.

---

## 2. Component specifications

| # | Component | Module | Status | NFRs / patterns owned |
|---|---|---|---|---|
| C1 | Global error handler | `app/errors.py` + `main.py` handler | Fixed by Functional Design §6 | NFR-209, NFR-303, P4 |
| C2 | Session dependency | `app/api/deps.py` | **NEW — this stage** | P5 |
| C3 | `SessionStore` | `app/sessions/store.py` | Extended — this stage | P9, P5 lock ownership, FR-103, NFR-101 |
| C4 | Unit services | `app/services/*.py` | Fixed by `services.md` | P6 |
| C5 | Verification | `app/verification/*.py` | Fixed by `business-rules.md` | PR-1 |
| C6 | `LLMClient` | `app/llm/client.py` | Extended — this stage | NFR-301/302/303/306/307/308/309, NFR-404/405/406, P1–P3 |
| C7 | `log_event()` | `app/logging.py` | **NEW — this stage** | NFR-103, SECURITY-03, P8 |

Only **C2 and C7 are new components**. C3 and C6 gain responsibilities; everything else is
unchanged. That is the intended outcome of consolidating the NFR stages: the NFRs are satisfied by
two small additions and three stated rules, not by a second architecture layered over the first.

---

### C2 — Session dependency (NEW)

A FastAPI dependency, so every endpoint gets the same behaviour without each author remembering
it.

```python
async def mutating_session(session_id: str) -> AsyncIterator[SessionState]:
    state, lock = store.get_with_lock(session_id)      # 404 if unknown/expired
    if lock.locked():
        raise SessionBusyError()                      # 409 SESSION_BUSY
    async with lock:                                  # released on every path (P5.2)
        yield state

async def readable_session(session_id: str) -> SessionState:
    return store.get(session_id)                      # no lock — reads never contend
```

Two dependencies rather than a flag, so the choice is visible in each endpoint's signature and a
reviewer can see at a glance which endpoints mutate. `readable_session` is what makes P6 necessary
rather than optional: it is deliberately unlocked, so correctness for readers rests on writes
being atomic.

**Integration**: every mutating route declares `Depends(mutating_session)`; `GET` routes declare
`Depends(readable_session)`.

### C3 — `SessionStore` (extended)

| Responsibility | Source |
|---|---|
| `create()` → new state, `secrets.token_urlsafe(16)` ID | FR-101, X-5 — **unchanged** |
| `get(sid)` → state, refreshing `last_touched` | Functional Design Q8 |
| `expire_inactive()` on every `create()` and `get()` | P9 |
| **`get_with_lock(sid)` → `(state, Lock)`** | **NEW — P5** |
| Lock created with the session, discarded with it | **NEW — P5** |

Co-locating the lock with the state is what keeps P9 and P5 in step: one lifecycle, so a sweep
cannot strand a lock and the lock table cannot outgrow the session table. A separate registry
would need a second eviction policy to maintain in parallel, for no benefit.

### C6 — `LLMClient` (extended)

```python
MAX_TOKENS = 16000          # NFR-406 — one constant, every call
DEADLINE   = 120            # NFR-404 — one budget, whole call

class LLMClient:
    def __init__(self, clock=_utcnow) -> None:
        self._client = AsyncAnthropic(max_retries=0)    # NFR-308
        self._clock = clock                             # injected: deadline tests need no sleep

    async def structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T], effort: str = "medium"
    ) -> T:
        ...  # P1 deadline, P2 retry, P3 fallback — see nfr-design-patterns.md §2
```

The clock is injected for the same reason `SessionStore`'s is: P-NFR-4 ("total elapsed time never
exceeds 120 seconds") is otherwise a two-minute test.

**Integration**: constructed once at app startup and injected into services. Unit tests use
`FakeLLMClient`, which returns fixed Pydantic objects and never calls the API
(`technical-environment.md` §3).

### C7 — `log_event()` (NEW)

```python
def log_event(
    event: str, *,
    session_id: str | None = None,
    item_id: str | None = None,
    count: int | None = None,
    chars: int | None = None,
    ms: int | None = None,
) -> None: ...
```

No `**kwargs`, no `str` field that could carry content. Passing resume text is a **type error**,
not a review miss (P8). `print()` is prohibited project-wide (`technical-environment.md` §7).

---

## 3. Infrastructure components — the deliberate empty set

Infrastructure Design is **SKIP** for every unit (`aidlc-state.md`), and the rule file requires
infrastructure components to be considered rather than assumed absent:

| Component | Status |
|---|---|
| Message queue | **None.** Nothing outlives a request; the team rejected queueing in Q2 for the same reason at request scale |
| Cache | **None.** Every prompt is a different resume |
| Circuit breaker | **None.** One dependency, one user; the deadline already bounds failure |
| Load balancer / gateway | **None.** `127.0.0.1`, single worker |
| Database | **None.** In-memory store by design (FR-103, NFR-101) — the privacy story depends on there being no persistence |
| Object storage | **None.** `BytesIO` only (NFR-102, P10) |
| Secret manager | **None.** `backend/.env`, git-ignored, local-only (NFR-205) |
| Scheduler / cron | **None.** P9's lazy sweep exists so none is needed |

The product's runtime topology is **one process and one external API call**. Every NFR in this
stage is satisfied inside that process.

---

## 4. Constraints inherited by Units 2 to 6

Stated as a checklist, because these units do not run NFR Design and this is the only place that
binds them.

- [ ] All session writes happen **after** the LLM call returns, in one synchronous block with no
      `await` between the first write and the last (**P6**)
- [ ] Mutating endpoints declare `Depends(mutating_session)`; read endpoints declare
      `Depends(readable_session)` (**P5**)
- [ ] No module besides `app/llm/client.py` imports `anthropic` (**NFR-301**)
- [ ] No per-item LLM fan-out — one call per flow (**NFR-405**)
- [ ] `effort` set explicitly per call, per Cross-Unit Constraint 1 (**NFR-306**)
- [ ] Every untrusted block wrapped via `wrap_untrusted()`, after size validation (**P7**,
      Constraint 2)
- [ ] No `print()`; diagnostics via `log_event()` only (**P8**)
- [ ] No file paths and no temp files — `BytesIO` only (**P10**, Constraint 3)
- [ ] New error codes added by subclassing `StorywellError` with a `SCREAMING_SNAKE` code (**P4**)

---

## 5. Open items carried forward

1. **Unit 5 `parse_resume()` LLM parameter** — `execution-plan.md` describes Unit 5's parsing as
   an LLM call, but `component-methods.md` declares `parse_resume(content, source)` with no `llm`
   parameter. Settled at Unit 5's Functional Design. **Note for that stage**: if parsing becomes
   an LLM call, it is a mutating flow and therefore bound by P5 and P6 like any other.
2. **`execution-plan.md` wizard-step count** — its Change Impact Assessment prose says "the
   8-step wizard" while FR-902, `components.md` and US-FOUNDATION-01 all say nine. Cosmetic;
   flagged, not fixed.
