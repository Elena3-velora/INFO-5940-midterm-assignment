# NFR Requirements: Unit 1 — Foundation (binding on all six units)

**Stage**: CONSTRUCTION — NFR Requirements
**Unit**: Unit 1 — Foundation (build position 1 of 6)
**Scope**: **EXECUTED ONCE, BINDING ON ALL SIX UNITS** (2026-12-16 workflow amendment)
**Owner**: Linghui Zhou
**Date**: 2026-12-16

> **This document is a contract, not a Foundation-local note.** `execution-plan.md` was amended
> on 2026-12-16 so NFR Requirements and NFR Design run once, inside Unit 1, and Units 2 to 6
> reuse the output instead of running their own NFR stages. Anything unstated here is unstated
> for all six units.

---

## 1. What is inherited, and what is new

| Source | Count | Status |
|---|---|---|
| `requirements.md` §6 (NFR-101 to 702) | **40** | **Inherited unchanged.** Approved at Requirements Analysis; re-validated against the Foundation functional design, no conflicts found. |
| New in this stage | **9** | NFR-307, NFR-308, **NFR-309**, NFR-404, NFR-405, NFR-406, NFR-801, NFR-802, NFR-803 |
| Inherited and amended | **1** | NFR-302 — the beta `parse` method, required by NFR-309 (§6) |

**Approved 2026-12-16.** All nine are now recorded in `requirements.md` §6 — the team's
direction was that "requirements match what we build". One inherited requirement, NFR-302, is
amended; see §6. The nine new requirements fill gaps that `requirements.md` §6.4
left open — it contained exactly three performance requirements and no timeout, retry, or
concurrency policy — plus accessibility, which appeared in no approved document.

**Numbering note**: `NFR-8xx` (usability) and `FR-8xx` (export) are different series. The
`NFR`/`FR` prefix disambiguates, as it already does for `NFR-7xx` and `FR-7xx`.

---

## 2. Reliability — new requirements

| ID | Requirement | Source |
|---|---|---|
| **NFR-307** | `LLMClient.structured()` shall retry **at most once** on a transient failure, after a 2-second delay. Transient means HTTP 429, HTTP 5xx, or a connection error. **`refusal` and `max_tokens` shall never be retried** — they are deterministic outcomes of the request, so a retry would fail identically while doubling cost and latency. **Timeouts shall never be retried.** A retry shall be attempted **only if enough of the NFR-404 deadline remains** for it to complete. The retry is invisible to callers; no unit's code changes. | Q3 = A + team conditions |
| **NFR-308** | The `AsyncAnthropic` client shall be constructed with **`max_retries=0`**. The SDK's own default is **2**, and SDK retries would stack multiplicatively with NFR-307's retry. | Team condition, verified |
| **NFR-309** | A `stop_reason: "refusal"` shall **fall back to another model** rather than failing. Requests shall send `betas=["server-side-fallback-2026-07-01"]` with `fallbacks="default"`, so the refused request is re-run server-side by refusal category inside the same call. The fallback shall complete **inside the NFR-404 120-second deadline** — it consumes the same budget and does not extend it. **If the fallback also refuses, NFR-303's uniform error message applies unchanged**, with no further attempt. | Approval gate decision, 2026-12-16 (§6) |

### NFR-307.1 — The timeout-exclusion rule, stated precisely

In the `anthropic` Python SDK the exception hierarchy is:

```
APITimeoutError  ->  APIConnectionError  ->  APIError  ->  AnthropicError  ->  Exception
```

`APITimeoutError` **is a subclass of `APIConnectionError`** (verified against
`anthropic-sdk-python` `src/anthropic/_exceptions.py`). A retry predicate written as
"retry on connection errors" therefore **catches timeouts too, silently**. The predicate must
exclude it explicitly:

```python
except APITimeoutError:
    raise LLMError(...) from None          # never retried — must precede the clause below
except (APIConnectionError, RateLimitError, InternalServerError):
    ...                                     # retry once, if budget remains
```

Ordering is load-bearing: the subclass clause must come first, or the parent clause swallows it.

### Why `max_retries=0` is mandatory, not stylistic

The SDK retries **timeouts** as well as transient errors, up to `max_retries`. Left at the
default of 2, a 120-second per-attempt timeout yields a worst case of
**120 × 3 = 360 seconds** on a single call — three times NFR-404's whole-call budget and well
past the client's 150-second limit. The team identified the stacking; the arithmetic confirms it
is not marginal.

### NFR-307.2 — Scope note on the Resiliency Baseline

A single retry at the LLM boundary **does not reopen the Resiliency Baseline opt-out**. That
extension was declined at Requirements Analysis and its rules file was never loaded; the opt-out
stands and continues to be logged at every stage. NFR-307 is one local reliability decision
inside this unit's design, not an adoption of the extension's rule set. Recorded so a later
reader does not mistake it for a silent re-enabling.

---

## 3. Performance — new requirements

| ID | Requirement | Source |
|---|---|---|
| **NFR-404** | `LLMClient.structured()` shall enforce a **single total deadline of 120 seconds**, covering the first attempt, the 2-second delay, and any NFR-307 retry. Exceeding it raises `LLMError`, surfaced as the uniform NFR-303 message. The frontend's request lock timeout is **150 seconds** (raised from 90), so the **server always fails first** and the user always sees the server's message. | Q1 = D |
| **NFR-405** | Each multi-item flow shall make **exactly one LLM call covering all items** — requirement matching, suggestion generation, and follow-up question generation. **No unit may fan out per item without amending this contract.** | Q2 = B |
| **NFR-406** | `max_tokens` shall be **16,000 for every call**, defined as a **single named constant** in `app/llm/client.py`. | Q4 = B |

### Why the deadline is one total budget rather than a per-attempt timeout

The plan recommended a 60-second per-call timeout (Q1 option A) **and** a retry (Q3 option A).
**Those two recommendations were inconsistent with each other**, and the team caught it: two
60-second attempts plus a 2-second delay is 122 seconds, which exceeds the 90-second client
timeout the functional design had already specified. The browser would have abandoned the
request while the server was still working — the user sees a failure, the server keeps going,
and the call is still billed.

A single total deadline removes the class of bug rather than re-tuning the numbers: there is one
budget, the retry must fit inside it, and the client's limit sits above it by construction.

The team also noted that `effort="high"` rewriting calls on a long resume may legitimately need
more than 60 seconds. With FR-113's caps — a 20,000-character resume plus a 15,000-character JD —
that is the realistic worst case, and 120 seconds accommodates it.

### Why one call per flow

- **Rate limits.** Twenty concurrent calls on one API key is the most likely way to meet a 429
  during a live demo. One call per flow cannot trip a concurrency limit.
- **Latency.** For a 20-bullet resume, one call beats twenty sequential calls by roughly an order
  of magnitude, which is what NFR-401's 10-minute end-to-end target depends on.
- **Partial failure is already handled.** FR-430 drops untraceable suggestions and reports a
  withheld count, so a flow does not need per-item isolation to degrade gracefully.
- **It must be written down.** Without an explicit prohibition, five units each decide
  independently and the first fan-out appears at Build and Test, after the code is written.

### NFR-406 — why a flat 16,000, and why `max_tokens` is not a safety control here

The plan recommended per-call limits (4,000 for the cover letter). **The team rejected this with
a correct technical reason, verified:**

> On `claude-opus-5-5`, **thinking is always on** — `thinking: {type: "disabled"}` and
> `budget_tokens` both return HTTP 400 at every effort level, and omitting the parameter runs
> adaptive thinking. **Thinking tokens count toward `max_tokens`** even though their text is not
> returned under the default `display: "omitted"`.

A 4,000-token ceiling on an `effort="high"` cover-letter call therefore budgets thinking **and**
output together, and would truncate the letter mid-sentence — surfacing as
`stop_reason == "max_tokens"`, which NFR-303 classes as an error. The user would see "could not
generate, please retry" on a call that was working correctly.

16,000 is also the documented safe default for **non-streaming** requests, which is what the
`parse()` methods are. Larger values are the point at which streaming becomes necessary
to avoid HTTP timeouts.

**Consequence worth stating:** the plan's rationale for per-call limits was that a flat 16,000
lets a prompt-injection-induced runaway produce a long, expensive, successful-looking response.
That rationale is **given up**, and `max_tokens` is not a containment control in this design.
Containment rests on NFR-206's XML wrapping, NFR-302's schema validation (output that is not the
requested shape fails to parse), and `app/verification/`'s deterministic checks. Recorded
explicitly so the trade is visible rather than implicit.

---

## 4. Usability and accessibility — new requirements

Accessibility appears in no approved document. These three are the agreed minimum (Q5 = B).

| ID | Requirement | Source |
|---|---|---|
| **NFR-801** | Every interactive control shall be reachable and operable by keyboard alone, in a logical tab order, including the Back control, the step bodies, and the Retry control. | Q5 = B |
| **NFR-802** | Every form field shall have a programmatically associated label — the contact panel (FR-133), the resume paste box, the JD box, the requirement list editor, and the suggestion edit fields. | Q5 = B |
| **NFR-803** | `StaleBanner` and `ErrorBanner` shall carry `role="alert"`, so a screen reader announces a staleness or failure message that appears without a page change. | Q5 = B |

**Verification costs almost nothing**: React Testing Library queries by role and accessible name
by default, so a test written the ordinary way already fails when a label is missing. NFR-507's
existing frontend test obligations cover these without a separate audit gate.

NFR-803 is the one that matters most for the product's own goals. FR-904 blocks export when a
result is stale, and the banner is the only thing explaining why — a user who cannot perceive it
sees a disabled button with no reason.

---

## 5. The three Cross-Unit NFR Constraints (mandatory)

`execution-plan.md` records these as obligations of this stage, created by the consolidation
itself: they are the NFR concerns that would otherwise have been caught in Units 2 to 6's own
NFR stages, which no longer run.

### Constraint 1 — NFR-306 effort, stated per call for all six units

`effort` is set inside `output_config`, not top-level. **On `claude-opus-5-5` the default effort
is `medium`** (where Claude Opus 5 defaulted to `high`), so every `high` call must set it
explicitly.

| Unit | Call | Effort | Why |
|---|---|---|---|
| 5 — Resume Pipeline | resume parsing | `medium` | Extraction |
| 2 — JD & Matching | `extract_requirements()` | `medium` | Extraction |
| 2 — JD & Matching | `match_requirements()` | `medium` | Matching |
| 2 — JD & Matching | `generate_follow_up_questions()` | `medium` | Extraction from matches |
| 3 — Suggestions | `generate_suggestions()` | **`high`** | Rewriting |
| 4 — Cover Letter | `draft_cover_letter()` | **`high`** | Writing |
| 6 — Export | — | — | No LLM call; export is deterministic |

### Constraint 2 — SECURITY-05 input validation, as a binding contract

Units 2 to 6 inherit, and may not weaken:

1. Every request body is a Pydantic model; no handler reads raw JSON.
2. Every size cap in FR-113 is enforced server-side: resume 20,000 characters, JD 15,000,
   writing sample 3,000. The browser may also check; the server always does.
3. Every validation failure raises `InvalidInputError` → 422 in the
   `{"error": {"code", "message"}}` envelope, **including FastAPI's own
   `RequestValidationError`**, which is remapped by the global handler.
4. No validation failure response exposes a stack trace, internal path, framework version, or
   field path (NFR-209).
5. Every `source_id` and `evidence_id` is confirmed to exist in the session before use
   (NFR-207, FR-423) — this is a truthfulness control as well as a validation one.

### Constraint 3 — NFR-102 export privacy

Unit 6's `services/export.py` shall build DOCX and PDF bytes **in memory only**. `python-docx`
and `fpdf2` shall write to `BytesIO`; no temp file, no disk path, no `NamedTemporaryFile`. The
ZIP of FR-802 shall likewise be assembled in memory. This extends FR-115's upload rule to the
output side, which no functional requirement states — export is the one place resume content
leaves the process as a file, and it is the last unit built, so the constraint is recorded first.

---

## 6. NFR-309 — refusal handling (**ADOPTED 2026-12-16**)

**Raised by this stage's verification, not by any question in the plan.** It was unsettled by
every approved document, so it was reported rather than decided — and **the team adopted
option A at the approval gate**:

> "A student should not be locked out because of a legitimate security or bioscience background,
> and retrying the same model would not help."

### The problem

`claude-opus-5-5` can decline a request through its safety classifiers: HTTP 200, with
`stop_reason: "refusal"` and a `stop_details.category` such as `cyber`, `bio`,
`reasoning_extraction`, `frontier_llm`, or `general_harms`. NFR-303 already handles this as an
error, and NFR-307 correctly does **not** retry it — a retry would refuse identically.

The input is a student's own resume and a job description. A resume describing a biosecurity lab
internship, penetration-testing coursework, or security research can plausibly land in `bio` or
`cyber`. For that student the pre-adoption design was a **dead end**: every attempt returned the
same uniform "could not generate, please retry" message, and retrying never worked. The failure
was total and silent — not degraded service, no service.

### What is adopted

Send `betas=["server-side-fallback-2026-07-01"]` with `fallbacks="default"`. A refused request is
routed server-side to another model chosen by refusal category, inside the same API call. The
`"default"` form needs no maintained model list, so there is nothing to keep current.

Three boundaries the team set, all binding:

1. **Inside the deadline.** The fallback spends the same NFR-404 120-second budget. It does not
   get its own allowance and does not extend the total.
2. **One fallback, then stop.** If the fallback also refuses, `LLMError` is raised and NFR-303's
   uniform message is shown. There is no second fallback and no retry — NFR-307 still excludes
   `refusal`.
3. **Confined to one file.** The change lives entirely in `app/llm/client.py` (NFR-301). No
   unit's code changes, and no call site is aware of it.

This is **not** the same mechanism as NFR-402's `LLM_MODEL` switch, which is a manual config
change made for budget reasons. A refusal fallback is per-request and automatic.

### Consequence: NFR-302 is amended

Adopting NFR-309 forces a change to an inherited requirement. **Verified against the SDK source:**

| Method | `output_format` | `betas` | `fallbacks` |
|---|---|---|---|
| `client.messages.parse` | yes | **no** | **no** |
| `client.beta.messages.parse` | yes | **yes** | **yes** |

Checked in `src/anthropic/resources/messages/messages.py` and
`src/anthropic/resources/beta/messages/messages.py`. The non-beta method's parameter list is
`max_tokens`, `messages`, `model`, `cache_control`, `container`, `diagnostics`, `inference_geo`,
`metadata`, `output_config`, `output_format`, `service_tier`, `speed`, `stop_sequences`,
`system`, `thinking`, `tool_choice`, `tools`, `user_profile_id`, `workspace_id`, plus the
`extra_*` escape hatches and `timeout` — **no `betas`, no `fallbacks`**. The team identified this
correctly.

So NFR-309 cannot be implemented through the method NFR-302 mandated. **NFR-302 is amended to
require `client.beta.messages.parse(..., output_format=<PydanticModel>)`.** Everything else about
NFR-302 is unchanged: output is still parsed into a Pydantic model, and free-text parsing, regex
extraction and `json.loads` on free text all remain prohibited.

Documents updated for this: `requirements.md` §6.3 (NFR-302 row), `technical-environment.md` §3
and §9, and `tech-stack-decisions.md`.

**What did not change.** `output_format` on `messages.create()` is still the deprecated form, and
is still not used anywhere. The move is from the stable `parse` to the beta `parse` — not from
`parse` to `create`.

---

## 7. Re-validation of the 40 inherited NFRs

Checked against the Foundation functional design. **No conflicts.** The ones worth noting:

| NFR | Finding |
|---|---|
| NFR-301 | Holds. `app/llm/client.py` is the only module importing `anthropic`; NFR-308's `max_retries=0` and NFR-404's deadline are both set there. |
| NFR-302 | **Amended** (§6). Adopting NFR-309 requires `client.beta.messages.parse`, because `betas` and `fallbacks` do not exist on `client.messages.parse` — verified against the SDK source. Schema-validated parsing is unchanged; the deprecated `output_format` on `messages.create()` remains unused. `technical-environment.md` §3 and §9 were updated. |
| NFR-303 | Holds and is now fully specified: `refusal`, `max_tokens`, timeout and exhausted-retry all raise `LLMError` → 502 → one uniform message. |
| NFR-304 | Holds. Every new path fails closed: deadline exceeded, retry budget exhausted, and refusal all raise rather than return partial data. |
| NFR-306 | Holds, and is now stated per call for all six units (Constraint 1). |
| NFR-401 | Holds, with margin that is no longer hypothetical: worst case per call is 120s; 6 to 8 calls is 12 to 16 minutes **if every call hits its ceiling**. Typical calls complete far below it. The team's own plan — timing every flow against the real API before Build and Test, then lowering effort or switching `LLM_MODEL` — is the measurement this estimate needs, and is recorded as the mitigation. |
| NFR-403 | Holds. The only external call remains the Anthropic API. NFR-309's fallback is routed **server-side**, inside the same request, so it adds no second external endpoint — this is why it survives NFR-403 where a client-side fallback to another vendor would not. |
| NFR-502 | Holds. `app/llm/client.py` sits outside the 80% floor's named directories (`app/services`, `app/verification`), so NFR-307's retry branches need tests for their own sake — named as properties in §8. |

---

## 8. Testable Properties (PBT-01, PBT-03)

| ID | Property |
|---|---|
| P-NFR-1 | For any sequence of transient failures, `structured()` makes **at most two** attempts (NFR-307) |
| P-NFR-2 | For any `refusal` or `max_tokens` outcome, exactly **one** attempt is made — never a client-side retry. The NFR-309 fallback is server-side and is not an attempt by this client |
| P-NFR-3 | For any timeout, exactly **one** attempt is made (NFR-307.1 — the subclass trap) |
| P-NFR-4 | For any failure sequence, total elapsed time never exceeds 120 seconds (NFR-404) |
| P-NFR-5 | A retry is attempted only when the remaining deadline exceeds the expected attempt duration |
| P-NFR-6 | Every terminal failure path raises `LLMError` and returns nothing partial (NFR-303, NFR-304) |
| P-NFR-7 | For any flow with N items, exactly **one** LLM call is made, for all N (NFR-405) |
| P-NFR-8 | Every call passes `max_tokens` equal to the single named constant (NFR-406) |
| P-NFR-9 | Every call sets `output_config.effort` explicitly, per Constraint 1's table |
| P-NFR-10 | No export path opens a file handle outside `BytesIO` (Constraint 3) |
| P-NFR-11 | Every call passes `betas=["server-side-fallback-2026-07-01"]` and `fallbacks="default"` (NFR-309) |
| P-NFR-12 | A refusal surviving the fallback raises `LLMError`, with no second fallback and no retry (NFR-309 boundary 2) |

P-NFR-3 is the one that would otherwise be missed. It is also the cheapest to get wrong: a
predicate written as "retry on connection errors" passes code review, passes every test that does
not simulate a timeout, and silently turns a 120-second ceiling into a 360-second one in
production.

### Required example tests

1. A 429 is retried once, then succeeds — two attempts, one result
2. A 429 that repeats raises `LLMError` after exactly two attempts
3. `stop_reason == "refusal"` raises immediately — **one** attempt
4. `stop_reason == "max_tokens"` raises immediately — **one** attempt
5. `APITimeoutError` raises immediately — **one** attempt, asserting it is not caught by the
   `APIConnectionError` clause
6. A 429 arriving with under 3 seconds of deadline left is **not** retried
7. The client is constructed with `max_retries=0`
8. Every request carries `betas=["server-side-fallback-2026-07-01"]` and `fallbacks="default"`
   (NFR-309) — asserted on the call arguments, not on a live response
9. A response that still carries `stop_reason == "refusal"` after the fallback raises `LLMError`
   with NFR-303's uniform message — one attempt, no second fallback
10. The call is made through `client.beta.messages.parse`, not `client.messages.parse` (NFR-302
    as amended) — the non-beta method would raise `TypeError` on `betas`, so this test also
    guards against a future "simplification" back to it
