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
                         │  │ C8 security headers   │  │  SECURITY-04        (NEW)
                         │  └───────────────────────┘  │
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
                         │  │ C7 log_event()        │  │  P8 — closed LogEvent enum
                         │  └───────────────────────┘  │
                         └──────────────┼──────────────┘
                                        ▼
                               Anthropic API (the only external call)
```

**Text alternative.** A browser makes HTTP requests to a single-worker FastAPI app. Inside it,
eight logical components form a chain. C8 (security headers middleware) is outermost and sets
SECURITY-04's headers on every response, including error responses. C1 (error handler) wraps the
rest and converts any
`StorywellError` to the uniform envelope. C2 (session dependency) resolves the session ID and
acquires the per-session mutation lock before any handler body runs. C3 (`SessionStore`) holds
session state and the locks, and sweeps expired sessions. C4 (per-unit services) contain the
business logic and perform all session writes in one synchronous commit after their LLM call
returns. C5 (verification) runs deterministic source checks. C6 (`LLMClient`) is the only module
importing `anthropic` and owns the timeout, the single retry, and the refusal fallback. C7
(`log_event`) is the only logging call site: its `event` parameter is a closed enum and no
parameter accepts free text. The only external network call is from C6 to the Anthropic API.

---

## 2. Component specifications

| # | Component | Module | Status | NFRs / patterns owned |
|---|---|---|---|---|
| C1 | Global error handler | `app/errors.py` + `main.py` handler | Fixed by Functional Design §6 | NFR-209, NFR-303, P4 |
| C2 | Session dependency | `app/api/deps.py` | **NEW — this stage** | P5 |
| C3 | `SessionStore` | `app/store.py` | Extended — this stage | P9, P5 lock ownership, FR-103, NFR-101 |
| C4 | Unit services | `app/services/*.py` | Fixed by `services.md` | P6 |
| C5 | Verification | `app/verification/*.py` | Fixed by `business-rules.md` | PR-1 |
| C6 | `LLMClient` | `app/llm/client.py` | Extended — this stage | NFR-301/302/303/306/307/308/309, NFR-404/405/406, P1–P3 |
| C7 | `log_event()` | `app/log.py` | **NEW — this stage** | NFR-103, SECURITY-03, P8 |
| C8 | `SecurityHeadersMiddleware` | `app/middleware.py` | **NEW — this stage** | **SECURITY-04** |

**C2, C7 and C8 are the new components.** C3 and C6 gain responsibilities; everything else is
unchanged. That is the intended outcome of consolidating the NFR stages: the NFRs are satisfied by
three small additions and three stated rules, not by a second architecture layered over the first.

**C8 was missing from the first version of this document**, because the extension compliance table
it was derived from had wrongly filed SECURITY-04 as N/A. The team caught it. SECURITY-04 is
**Enforced** in `requirements.md` §8.1, so the headers are an implementation item in Unit 1.

### Module paths — corrected 2026-12-16

The first version invented `app/sessions/store.py` and `app/llm/prompts/_wrap.py`. Both were
wrong, and both were already settled:

| Wrong | Correct | Settled by |
|---|---|---|
| `app/sessions/store.py` | **`app/store.py`** | `technical-environment.md` §5, `components.md` §`app/store.py`, `unit-of-work.md` |
| `app/llm/prompts/_wrap.py` | **`app/llm/prompts/__init__.py`** | `business-logic-model.md` §"`app/llm/prompts/`" (Q11 = A) |

`app/log.py` is named `log.py`, not `logging.py`, so no module inside `app/` can shadow the stdlib
`logging` import it wraps. `app/errors.py`, `app/middleware.py` and `app/api/deps.py` are
**additions to `technical-environment.md` §5's layout** — flagged as such in the code plan rather
than assumed.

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

**Corrected 2026-12-16 at the team's direction.** The first version typed `event` as a bare
`str`, which left the whole guarantee open: `log_event(f"parsed resume: {text}")` would have type-
checked. `event` is now a **closed vocabulary**.

```python
class LogEvent(StrEnum):
    session_created    = "session_created"
    session_expired    = "session_expired"
    session_busy       = "session_busy"
    resume_parsed      = "resume_parsed"
    jd_received        = "jd_received"
    llm_call_started   = "llm_call_started"
    llm_call_succeeded = "llm_call_succeeded"
    llm_call_retried   = "llm_call_retried"
    llm_call_failed    = "llm_call_failed"
    llm_refusal_fallback = "llm_refusal_fallback"
    verification_run   = "verification_run"
    suggestion_flagged = "suggestion_flagged"
    export_built       = "export_built"
    export_blocked     = "export_blocked"

def log_event(
    event: LogEvent, *,                     # closed set — not an arbitrary string
    session_id: str | None = None,
    item_id: str | None = None,
    count: int | None = None,
    chars: int | None = None,
    ms: int | None = None,
) -> None: ...
```

No `**kwargs`, no free-text parameter anywhere in the signature. Passing resume text is now a
**type error on every argument**, including the first — which is what the team's correction
closed. `print()` is prohibited project-wide (`technical-environment.md` §7).

A unit needing an event not in the enum **adds a member**, in a one-line reviewable diff. That is
the point: the vocabulary is visible in one place, so "what does this app log?" is answered by
reading fourteen lines rather than grepping the codebase.

### C8 — `SecurityHeadersMiddleware` (NEW)

SECURITY-04 is **Enforced** per `requirements.md` §8.1. A single ASGI middleware sets the headers
on every response:

| Header | Value | Note |
|---|---|---|
| `Content-Security-Policy` | `default-src 'self'` | The rule's stated minimum. No `unsafe-inline` or `unsafe-eval`, so no justification is owed |
| `X-Content-Type-Options` | `nosniff` | **The one with real effect on a JSON API** — it stops a browser from re-interpreting an API response as HTML |
| `X-Frame-Options` | `DENY` | Nothing in this product is framed |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | |
| `Strict-Transport-Security` | **omitted** | HSTS sub-bullet is N/A per §8.1 — the local server has no TLS, and sending HSTS over plain HTTP is both ignored and wrong |

**Stated honestly**: the backend serves JSON, not HTML, and the rule's own text scopes the headers
to "HTML-serving endpoints". `X-Content-Type-Options` and `X-Frame-Options` carry real weight
here; CSP on a JSON response is close to inert. They are set anyway because §8.1 records the rule
as Enforced and because the frontend is served from the same origin in the Vite proxy setup — the
cost is four lines, so the judgement call is not worth making differently.

**Integration**: registered in `main.py` ahead of the CORS middleware, so headers are present on
error responses too — including the 500 path, which is exactly where a missing `nosniff` matters.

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
| Secret manager | **None.** `backend/.env`, git-ignored, local-only (NFR-205, SECURITY-12) |
| Scheduler / cron | **None.** P9's lazy sweep exists so none is needed |

The product's runtime topology is **one process and one external API call**. Every NFR in this
stage is satisfied inside that process.

---

## 4. Constraints inherited by Units 2 to 6

Stated as a checklist, because these units do not run NFR Design and this is the only place that
binds them.

*(Ticked 2026-12-17 at the submission fix, after checking each constraint against the final code:
only `app/llm/client.py` imports `anthropic`; no `print()` in `app/`; all six `structured()` calls
set `effort`; every `log_event()` call passes a `LogEvent` member; every error class subclasses
`StorywellError` with a SCREAMING_SNAKE code; 15 mutating and 2 read routes use the two
dependencies; uploads and exports use `BytesIO`, with the only `Path` uses being the `.env` file
and the bundled font folder; and each service writes the session only after its one LLM call.)*

- [x] All session writes happen **after** the LLM call returns, in one synchronous block with no
      `await` between the first write and the last (**P6**)
- [x] Mutating endpoints declare `Depends(mutating_session)`; read endpoints declare
      `Depends(readable_session)` (**P5**)
- [x] No module besides `app/llm/client.py` imports `anthropic` (**NFR-301**)
- [x] No per-item LLM fan-out — one call per flow (**NFR-405**)
- [x] `effort` set explicitly per call, per Cross-Unit Constraint 1 (**NFR-306**)
- [x] Every untrusted block wrapped via `wrap_untrusted()`, after size validation (**P7**,
      Constraint 2)
- [x] No `print()`; diagnostics via `log_event()` only (**P8**)
- [x] No file paths and no temp files — `BytesIO` only (**P10**, Constraint 3)
- [x] New error codes added by subclassing `StorywellError` with a `SCREAMING_SNAKE` code (**P4**)
- [x] New log events added as `LogEvent` enum members — never as a free-text string (**P8**,
      C7)

---

## 5. Open items carried forward

1. **Unit 5 `parse_resume()` LLM parameter** — `execution-plan.md` describes Unit 5's parsing as
   an LLM call, but `component-methods.md` declares `parse_resume(content, source)` with no `llm`
   parameter. Settled at Unit 5's Functional Design. **Note for that stage**: if parsing becomes
   an LLM call, it is a mutating flow and therefore bound by P5 and P6 like any other.
2. **`execution-plan.md` wizard-step count** — its Change Impact Assessment prose says "the
   8-step wizard" while FR-902, `components.md` and US-FOUNDATION-01 all say nine. Cosmetic;
   flagged, not fixed.
