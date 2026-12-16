# NFR Design Patterns — Unit 1: Foundation

**Scope**: Executed **once**, covering all six units, per the 2026-12-16 workflow amendment.
Units 2 to 6 skip NFR Design and read this document as a **binding contract**.

**Sources**: `nfr-requirements.md` (49 NFRs), `tech-stack-decisions.md`, the four Functional
Design artifacts, `requirements.md` §6, `application-design/services.md` and `components.md`,
`technical-environment.md`.

This document states **patterns** — the recurring shapes that satisfy the NFRs. It does not
restate the NFRs themselves, and where a pattern is already fixed by an approved document it
names that document instead of re-deciding.

---

## 1. Pattern inventory

| # | Pattern | Satisfies | Where it lives |
|---|---|---|---|
| P1 | **Single-owner timeout** | NFR-404 | `app/llm/client.py` |
| P2 | **Bounded retry with a deadline check** | NFR-307, NFR-307.1, NFR-308 | `app/llm/client.py` |
| P3 | **Server-side refusal fallback** | NFR-309, NFR-302 | `app/llm/client.py` |
| P4 | **Fail closed, uniform message** | NFR-303, NFR-304, NFR-209 | `app/errors.py` + one global handler |
| P5 | **Per-session mutation lock** | FR-903, P-ID-1, P-ID-2 | `app/store.py` + a FastAPI dependency |
| P6 | **Commit-after-success, no `await` mid-write** | FR-903, PR-1 | every service that calls the LLM |
| P7 | **Untrusted-input envelope** | NFR-206, SECURITY-05 | `app/llm/prompts/__init__.py` |
| P8 | **Content-free logging by construction** | NFR-103, SECURITY-03 | `app/log.py` |
| P9 | **Lazy expiry with an injected clock** | FR-103, NFR-101 | `app/store.py` |
| P10 | **In-memory-only I/O** | NFR-102, FR-115 | every parser and exporter |

Patterns P1 to P4 and P7 to P10 were settled by earlier stages and are specified here for the
units that inherit them. **P5 and P6 are new in this stage**, from the team's Q2 answer.

---

## 2. P1–P3 — the LLM boundary

All three live in one file because NFR-301 permits exactly one module to import `anthropic`. That
constraint is what makes the next three paragraphs enforceable at all: there is one call site to
get right, not six.

### P1 — Single-owner timeout

`LLMClient.structured()` owns a **single 120-second budget** (NFR-404) covering the first attempt,
the retry delay, the retry, and any NFR-309 fallback. No caller passes a timeout and no caller can
extend it.

The budget is read once at entry and consulted before each decision:

```
deadline = clock.now() + 120s
attempt 1  ->  timeout = remaining(deadline)
   transient failure?  ->  retry only if remaining(deadline) > delay + expected_attempt
attempt 2  ->  timeout = remaining(deadline)
```

The client's own request timeout is always `remaining(deadline)`, never a fixed per-attempt
number. This is the correction the team forced in Q1 of NFR Requirements: a fixed 60-second
per-attempt timeout plus a retry totals 122 seconds, which exceeds the 90-second client limit the
frontend had at the time, so the browser would have abandoned a request the server was still
serving. The frontend lock is now 150 seconds and the server always fails first.

### P2 — Bounded retry with a deadline check

One retry, transient failures only (NFR-307), on an `AsyncAnthropic` built with `max_retries=0`
(NFR-308).

**The ordering rule is load-bearing** (NFR-307.1). `APITimeoutError` is a subclass of
`APIConnectionError`, so the subclass clause must come first:

```python
except APITimeoutError:
    raise LLMError(...) from None          # never retried
except (APIConnectionError, RateLimitError, InternalServerError):
    ...                                     # retry once, if the deadline allows
```

Written the other way round, timeouts are retried silently. That version passes review and passes
every test that does not simulate a timeout — which is why P-NFR-3 exists as an explicit property
rather than being left to a general "retry works" test.

### P3 — Server-side refusal fallback

Every request carries `betas=["server-side-fallback-2026-07-01"]` and `fallbacks="default"`
through **`client.beta.messages.parse`** (NFR-302 as amended; `betas` and `fallbacks` do not exist
on the non-beta method).

| Property | Value |
|---|---|
| Trigger | `stop_reason: "refusal"` |
| Where it runs | Server-side, inside the same request |
| Budget | The same 120 seconds — it does not get its own |
| On a second refusal | `LLMError` → NFR-303's uniform message. No second fallback, no retry |
| Blast radius | One file. No unit's code and no call site is aware of it |

A refusal is **not** a transient failure, so P2 never retries it — P3 is the only mechanism that
can turn a refusal into a result.

---

## 3. P4 — Fail closed, uniform message

Every failure path raises; none returns partial data (NFR-304). The hierarchy and the envelope
are already fixed in `business-logic-model.md` §6 and extended here by one code:

| Exception | Code | HTTP |
|---|---|---|
| `SessionNotFound` | `SESSION_NOT_FOUND` | 404 |
| `LLMError` | `LLM_UNAVAILABLE` | 502 |
| `InvalidInputError` | `INVALID_INPUT` | 422 |
| `StaleResultError` | `STALE_RESULT` | 409 |
| **`SessionBusyError`** *(new — §4)* | **`SESSION_BUSY`** | **409** |

One global handler maps any `StorywellError` to `{"error": {"code", "message"}}`; anything else
becomes a bare 500 with no detail (NFR-209). `LLMError`'s public message is fixed in exactly one
place, which is what makes US-FOUNDATION-04's "identical regardless of which step triggered it"
true by construction rather than by five developers phrasing it the same way.

---

## 4. P5 — Per-session mutation lock (**new in this stage**)

**Team answer, Q2 = A with three additions.**

### The problem it solves

The request lock in `frontend-components.md` is **client-side**. It does not survive a second tab,
a reload during a call, or a double-submit that beats a React state update. Handlers are
`async def` and LLM flows `await` for up to 120 seconds, so two mutating requests for one session
do not merely race in theory — the `await` yields the event loop and they interleave.

What breaks is not cosmetic:

| Invariant | Failure under interleaving |
|---|---|
| P-ID-1 (all live IDs unique) | Two flows read the same counter, both allocate `sug12` |
| P-ID-2 (no live ID is retired) — **the core PR-1 property** | One flow retires an ID the other has just revived |
| FR-903 (staleness flags) | A lost update clears a flag whose content was never regenerated → **stale content presented as fresh** |

The third is a truthfulness failure, which is the exact class of defect PR-1 exists to prevent.

### The pattern

One `asyncio.Lock` per session, held by **mutating** endpoints only. Reads stay unlocked.

```
mutating endpoint  ->  lock = store.lock_for(session_id)
                       if lock.locked():  raise SessionBusyError      # 409 SESSION_BUSY
                       async with lock:   <handler body>
```

Three properties, all from the team's additions:

1. **`SESSION_BUSY` is its own code**, distinct from `STALE_RESULT` — which matters precisely
   because both are 409, and the frontend has to tell them apart to show the right message. The
   user-facing text is fixed verbatim: *"Your last request is still running. Please wait a moment
   and try again."*
2. **The lock is always released** — success, error, timeout, or cancellation. `async with`
   guarantees this by construction. The design states it as a requirement so nobody later rewrites
   it as a manual `acquire()` / `release()` pair that leaks the lock on the error path and wedges
   the session for its full 2-hour life.
3. **Reject, never queue.** A queued waiter can sit behind a 120-second call and then start its
   own, outliving the 150-second client lock — the user would see a timeout on a request that is
   still running and will still mutate their session. An immediate 409 is both faster and honest.

### Why the lock lives on the store, not in a middleware

`lock_for(session_id)` is created with the session and discarded with it, so eviction (P9) cannot
strand a lock and the lock table cannot outgrow the session table. A middleware-level registry
keyed by session ID would need its own eviction policy — a second lifecycle to keep in step with
the first, for no benefit.

---

## 5. P6 — Commit-after-success, no `await` mid-write (**new in this stage**)

**Team addition 3, and the strongest of the three.**

P5 makes concurrent mutations *serial*. P6 makes each mutation *atomic* with respect to the event
loop. These are different guarantees, and only P6 protects **readers** — `GET /api/sessions/{id}`
is deliberately unlocked, so without P6 a read landing mid-write would serialise a session that is
internally inconsistent.

```
WRONG                                   RIGHT
---------------------------------       ---------------------------------
session.suggestions = []                result = await llm.structured(...)   # no session writes
session.stale.clear("suggestions")      verified = verify(result)            # sync
result = await llm.structured(...)      # ---- single synchronous commit ----
session.suggestions = result.items      session.suggestions = verified.items
                                        session.stale.clear("suggestions")
```

The left column clears the staleness flag **before** the content exists: any read during the
120-second call sees `stale: false` with empty suggestions, and the user is told their suggestions
are current when they have none. If the call then fails, the session keeps that lie until
something else sets the flag.

The rule, stated for all six units:

> **No service writes to `SessionState` before its LLM call returns. All writes for one flow
> happen in a single synchronous block with no `await` between the first write and the last.**

This is free — it is a statement about *where* existing writes go, not extra work — and it is the
difference between a lock that protects writers and a design that is also safe to read.

---

## 6. P7–P10 — inherited patterns, stated for the units that reuse them

### P7 — Untrusted-input envelope

`wrap_untrusted(tag, text)` wraps every untrusted block — `resume`, `job_description`,
`requirements`, `confirmed_facts` (`writing_sample` removed 2026-12-16) — in its own XML tag (NFR-206). The helper stays in Foundation (Functional
Design Q11) so all five other units call one implementation. Size limits are enforced **before**
wrapping, per Cross-Unit Constraint 2.

### P8 — Content-free logging by construction

NFR-103 permits session IDs, item IDs, counts and timings; it prohibits content. `print()` is
prohibited outright.

A single `log_event()` helper accepting only those typed fields is the only logging call site. The
point is structural: passing resume text becomes a **type error** rather than something a reviewer
has to notice. Every other mechanism for this — a convention, a checklist, a lint rule — fails
quietly the first time someone is in a hurry.

### P9 — Lazy expiry with an injected clock

`expire_inactive()` sweeps on every `create()` and every `get()`; there is no background task
(`business-logic-model.md` §2). Memory stays bounded without a scheduler, and the injected clock
is what makes the 2-hour rule testable without waiting two hours. A session's lock (P5) is created
and discarded with the session, so a sweep never strands one.

### P10 — In-memory-only I/O

Uploads are read into `BytesIO`; exports are built in `BytesIO` and streamed (NFR-102, FR-115). No
parser or exporter opens a path, and no temp file is created — including Unit 6, where fpdf2 and
python-docx both default to writing a file and must be given a buffer instead (Cross-Unit
Constraint 3).

---

## 7. Patterns deliberately **not** adopted

Recorded so a reviewer sees a decision rather than an omission.

| Not adopted | Why |
|---|---|
| Circuit breaker | One external dependency, one user. A breaker would add a state machine whose only effect is to fail requests the deadline already fails. |
| Bulkhead / connection pool tuning | Single worker, one concurrent flow by design (P5). |
| Caching (prompt caching, response caching) | Every prompt is a different resume. Recorded as a deliberate non-adoption in `tech-stack-decisions.md`. |
| Rate limiting | Local-only, one user, and NFR-405 already caps calls per flow. |
| Streaming | `parse()` is non-streaming and NFR-302 mandates it; 16,000 `max_tokens` is inside the safe non-streaming range. |
| Background task queue | Nothing outlives a request. The team's own rejection of queueing in Q2 is the same judgement at a smaller scale. |
| Horizontal scaling | Contradicts `technical-environment.md` §4. Single worker is load-bearing (`--workers > 1` 404s at random). |

---

## 8. Testable properties (PBT-02, PBT-03)

New in this stage, on top of the 12 in `nfr-requirements.md` §8.

| ID | Property |
|---|---|
| P-NFRD-1 | For any two concurrent mutating requests on one session, exactly one executes and the other raises `SessionBusyError` |
| P-NFRD-2 | For any outcome — success, error, timeout, cancellation — the session's lock is released |
| P-NFRD-3 | For any interleaving of a read with a mutation, the read never observes a session that violates RI-2, RI-4, P-ID-1 or P-ID-2 |
| P-NFRD-4 | No staleness flag is cleared before the content it describes is present (P6) |
| P-NFRD-5 | Concurrent reads are never rejected — only mutations contend |
| P-NFRD-6 | An evicted session leaves no lock behind (P5 + P9) |
| P-NFRD-7 | `log_event()` cannot be called with resume, JD, or writing-sample text — enforced by signature |

### Required example tests

1. Two concurrent `POST` calls on one session → one 200, one 409 with code `SESSION_BUSY`
2. A mutation that raises mid-flow → the lock is free afterwards, and a retry succeeds
3. A cancelled request (client disconnect) → the lock is free afterwards
4. A `GET` issued during a 120-second LLM call → returns 200 with the **pre-call** state, never a
   half-updated one
5. A failed LLM call → the staleness flag is **unchanged**, not cleared (P6)
6. `SESSION_BUSY` and `STALE_RESULT` are distinguishable by code, both 409
7. An expired session's lock is gone from the store after a sweep

---

## 9. Extension compliance

**Rebuilt 2026-12-16 at the team's correction.** The first version of this table invented rule
names from memory and omitted seven enforced rules. Every row below is checked against
`requirements.md` §8 (the project's per-rule scope, approved at Requirements Analysis) **and**
against the rule titles in `.aidlc-rule-details/extensions/`. The errors are listed at the end
rather than quietly fixed.

### 9.1 Security Baseline (Enabled, scoped per `requirements.md` §8.1)

| Rule | Project scope (§8.1) | This stage's design |
|---|---|---|
| SECURITY-01 Encryption at Rest and in Transit | N/A — no persistence store | **N/A, unchanged.** Nothing in this stage adds persistence |
| SECURITY-02 Access Logging on Network Intermediaries | N/A — no LB/gateway/CDN | **N/A, unchanged** |
| SECURITY-03 Application-Level Logging | **Enforced** | **Compliant — P8.** `log_event()` is the only call site; `event` is a closed `Literal`, and no parameter can carry content |
| SECURITY-04 HTTP Security Headers | **Enforced** (CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; HSTS N/A — no TLS locally) | **NEW IN THIS STAGE — C8 `SecurityHeadersMiddleware`.** This rule was **missing from the first version of this table**. It is an implementation item, not a paper one, and is in the Unit 1 code plan |
| SECURITY-05 Input Validation on All API Parameters | **Enforced** | **Compliant — P7** + Cross-Unit Constraint 2: size limits validated *before* wrapping, Pydantic schemas on every endpoint |
| SECURITY-06 Least-Privilege Access Policies | N/A — no cloud IAM | **N/A.** The first version mislabelled this rule "secrets management"; secrets are SECURITY-12 |
| SECURITY-07 Restrictive Network Configuration | N/A — `127.0.0.1` is the local analogue (NFR-201) | **N/A, unchanged** |
| SECURITY-08 Application-Level Access Control | **Partially enforced** (C2 = B) | **Unchanged.** P5 adds a *rejection* path (409), not an access path, so the accepted risk in NFR-204 is neither widened nor narrowed |
| SECURITY-09 Security Hardening and Misconfiguration Prevention | **Enforced** | **Compliant.** Generic error responses (P4, NFR-209); no default credentials; and this stage adds two hardening decisions — single worker is stated as a constraint, and `--reload` is excluded from the demo command |
| SECURITY-10 Software Supply Chain Security | **Partially enforced** | **Unchanged.** This stage adds **no new dependency** — `asyncio` and `secrets` are stdlib |
| SECURITY-11 Secure Design Principles | **Partially enforced** | **Compliant, and strengthened.** P6 (commit-after-success) is a secure-design decision: it removes a whole class of inconsistent-read defect structurally rather than by review |
| SECURITY-12 Authentication and Credential Management | **Partially enforced** | **Compliant.** `ANTHROPIC_API_KEY` in git-ignored `backend/.env`, never logged (NFR-205); P8 makes logging it a type error. No authentication exists to design |
| SECURITY-13 Software and Data Integrity Verification | **Partially enforced** | **Compliant.** Safe deserialization via Pydantic (NFR-208); NFR-302's schema-validated parsing covers LLM output |
| SECURITY-14 Alerting and Monitoring | N/A — no production deployment | **N/A, unchanged** |
| SECURITY-15 Exception Handling and Fail-Safe Defaults | **Enforced** | **Compliant — P4 and P2.** Every external call has explicit handling; every failure path raises rather than returning partial data (NFR-304); the global handler is the fail-safe default. **P5 addition 2** (the lock is always released) is a fail-safe-defaults requirement in its own right |

### 9.2 Property-Based Testing (Enabled, Partial mode: PBT-02, 03, 07, 08, 09)

| Rule | Project scope (§8.2) | This stage's design |
|---|---|---|
| PBT-02 **Round-Trip Properties** | **Enforced** — Pydantic model serialization round-trips | **Compliant.** This stage adds no new Pydantic model, so the existing round-trip coverage is unchanged. *(The first version wrongly described PBT-02 as "properties stated before code" — that is PBT-01, which is advisory here)* |
| PBT-03 **Invariant Properties** | **Enforced** | **Compliant — §8.** P-NFRD-3 and P-NFRD-4 are invariants in exactly PBT-03's sense: "a read never observes a session violating RI-2, RI-4, P-ID-1 or P-ID-2" and "no staleness flag is cleared before its content exists" |
| PBT-07 **Generator Quality** | **Enforced** — domain generators, not raw primitives | **Compliant.** Request *interleavings* are generated, not hand-enumerated; the generator produces orderings over domain operations rather than random ints |
| PBT-08 **Shrinking and Reproducibility** | **Enforced, CI sub-requirement waived** (C1 = A) | **Compliant.** Shrinking never disabled; Hypothesis prints the seed. *(The first version claimed "CI integration" — **there is no CI in this project**, and the waiver is documented in §8.2)* |
| PBT-09 **Framework Selection** | **Enforced** — Hypothesis + pytest | **Compliant.** No new framework introduced. *(The first version described PBT-09 as "CI integration", which is not what the rule is)* |
| PBT-01, 04, 05, 06, 10 | **Advisory** (Partial mode) | PBT-06 stateful testing would be the natural fit for the P5 lock, and is **explicitly not required** for the MVP per §8.2. P-NFRD-1 and P-NFRD-2 cover the same ground as example tests instead |

### 9.3 Resiliency Baseline

**Disabled.** Declined at Requirements Analysis; the rules file has never been loaded, and the
skip is logged at every stage. P2's single retry is one local reliability decision inside this
unit, not a re-adoption of the extension (NFR-307.2).

### 9.4 Errors in the first version of this table, recorded rather than silently fixed

The team caught these. Each is a case of writing a rule name from memory instead of reading
`requirements.md` §8 — the same failure mode as the Q1 session-ID question in this stage's plan.

| # | Error | Consequence had it stood |
|---|---|---|
| 1 | **SECURITY-04 omitted** and folded into an "N/A" group | The worst of the six: a rule the project marks **Enforced** would have had no implementation, and Unit 1 would have shipped with no security headers |
| 2 | SECURITY-06 called "secrets management" | It is **Least-Privilege Access Policies** (N/A here). Secrets are SECURITY-12, which was also missing — so secrets compliance was recorded against the wrong rule and the right rule was absent |
| 3 | SECURITY-09, 10, 11, 12, 13, 14, 15 omitted entirely | Seven rules unexamined, four of which this stage actually bears on (09, 11, 12, 15) |
| 4 | SECURITY-01 rationale given as "`127.0.0.1` only, no network hop" | §8.1's actual rationale is "no persistence store". Right verdict, wrong reason — and the reason is what a reviewer checks |
| 5 | PBT-02 called "properties stated before code" | That is PBT-01 (advisory). PBT-02 is **round-trip**, so the one enforced rule was not evaluated |
| 6 | PBT-09 called "CI integration ... runs with the suite" | PBT-09 is **framework selection**. **This project has no CI at all** — PBT-08's CI sub-requirement is formally waived in §8.2. The claim was not merely mislabelled, it was false |

**Why this happened and what prevents it next time**: a compliance table is the one artifact where
paraphrasing from memory is indistinguishable from checking, because every row looks the same once
written. The fix is mechanical — the rule name in column 1 is now quoted from the rule file's own
heading, and the scope in column 2 from `requirements.md` §8, so any future drift is visible as a
mismatch between the two columns rather than hidden inside a plausible sentence.
