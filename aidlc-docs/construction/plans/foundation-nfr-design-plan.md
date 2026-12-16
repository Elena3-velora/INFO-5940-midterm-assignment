# NFR Design Plan — Unit 1: Foundation

**Unit**: Foundation (owner: Linghui Zhou) — build 1 of 6
**Scope**: Executed **once**, covering all six units, per the 2026-12-16 workflow amendment.
**Inputs**: `construction/foundation/nfr-requirements/nfr-requirements.md` (49 NFRs: 40 inherited
+ 9 new), `tech-stack-decisions.md`, the four Functional Design artifacts, `requirements.md` §6,
`technical-environment.md`, `application-design/components.md` and `services.md`.

**Standing Rule 4 applies**: only decisions the approved documents do not already settle are
asked, and every question carries a recommendation.

---

## Execution steps

- [x] **A.** Read the NFR requirements and re-read the Functional Design artifacts
- [x] **B.** Evaluate all five mandated question categories; record which are already settled,
      with sources
- [x] **C.** Generate questions for the genuinely open choices only
- [x] **D.** Store this plan
- [ ] **E.** Collect answers; check for vagueness, ambiguity, and conflicts with approved
      documents — ask before writing if any conflict appears
- [ ] **F.** Generate `nfr-design/nfr-design-patterns.md`
- [ ] **G.** Generate `nfr-design/logical-components.md`
- [ ] **H.** Standing Rule 1 check — assess impact on `requirements.md` and `stories.md`, prompt
      if impacted
- [ ] **I.** Validate all content per `common/content-validation.md` before file creation
- [ ] **J.** Extension compliance summary (Security Baseline, Property-Based Testing)
- [ ] **K.** Present the standardized 2-option completion message; log in `audit.md`

---

## Step B — the five mandated categories

The rule file requires all five to be evaluated and forbids skipping one without justification.
Four are substantially settled. Each row names the document that settles it, so a reviewer can
check rather than trust.

| Category | Status | Settled by |
|---|---|---|
| **Resilience** | **Settled** | NFR-307 (one retry, transient only), NFR-307.1 (the `APITimeoutError` ordering rule), NFR-308 (`max_retries=0`), NFR-309 (server-side refusal fallback), NFR-303/304 (fail closed, uniform message, 502), NFR-404 (120s total deadline). Resiliency Baseline was **declined** at Requirements Analysis and its rules file was never loaded. |
| **Scalability** | **Settled, and deliberately absent** | Single-user, local-only: NFR-201 binds `127.0.0.1`, NFR-401 budgets one user's flow, NFR-405 fixes one LLM call per flow. There is no horizontal scaling story to design, and inventing one would contradict `technical-environment.md` §4. |
| **Performance** | **Settled** | NFR-401 (flow budget), NFR-404 (deadline), NFR-405 (one call per flow), NFR-406 (16,000 `max_tokens`), NFR-306 (effort per call, Cross-Unit Constraint 1), and the 150s client lock in `frontend-components.md`. |
| **Security** | **Mostly settled — one open item (Q1)** | NFR-101/102/103/106 (privacy), NFR-201/202 (binding, CORS), NFR-205 (key handling), NFR-206 (XML wrapping), NFR-209 (no stack traces), SECURITY-05 (input validation, Cross-Unit Constraint 2). **Not settled**: how the session identifier is generated — the ID table in `domain-entities.md` §7 covers in-session entities only, and `session_id` is typed `str` with no scheme. |
| **Logical Components** | **Mostly settled — one open item (Q2)** | `components.md` and `services.md` fix the component set; `business-logic-model.md` fixes the session store, the LLM call flow, and the staleness machine. **Not settled**: whether anything serializes concurrent mutations of one session's state server-side. |

Three further items were checked and found **settled by an existing document**, so they are
recorded here rather than asked:

- **Session eviction** — `business-logic-model.md` §2: `expire_inactive()` sweeps on every
  `create()` and every `get()`; no background task. Abandoned sessions are collected by the next
  caller's sweep, so memory is bounded without a scheduler.
- **Logging library** — stdlib `logging`, fixed by `technical-environment.md` §7 and
  `requirements.md` SECURITY-03. `print()` is prohibited. The *shape* of the call is a design
  decision taken in the artifact (see below), not a question.
- **Process model** — `technical-environment.md` §4's documented run command has no `--workers`,
  so uvicorn runs a single worker. This is load-bearing rather than incidental and is recorded as
  a constraint in the artifact.

---

## Step C — open questions

Two. Both affect code that Unit 1 generates next, and neither is answered by any approved
document.

---

### Question 1 — How is `session_id` generated?

`domain-entities.md` §7 fixes the scheme for every *in-session* identifier (`exp2.b3`, `fact4`,
`sug12`) but not for the session identifier itself; `SessionStateResponse.session_id` is just
`str`. The session ID is the **only** credential in the product — there is no login, so
possessing the ID is possessing the resume, the job description and the writing sample.

The exposure is real but bounded. NFR-201 binds the server to `127.0.0.1`, so a guess must come
from this machine; NFR-202 restricts CORS to `http://localhost:5173`, which stops a random website
from reading responses — though it does **not** stop one from *issuing* guesses. The realistic
threat is another process or another page on the same machine enumerating IDs during the 2-hour
window.

| Option | Consequence |
|---|---|
| **A — `secrets.token_urlsafe(32)`** *(recommended)* | 256 bits from a CSPRNG. Not guessable, not enumerable, no ordering leaked. One stdlib import, same line count as any alternative. The cost of getting this right is zero, and the cost of getting it wrong is the whole document set's privacy posture. |
| **B — `uuid.uuid4()`** | Also CSPRNG-backed in CPython and acceptable in practice (122 random bits). Slightly weaker, and `uuid` reads as "identifier" rather than "secret", which invites a later change to `uuid1()` — time- and MAC-based, and therefore predictable. |
| **C — sequential integers** | Rejected. Trivially enumerable; `GET /session/1` through `/session/50` reads every session on the machine. Listed only to record that it was considered and refused. |
| **D — Other** | Specify. |

**[Answer]**:

---

### Question 2 — Does the server serialize concurrent mutations of one session?

`frontend-components.md` specifies a client-side request lock: one in-flight mutating request per
tab. That lock is **in the browser**, so it does not survive a second tab, a page reload during a
call, or a double-submit that beats a React state update.

Why this is not theoretical here. Handlers are `async def`, and every LLM flow `await`s for up to
120 seconds (NFR-404). An `await` yields the event loop, so two mutating requests for the same
session genuinely interleave rather than merely racing in principle. Both read `SessionState`,
both mutate, and the second write wins. The casualties are exactly the invariants this project is
built on: the monotonic ID counters (P-ID-1 — "all live IDs are unique"), the retired-ID set
(P-ID-2 — the core PR-1 property), and the staleness flags (FR-903), where a lost update means
**stale content presented as fresh**. That is a truthfulness failure, not a UX glitch.

| Option | Consequence |
|---|---|
| **A — per-session `asyncio.Lock`; a second concurrent mutation returns 409** *(recommended)* | One lock per session, acquired by mutating endpoints only; reads stay unlocked. A caller who arrives while a flow is running gets an immediate 409 and a clear message, not a silent corruption. Fast, honest, and a handful of lines in one dependency. |
| **B — per-session lock that queues instead of rejecting** | Safe, but the waiter can sit behind a 120-second LLM call and then start its own — the browser's 150-second lock (NFR-404) expires first, so the user sees a timeout on a request that is still running and will still mutate their session. Worse than a 409. |
| **C — rely on the client-side lock alone** | No server code. Accepts that two tabs or one reload can break P-ID-1, P-ID-2 and FR-903 silently. Defensible only if the team judges multi-tab use out of scope — but the failure mode is invisible, and it falsifies the verification guarantees rather than degrading them. |
| **D — Other** | Specify. |

**[Answer]**:

---

## Design decisions taken without asking (Standing Rule 4)

Recorded here so they are visible at the approval gate rather than discovered in code. Each
follows from an approved requirement; none is a free choice.

1. **A single `log_event()` helper is the only logging call site.** NFR-103 and SECURITY-03
   permit session IDs, item IDs, character counts and timings, and prohibit content. A helper that
   accepts only those typed fields makes a leak a type error instead of a code-review miss — the
   same "make it structurally impossible" approach PR-1 already takes with verification.
2. **Single uvicorn worker is a constraint, not a default.** The session store is an in-process
   dict, so `--workers 2` would route a user's requests to a process that has never heard of their
   session and 404 at random. `--reload` likewise drops every session on file change: fine in
   development, and the reason it must not appear in any demo instruction.
3. **The 120-second deadline is owned by `LLMClient.structured()` alone.** One owner, so no
   caller can extend it and no two timeouts can disagree (NFR-404, NFR-301).
4. **Error mapping stays exactly as `services.md` states**: `LLMError` → 502, `SessionNotFound` →
   404, validation → 422, with NFR-209's no-internals rule applied at the handler boundary.
