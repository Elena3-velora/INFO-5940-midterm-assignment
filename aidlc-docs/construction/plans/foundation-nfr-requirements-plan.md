# NFR Requirements Plan: Unit 1 — Foundation (covering all six units)

**Stage**: CONSTRUCTION — NFR Requirements
**Unit**: Unit 1 — Foundation (build position 1 of 6)
**Scope**: **EXECUTED ONCE, COVERING ALL SIX UNITS** per the 2026-12-16 workflow amendment
**Owner**: Linghui Zhou
**Date**: 2026-12-16
**Rule file**: `.aidlc-rule-details/construction/nfr-requirements.md`

**Basis**: `construction/foundation/functional-design/` (all four artifacts),
`requirements.md` §6 (40 NFRs) and §8, `technical-environment.md` §1–§9,
`execution-plan.md` → "Cross-Unit NFR Constraints" and "Extension Enforcement Map",
`aidlc-state.md` → Extension Configuration.

> **Why this stage covers six units.** `execution-plan.md` was amended on 2026-12-16 so NFR
> Requirements and NFR Design run once, inside Unit 1, and Units 2 to 6 reuse the output. The
> artifacts this stage produces are therefore a **binding contract inherited by every later
> unit**, not Foundation-local documents. Anything left unstated here is unstated for all six.

---

## Step 1: Analyze Functional Design (COMPLETE)

- [x] Read all four functional-design artifacts for Unit 1
- [x] Read `requirements.md` §6 (40 non-functional requirements across 7 groups)
- [x] Read `technical-environment.md` (stack, constraints, prohibited libraries, code patterns)
- [x] Read `execution-plan.md` → Cross-Unit NFR Constraints (3 mandatory items)
- [x] Read Extension Configuration and per-rule scoping

### What the functional design established that bears on NFRs

| Finding | NFR consequence |
|---|---|
| `LLMClient.structured()` is the single LLM boundary, called by all 5 later units | Timeout, retry and concurrency policy set here applies to every unit at once |
| `SessionStore` is in-memory with lazy expiry and an injected clock | No persistence, no cache, no connection pool to specify |
| Staleness is a 3-flag machine with server-side export blocking | Correctness obligation, not a performance one |
| `extract_contact_block()` is deterministic and runs before any LLM call | NFR-106 is enforced by call order, so it needs no runtime control |
| 49 testable properties, Hypothesis + pytest | Quality gates already quantified in NFR-502/503/504 |
| 9-step wizard, one generation request at a time, locked UI | Concurrency is bounded by the UI, not by server capacity |

---

## Step 2: NFR Assessment Plan

- [x] A. Analyze functional design (Step 1)
- [x] B. Determine which NFR categories are already settled by approved documents
      (Standing Rule 4) and record **where** each is settled
- [x] C. Generate questions **only** for genuinely open decisions, each with a recommendation
- [x] D. Store this plan with embedded `[Answer]:` tags
- [x] E. Collect answers and validate for vagueness or contradiction; create a clarification
      questions file if any ambiguity appears — **COMPLETE 2026-12-16**. All five answered; none
      vague; none contradicting each other. **Q1 was answered D, correcting an inconsistency
      between the plan's own Q1 and Q3 recommendations.** Four technical claims in the answers
      were verified against primary sources before use — all four correct. No clarification file
      needed.
- [x] F. Generate `aidlc-docs/construction/foundation/nfr-requirements/nfr-requirements.md` —
      the six-unit NFR contract, including the three Cross-Unit NFR Constraints
- [x] G. Generate `aidlc-docs/construction/foundation/nfr-requirements/tech-stack-decisions.md`
      — every stack choice with its source and its rationale
- [x] H. Evaluate Security Baseline and PBT compliance for this stage; record
      compliant / non-compliant / N/A per rule with rationale — see `audit.md`
- [x] I. Present the standardized 2-option completion message and wait for explicit approval
- [x] J. Log approval in `audit.md` (timestamp read from `date -u`); mark NFR Requirements
      complete in `aidlc-state.md` — *(ticked 2026-12-17: approval logged in `audit.md`
      "CONSTRUCTION — NFR Requirements APPROVAL", 2026-12-16T17:39:37Z; marked complete in
      `aidlc-state.md`)*

---

## Step 3: Categories already settled — recorded, not asked (Standing Rule 4)

The rule file lists eight question categories. **Six are already settled** by approved
documents. Per Standing Rule 4 they are recorded here with their source rather than asked.

| Category | Settled? | Where, and what it says |
|---|---|---|
| **Scalability** | **Settled** | Not applicable by design. `technical-environment.md` §4 and NFR-201: local-only, bound to `127.0.0.1`, single user, no database, no cloud. NFR-105: no accounts. There is no load to scale, no growth curve, and no capacity plan to make. |
| **Availability** | **Settled** | Not applicable by design. §4: runs on a laptop for development and the demo; restarting the server clears everything (FR-103). No uptime target, no failover, no DR — and the Resiliency Baseline was **opted out** at Requirements Analysis. |
| **Tech stack selection** | **Settled** | `technical-environment.md` §1–§3 fixes every choice: Python 3.12+/`uv`, FastAPI, Pydantic v2, `anthropic`, pdfplumber, python-docx, fpdf2, uvicorn; React 19 + Vite, native `fetch`, `useState`/`useReducer`, CSS modules; `claude-opus-5-5` primary with `claude-sonnet-5-5` via `LLM_MODEL` (NFR-402). §7 lists 19 prohibited choices (NFR-701). **This is the stated reason the NFR stages were consolidated into one pass.** |
| **Security** | **Settled** | `requirements.md` §6.2 (NFR-201 to 210), §6.1 (NFR-101 to 106), and §8.1's per-rule Security Baseline scoping, including the SECURITY-08 resolution. Threat model: single local user, no accounts, prompt injection treated as the live threat (NFR-206), session ID as capability token (NFR-204, accepted risk). |
| **Maintainability** | **Settled** | §6.6 NFR-601 to 605: type hints, strict TS, no logic in route handlers, verification isolated in its own module, lock files committed, provider swappability via the single LLM boundary. |
| **Testability** | **Settled** | §6.5 NFR-501 to 508: `FakeLLMClient` with no network, ≥80% coverage on `app/services` and `app/verification`, `ruff`/`mypy`/`eslint`/`tsc` clean, one test per truthfulness rule, an 8–10 pair eval set, no CI. Plus PBT Partial mode (PBT-02, 03, 07, 08, 09) and the 49 properties named in Functional Design. |

**Two categories are genuinely open** — performance/reliability specifics and usability — and
they are the only subjects of the questions below.

### Why these two are open

`requirements.md` §6.4 contains exactly three performance requirements: an end-to-end target of
about 10 minutes (NFR-401), the model choice (NFR-402), and "the only external call is to
Anthropic" (NFR-403). **Nothing specifies a per-call timeout, a retry policy, or whether
multi-item work runs sequentially or concurrently.** Those three gaps sit directly on
`LLMClient.structured()`, which all six units call, so they cannot be deferred to a later unit —
deferring them means five units each inventing their own answer.

Accessibility appears in no approved document at all.

---

## Step 4: Questions

> **Note (2026-12-17):** the five `[Answer]:` tags below had been left blank. The answers were
> copied word for word on 2026-12-17 from the team's answers in `audit.md`, entry "NFR
> Requirements (Unit 1 — Foundation, all six units): Answers and Artifacts", timestamp
> 2026-12-16T17:20:07Z. The team answered on 2026-12-16; nothing was changed or added.

**5 questions.** Each carries a **Recommendation**. If you agree with all of them, replying
"all recommended" is enough — I will record **A** for Q1, **B** for Q2, **A** for Q3, **A** for
Q4 and **B** for Q5, and note it in `audit.md`.

Questions 2 and 3 are the ones that most affect whether the demo works on the day.

---

### Performance

## Question 1 — Per-call timeout

The `anthropic` SDK's default request timeout is **10 minutes**. NFR-401 budgets about
**10 minutes for the entire session**, upload to export, across roughly 6 to 8 LLM calls. The
default therefore permits a single hung call to consume the whole budget, and
`frontend-components.md` already sets a 90-second **client** timeout — so without a matching
server-side limit the browser would give up while the server kept waiting.

A) **Explicit per-call timeout of 60 seconds**, set on the `AsyncAnthropic` client in
`app/llm/client.py`. A timeout raises `LLMError`, which surfaces as the uniform NFR-303 retry
message. The 90-second client timeout stays as the outer bound, so the server always fails
first and the user always sees the server's message rather than a browser-side guess.

B) **Per-call timeout of 120 seconds**, on the grounds that `effort="high"` rewriting calls on a
long resume may legitimately take longer, with the client timeout raised to 150 seconds to match.

C) **Leave the SDK default** and rely on the client timeout alone.

D) Other (please describe after the [Answer]: tag below)

**Recommendation: A.** 60 seconds is generous for a single structured call and still leaves
room for 6 to 8 of them inside NFR-401's budget. Option C is the one to avoid: the server
outliving the client means an orphaned call still being billed after the user has already seen a
failure, and no way to tell a slow call from a dead one. If `high`-effort calls prove slower in
practice, raising one constant is a one-line change — the interface does not move.

[Answer]: D. Use one total deadline of 120 seconds for structured(), including any retry and delay, and raise the client timeout from 90 to 150 seconds. With option A plus a retry, two 60-second attempts exceed the 90-second client timeout, so the browser would give up first. High-effort calls on a long resume may also need more than 60 seconds. We approve updating frontend-components.md.

## Question 2 — Concurrency for multi-item work

Three flows involve N items: matching N requirements (Unit 2), generating suggestions for N
bullets (Unit 3), and producing follow-up questions (Unit 2). The functional design does not say
whether each is **one call covering all items** or **one call per item**, and the difference is
roughly 10x in wall-clock time for a resume with 20 bullets.

A) **One call per flow, all items in a single prompt.** Each flow makes exactly one LLM call
whose schema returns a list. Simplest, fewest tokens, best latency — but one refusal or
`max_tokens` loses the whole flow.

B) **One call per flow, all items in one prompt, with `max_tokens` sized for the largest
realistic case** (20,000-character resume cap per FR-113). Same as A, plus an explicit statement
that each flow is a single call and that no unit may fan out per item without amending this
contract.

C) **Fan out per item, bounded to 4 concurrent calls** via `asyncio.Semaphore`, so a single
failure loses only one item.

D) Other (please describe after the [Answer]: tag below)

**Recommendation: B.** Option C's apparent robustness is largely illusory here: FR-430 already
drops untraceable suggestions and reports a count, so partial results are handled — but 20
concurrent calls on a single API key is the most likely way to meet a rate limit during the
demo, which is a worse failure than retrying one call. B is A plus the thing A leaves implicit:
without a written statement, five units each decide for themselves, and the first fan-out that
appears will be discovered at Build and Test. Sizing `max_tokens` explicitly also keeps
`stop_reason == "max_tokens"` (NFR-303) from becoming the default outcome on a long resume.

[Answer]: B. One call per flow is faster and avoids rate limits. No unit may fan out per item without changing this contract.

---

### Reliability

## Question 3 — Retry on transient failures

The Resiliency Baseline extension was **opted out** at Requirements Analysis, so no retry,
backoff or circuit-breaker rules were loaded. NFR-304 requires error paths to **fail closed**,
and NFR-303 defines the user-facing failure. Neither says whether a transient error — HTTP 429,
a 5xx from Anthropic, a dropped connection — is retried before the user sees a failure.

A) **One automatic retry on transient errors only** (429, 5xx, connection errors), after a
2-second delay, inside `LLMClient.structured()`. `refusal` and `max_tokens` are **never**
retried — they are deterministic outcomes, and NFR-303 classes them as errors. A second failure
raises `LLMError`. The retry is invisible to callers, so no unit's code changes.

B) **No automatic retry.** Any failure raises `LLMError` immediately and the user presses the
Retry button in `ErrorBanner`.

C) **Three retries with exponential backoff** (2s, 4s, 8s).

D) Other (please describe after the [Answer]: tag below)

**Recommendation: A.** This is the single most likely thing to break a live demo: a rate limit
on one call out of eight, with no retry, shows the user a failure for something that would have
worked one second later. Option C conflicts with Question 1's timeout — up to 14 seconds of
backoff on top of three 60-second attempts is nearly 3 minutes on one call, a fifth of NFR-401's
whole budget. Option B is defensible and honest (the user can retry), but it spends the user's
attention on something code can handle.

Note this does **not** reopen the Resiliency Baseline opt-out. One retry at the single LLM
boundary is a local reliability decision inside this unit's design, not the extension's full
rule set; the opt-out stays logged and its rules stay unloaded.

[Answer]: A, with two conditions. Set max_retries=0 on the AsyncAnthropic client, because the SDK already retries twice by default and would stack with ours. Do not retry timeouts. In the SDK, APITimeoutError is a subclass of APIConnectionError, so exclude it explicitly. Retry only if enough of the 120-second deadline remains.

## Question 4 — `max_tokens` per call

`technical-environment.md` §9's reference client passes `max_tokens=16000` for every call.
Foundation's four artifacts and the export template imply very different output sizes — a
cover letter is roughly 400 words, a 20-bullet suggestion batch with rationales is far larger.

A) **Per-call `max_tokens`, passed by the caller** with a documented default of 16,000:
extraction and matching 8,000; suggestions 16,000; cover letter 4,000; follow-up questions
4,000. `structured()` takes `max_tokens: int = 16000`.

B) **Keep a single 16,000 for every call**, as §9 shows.

C) Other (please describe after the [Answer]: tag below)

**Recommendation: A.** With option B a cover-letter call is permitted four times the output it
should ever produce, which turns a prompt-injection-induced runaway into a long, expensive,
successful-looking response rather than a clean `max_tokens` error. Per-call limits also make
`stop_reason == "max_tokens"` meaningful: it says "this flow produced more than it should",
which is useful at Build and Test. The parameter has a default, so no existing call site breaks.

[Answer]: B. Keep 16,000 for every call, as one named constant. On claude-opus-5-5 thinking is always on and counts toward max_tokens, so 4,000 could cut off a high-effort cover letter before it finishes.

---

### Usability

## Question 5 — Accessibility baseline

No approved document mentions accessibility. The rule file asks, the UI is a nine-step form-heavy
wizard, and `frontend-components.md` already specifies disabled states, banners and an overlay —
all of which have accessibility consequences whether or not they are stated.

A) **No accessibility requirement** for the MVP; out of scope, revisit post-MVP.

B) **A minimum baseline, stated as three NFRs**: every control reachable and operable by
keyboard; every form field has a programmatically associated label; `StaleBanner` and
`ErrorBanner` use `role="alert"` so a screen reader announces a staleness or failure message
that appears without a page change. Checked by the existing `vitest` + React Testing Library
suite, whose queries are accessible-name based by default.

C) **Full WCAG 2.1 AA conformance** with an audit before the demo.

D) Other (please describe after the [Answer]: tag below)

**Recommendation: B.** The three items in B cost nearly nothing because React Testing Library
already queries by role and accessible name — a test written the normal way fails when a label
is missing, so most of the baseline is enforced by tests the team is writing anyway. Option C is
not deliverable today and would need an audit gate this workflow does not have. Option A is worth
rejecting on the product's own terms: the personas include an international student using a
tailoring tool under time pressure, and `role="alert"` on the staleness banner is precisely what
stops a user from missing the one message that explains why export is blocked.

[Answer]: B. These basics cost little and our normal frontend tests can check them.

---

## How to answer

Fill in a letter after each of the five `[Answer]:` tags, or reply "all recommended" for
**A, B, A, A, B**.

Once answered, Steps F to J produce `nfr-requirements.md` and `tech-stack-decisions.md` under
`aidlc-docs/construction/foundation/nfr-requirements/`, covering all six units, including the
three mandatory Cross-Unit NFR Constraints from `execution-plan.md`:

1. **NFR-306** — the per-call effort table, stated for all six units
2. **SECURITY-05** — input validation as a binding contract inherited by Units 2 to 6
3. **NFR-102** — Unit 6's export must stream DOCX/PDF bytes in memory, never to disk or temp
