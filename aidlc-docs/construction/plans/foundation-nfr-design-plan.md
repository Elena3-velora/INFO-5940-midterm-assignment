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
- [x] **E.** Collect answers; check for vagueness, ambiguity, and conflicts with approved
      documents — ask before writing if any conflict appears
- [x] **F.** Generate `nfr-design/nfr-design-patterns.md` *(ticked 2026-12-17: the file exists; audit.md "NFR Design, Part 2 (answers + artifacts)")*
- [x] **G.** Generate `nfr-design/logical-components.md` *(ticked 2026-12-17: the file exists; same audit entry)*
- [x] **H.** Standing Rule 1 check — assess impact on `requirements.md` and `stories.md`, prompt
      if impacted *(ticked 2026-12-17: audit.md "NFR Design, Part 2", section "Standing Rule 1 — requirements and stories impact")*
- [ ] **I.** Validate all content per `common/content-validation.md` before file creation *(left unticked 2026-12-17: no record in audit.md or the commits that this validation was done. The two files hold no Mermaid diagrams, only plain code blocks, but that was checked on 2026-12-17, not at the time)*
- [x] **J.** Extension compliance summary (Security Baseline, Property-Based Testing) *(ticked 2026-12-17: audit.md "NFR Design, Part 2", extension compliance table)*
- [x] **K.** Present the standardized 2-option completion message; log in `audit.md` *(ticked 2026-12-17: audit.md "NFR Design, Part 2" context line, then "NFR Design APPROVED with corrections")*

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
| **Security** | **Settled** *(corrected 2026-12-16 — see the Q1 correction below)* | NFR-101/102/103/106 (privacy), NFR-201/202 (binding, CORS), NFR-204 (session ID as capability token), NFR-205 (key handling), NFR-206 (XML wrapping), NFR-209 (no stack traces), SECURITY-05 (input validation, Cross-Unit Constraint 2), and **FR-101 + business-rules.md X-5 + technical-environment.md §8**, which fix session ID generation as `secrets.token_urlsafe(16)`. |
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

> **⚠️ THIS QUESTION SHOULD NOT HAVE BEEN ASKED.** Its premise was false. See the correction
> below, which is recorded in place of the original premise rather than deleting it.

The question claimed that no approved document settles session ID generation, on the strength of
`domain-entities.md` §7 covering only in-session identifiers (`exp2.b3`, `fact4`, `sug12`) and
`SessionStateResponse.session_id` being typed `str`.

| Option | Consequence |
|---|---|
| **A — `secrets.token_urlsafe(32)`** *(was recommended — superseded)* | 256 bits from a CSPRNG. Not wrong, but it would have **changed an approved decision** without anyone intending to. |
| **B — `uuid.uuid4()`** | Weaker and semantically misleading. Not chosen. |
| **C — sequential integers** | Rejected — trivially enumerable. |
| **D — Other** | Specify. |

**[Answer]**: **D — keep `secrets.token_urlsafe(16)`.** The team's reason, verbatim:

> "This is already settled in FR-101, NFR-204, business-rules.md X-5 and technical-environment.md
> §8. 16 bytes is 128 bits of randomness, which cannot realistically be guessed on a local app.
> Please correct the plan's statement that no approved document settles this."

**Correction — all four references verified, 2026-12-16.** The team is right on every one:

| Reference | Text found |
|---|---|
| `requirements.md` FR-101 | "shall create a session with a random ID (`secrets.token_urlsafe(16)`) via `POST /api/sessions`" |
| `requirements.md` NFR-204 | "mitigated by `127.0.0.1` binding and `secrets.token_urlsafe(16)` IDs" |
| `business-rules.md` X-5 | "Session IDs are `secrets.token_urlsafe(16)`" → FR-101 |
| `technical-environment.md` §8 | "Session IDs are random (`secrets.token_urlsafe(16)`)" |

**The premise was wrong, and the error was mine.** I checked `domain-entities.md` §7 — where the
*other* ID schemes live — found no session-ID row, and concluded the decision was open without
searching the requirements. X-5 is in `business-rules.md`, a document written in this same
session. Looking in the one plausible place and stopping is how an approved decision gets quietly
reopened; had the team not caught it, `secrets.token_urlsafe(32)` would have shipped in conflict
with FR-101, NFR-204 and X-5 at once.

**On the sizing**, the team's judgement also holds on its own terms: 128 bits of CSPRNG output is
not guessable by brute force in any amount of time, and the realistic threats to a session ID are
leakage and reuse, which more bits do not address. 256 bits would have been security theatre on
top of a settled, sufficient decision. **`secrets.token_urlsafe(16)` stands, unchanged.**

**Resolution**: no design change, no document change. The Security category above is corrected
from "one open item" to **Settled**, and FR-101 / NFR-204 / X-5 / §8 are named as its sources.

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

**[Answer]**: **A — per-session `asyncio.Lock`, 409 on contention**, with three team additions,
all adopted:

1. **A distinct error code `SESSION_BUSY`**, so the frontend can tell this 409 apart from
   `STALE_RESULT`. User-facing message, fixed verbatim: *"Your last request is still running.
   Please wait a moment and try again."*
2. **The lock is always released** — after success, after an error, after a timeout, and after a
   cancelled request.
3. **LLM flows write to the session only after the call succeeds**, in one step with **no `await`
   between read and write**, so no reader can observe a half-updated session.

**Why addition 3 is the strongest of the three.** The lock alone makes concurrent mutations
*serial*; addition 3 makes each mutation *atomic* with respect to the event loop. Those are
different guarantees, and only the second one protects **readers**: `GET /api/sessions/{id}` is
deliberately unlocked (option A locks mutations only), so without addition 3 a read landing
between a partial write and its continuation would serialise a session that is internally
inconsistent — wrong ID counters, or a staleness flag cleared before the content it describes
exists. That is FR-903 reported incorrectly, which is the failure class PR-1 exists to prevent.
The team closed a hole that option A as I wrote it left open.

Additions 1 and 2 both fit existing structure rather than adding any: `SESSION_BUSY` follows the
`SCREAMING_SNAKE` vocabulary already defined in `business-logic-model.md` §6, where
`STALE_RESULT` is also a 409 — which is exactly why distinguishing them matters. Addition 2 is
what `async with` gives by construction, and the design states it as a requirement so it cannot be
rewritten into a manual acquire/release that leaks a lock on the error path.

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
   **Team direction, 2026-12-16**: keep `--reload` in the development command and add a **separate
   demo/README command without it**. Applied to `technical-environment.md` §4 — two named
   commands rather than one, so the demo cannot inherit the development flag by accident.
3. **The 120-second deadline is owned by `LLMClient.structured()` alone.** One owner, so no
   caller can extend it and no two timeouts can disagree (NFR-404, NFR-301).
4. **Error mapping stays exactly as `services.md` states**: `LLMError` → 502, `SessionNotFound` →
   404, validation → 422, with NFR-209's no-internals rule applied at the handler boundary.
