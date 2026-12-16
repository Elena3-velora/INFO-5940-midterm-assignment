# Business Logic Model: Unit 1 — Foundation

**Stage**: CONSTRUCTION — Functional Design (Part 2)
**Unit**: Unit 1 — Foundation (build position 1 of 6)
**Owner**: Linghui Zhou
**Date**: 2026-12-16

Covers the session lifecycle, the staleness state machine, the LLM call flow, and the three
`services/shared.py` algorithms. Deterministic rules live in `business-rules.md`; entity shapes
live in `domain-entities.md`.

---

## 1. `SessionState`

```python
@dataclass
class SessionState:
    session_id: str
    created_at: datetime
    last_touched: datetime
    current_step: int = 1

    contact: ContactInfo = field(default_factory=ContactInfo)
    resume_items: list[ResumeItem] = field(default_factory=list)
    retired_ids: set[str] = field(default_factory=set)
    jd_text: str | None = None
    requirements: list[str] = field(default_factory=list)
    matches: list[RequirementMatch] = field(default_factory=list)
    facts: list[ConfirmedFact] = field(default_factory=list)
    suggestions: list[Suggestion] = field(default_factory=list)
    withheld_suggestion_count: int = 0
    cover_letter_body: str | None = None
    style: StyleChoice | None = None
    writing_sample: str | None = None

    _generated: set[str] = field(default_factory=set)   # "matches" | "suggestions" | "cover_letter"
    _stale: set[str] = field(default_factory=set)
    _counters: dict[str, int] = field(default_factory=dict)
```

`SessionState` is a plain dataclass, not a Pydantic model: it is never serialized directly
(`SessionStateResponse` is the wire shape) and it holds private bookkeeping that must not leak
into any response body.

`_generated` is what makes FR-903.2 work. Without it, "is this result stale?" and "does this
result exist?" are the same question, and a user who never generated a cover letter would be
blocked from exporting one they never asked for.

---

### `grouping_failed` — added 2026-12-16 (team's approval, Unit 5 code-plan review)

`SessionState.grouping_failed: bool = False`. Set by Unit 5 when the FR-120 fallback fires,
cleared on every successful parse. **Stored rather than derived**: "every item is in section
`other`" is also exactly what a genuinely unstructured resume looks like, so deriving the flag
would show a failure notice to a user whose parse succeeded.

Returned by `to_response()`, so a reload restores it. Not a staleness flag and not in
`StaleFlags` — it describes how the current items were produced, not whether they are current.

---

## 2. Session lifecycle (Question 8 = A, lazy expiry)

```
create()                       -> new SessionState, last_touched = clock.now()
get(sid)  [session missing]    -> raise SessionNotFound        -> 404
get(sid)  [now - last_touched > 2h] -> evict, raise SessionNotFound -> 404
get(sid)  [otherwise]          -> last_touched = clock.now(), return state
expire_inactive()              -> sweep the dict, evict every lapsed session
```

`expire_inactive()` is called at the start of every `create()` and every `get()`. There is **no
background task**.

### `set_current_step()` — added 2026-12-16 (FR-905)

`current_step` was declared on `SessionState` and returned by `GET`, but **nothing ever wrote
it**. The field would have stayed at 1 for the whole session, so a reload on step 7 returned the
user to step 1 with their data intact but their position lost. The team caught this reading the
code plan against the design.

```python
def set_current_step(self, step: int) -> None:
    if not 1 <= step <= 9:                 # FR-902 — nine steps
        raise InvalidInputError(...)
    self.current_step = step
    # deliberately NOT mark_dependents_stale(): navigation is not a content change
```

**The omission of staleness marking is the requirement, not an oversight** (FR-905). Routing
navigation through `mark_dependents_stale()` would invalidate matches, suggestions and the cover
letter every time the user pressed Back — precisely inverting FR-903, which exists to catch
*content* changes. A test asserts that `set_current_step()` leaves every flag untouched.

```python
class SessionStore:
    def __init__(self, clock: Callable[[], datetime] = _utcnow) -> None: ...
```

The clock is injected, which is the whole reason this design is testable: the 2-hour rule
(FR-103) can be property-tested against generated timelines without sleeping or patching time
globally.

**Every successful `get()` refreshes the timer** (team's instruction). The inactivity window
therefore measures time since the last API call, not since session creation.

**The frontend must not poll.** This is a rule, not a preference, and it is stated again in
`frontend-components.md` §6. A background poll would refresh `last_touched` forever and silently
delete FR-103: sessions would never expire while a tab stayed open, which is a privacy
regression (NFR-101) with no visible symptom. The wizard reads session state on mount and after
each mutation, and at no other time.

### Why not a background sweeper

With a single local user (NFR-201, NFR-105) a handful of lapsed sessions costs nothing, and a
FastAPI startup task would add an event-loop concern to every test in the suite. Memory is
reclaimed on the next request either way.

---

## 3. Staleness state machine (Questions 6 and 7)

### Flags

Three flags — `matches`, `suggestions`, `cover_letter` — each in one of three states:

| State | Meaning |
|---|---|
| **absent** | The result has never been generated. Not in `_generated`. |
| **fresh** | Generated and current. In `_generated`, not in `_stale`. |
| **stale** | Generated, then an input it depends on changed. In both. |

### Transitions

| Event | Effect |
|---|---|
| Result generated | Add to `_generated`; discard from `_stale` |
| `mark_dependents_stale(changed="resume")` | Mark `matches`, `suggestions`, `cover_letter` — **each only if in `_generated`** |
| `mark_dependents_stale(changed="requirements")` | Same three, same condition |
| `mark_dependents_stale(changed="suggestion_decision")` | Mark **`cover_letter` only** |
| `mark_dependents_stale(changed="confirmed_fact")` | Mark **`cover_letter` only** |
| `clear_stale(flag)` | Discard `flag` from `_stale` |

```python
def mark_dependents_stale(self, *, changed: str) -> None:
    targets = (
        {"cover_letter"}
        if changed in ("suggestion_decision", "confirmed_fact")
        else {"matches", "suggestions", "cover_letter"}
    )
    self._stale |= (targets & self._generated)      # FR-903.2
```

The `& self._generated` intersection is the entire implementation of FR-903.2, and it lives in
exactly one line in exactly one method. That was the reason for preferring Q6 option A over
option B, which would have split the existence test across two methods.

### Why `suggestion_decision` and `confirmed_fact` mark only the cover letter

The team's reason, verbatim: *"so the letter never contains text the user has since rejected."*

A cover letter is drafted from final resume content (FR-701), which depends on each suggestion's
accept/reject/edit status (FR-412). Flip a decision after the letter exists and the letter may
quote a line the user has since rejected. Matching and the suggestion list are **not** affected:
a decision changes no match, and the suggestions themselves are still the same suggestions.

Adding a confirmed fact is additive rather than invalidating, but it has the same consequence
for the letter — FR-333 makes a new fact available as cover-letter source material, so a letter
drafted before it exists was drafted from a smaller source set.

### Regeneration order (Question 7 = A)

```python
def require_fresh(self, *flags: str) -> None:
    stale = [f for f in flags if f in self._stale]
    if stale:
        raise StaleResultError(f"Regenerate {', '.join(stale)} first")
```

| Caller | Guard |
|---|---|
| `generate_suggestions()` | `require_fresh("matches")` |
| `draft_cover_letter()` | `require_fresh("matches", "suggestions")` |

The cover-letter guard is the team's extension: *"Also block cover letter generation while
suggestions are stale."*

Without these guards, regenerating suggestions against stale matches would produce a
fresh-looking result built on out-of-date input — the staleness flag would be cleared and
nothing would show that the matches underneath were wrong. Relying on the wizard's linear step
order instead (option B) would make a truthfulness-relevant invariant depend on UI flow, and
FR-903 explicitly contemplates the user jumping backwards.

`clear_stale()` stays a plain setter rather than cascading (option C): the flags were already
set by `mark_dependents_stale`, so cascading again on clear would double-mark and make the
machine harder to property-test.

### Export blocking

```python
def export_block_reasons(self) -> list[str]:
    reasons = [f"{f} is out of date" for f in sorted(self._stale)]
    if not self.contact.name.strip():
        reasons.append("your name is required before export")
    return reasons
```

Two independent blocks, from two different requirements:

| Block | Source | Lifts when |
|---|---|---|
| A dependent result is stale | FR-904 | That result is regenerated |
| `contact.name` is empty | FR-133 | The user fills in their name |

Not a block: **pending suggestions**. FR-808 requires an informational notice only, and FR-412
exports a pending line with its original text. Conflating the two would stop a user who simply
chose not to review every suggestion.

---

## 4. LLM call flow

```
caller  ->  prompts/<slice>.py builds system + user strings
        ->  wrap_untrusted() wraps each untrusted block in its own XML tag  (NFR-206)
        ->  LLMClient.structured(system=, user=, schema=, effort=)
        ->  anthropic AsyncAnthropic.beta.messages.parse(...)                (the only import)
              with betas=["server-side-fallback-2026-07-01"], fallbacks="default"
              a refusal is re-run server-side on a fallback model  (NFR-309)
        ->  stop_reason in ("refusal", "max_tokens") or parsed_output None?
              yes -> raise LLMError  -> 502 + the uniform NFR-303 message
              no  -> return parsed_output
```

### Rules

| # | Rule | Source |
|---|---|---|
| L-1 | `app/llm/client.py` is the only module importing `anthropic` | NFR-301 |
| L-2 | Every output is parsed into a Pydantic model; no free-text parsing | tech-env §3 |
| L-3 | `effort="medium"` for extraction and matching, `"high"` for rewriting and cover letters | NFR-306 |
| L-4 | Resume, JD, and writing-sample text are wrapped by `wrap_untrusted()`, never interpolated raw | NFR-206 |
| L-5 | **`ContactInfo` is never an argument to anything in `app/llm/`** | NFR-106 |
| L-6 | `LLMError` carries no provider detail into the response body | NFR-209 |

L-3 is one of the three Cross-Unit NFR Constraints from `execution-plan.md`: because NFR
Requirements and NFR Design now run once inside this unit, the per-call effort table has to be
stated here for all six units, not discovered per unit.

### `app/llm/prompts/` (Question 11 = A)

Foundation creates the package and one empty module per slice:

```
app/llm/prompts/
  __init__.py          # wrap_untrusted() — Foundation-owned, the ONLY sanctioned wrapper
  matching.py          # Unit 2
  suggestions.py       # Unit 3
  cover_letter.py      # Unit 4
  resume.py            # Unit 5
```

Each slice owner edits only their own module, which satisfies `unit-of-work.md`'s rule that no
two developers edit the same file. `wrap_untrusted()` stays Foundation-owned so the NFR-206 rule
is enforced in one place rather than re-implemented five times — and so a reviewer can verify it
by reading one function.

### `FakeLLMClient` (Question 10 = A)

```python
class FakeLLMClient(LLMClient):
    def register(self, schema: type[BaseModel], result: BaseModel | LLMError) -> None:
        """Queues `result` for the next structured() call with this schema."""

    def calls(self) -> list[FakeCall]:
        """Every (system, user, schema, effort) received — lets a test assert what was sent."""
```

| Behaviour | Rule |
|---|---|
| Registration is **by schema type**; two registrations for one schema queue in order | Q10 = A |
| Registering an `LLMError` makes `structured()` **raise** it, not return it | Team addition |
| No registration for the requested schema raises a clear error naming the schema | Team addition |

The fail-loud default matters more than it looks: returning `None` for an unregistered schema
would let a test that never exercised the call it believed it was testing still pass green.

`calls()` is what makes property P-CI-1 in `domain-entities.md` testable — a test can run a whole
flow and assert that no contact detail appears in any prompt actually sent.

---

## 5. `services/shared.py`

### `extract_contact_block(raw_text) -> tuple[ContactInfo, str]` (FR-132)

Runs on raw resume text **before any LLM call**, and returns the contact record plus the text
remaining after the contact block is removed.

**CORRECTED 2026-12-16 (code review).** The algorithm below replaces a line-level scan that
deleted resume content. The failures and the corrections are recorded in §5.1; the governing
rule is now stated as an invariant rather than left implicit.

> **Invariant EC-1 — nothing is removed that was not identified as a contact field.**
> Removal operates on *segments that matched a field*, never on whole lines and never on text
> that merely sat near a match. A field the scan misses costs the user one typed box (FR-133);
> a line the scan eats costs them resume content they cannot see is gone.

```
1. WINDOW. Walk lines from the top. Stop at whichever comes first:
     - the first SECTION HEADING (definition below), or
     - 10 non-empty lines.
   A section heading bounds the contact block by content, which is what actually
   ends it. The 10-line cap is only a backstop for a resume with no headings.

2. SEGMENTS. Split each window line on contact separators: | • · ∙ ▪ ● ◦ ¦ ‖,
   a tab, or a run of 3+ spaces. A header line carries several fields side by
   side; a whole-line scan can match at most one of them.
   " - " is deliberately NOT a separator: a hyphen is part of phone numbers and
   of hyphenated place names.

3. FIELDS. Test EVERY segment and record EVERY hit — not the first hit per line:
     email    one @, a dot after it, no spaces
     url      http(s)://… or a bare linkedin.com / github.com path
     phone    7-15 digits allowing + ( ) - . and spaces, and MAY START ON A
              BRACKET OR A + (corrected 2026-12-16: the pattern required a digit
              first, so "(607) 555-0199" was stored as "607) 555-0199"),
              REJECTED when the whole segment is a year or a year range:
                ^(19|20)\d\d$  or  ^(19|20)\d\d\s*[-–—]|to\s*((19|20)\d\d|present|current)$
              and never tested inside a segment that is already a url
     location ^Town, ST$ (2-letter code, optional 5-digit ZIP) or ^Town, Country$
              where Country is in a closed list; no other digits allowed
     name     the first unconsumed segment of the first window line that has one,
              within the first 3 window lines, if it is 1-5 words, has no digit,
              is not a heading word, and every word is capitalised

4. CONSUME. Mark only the SEGMENTS that yielded a field.

5. REBUILD. Re-join each line from its UNCONSUMED segments.
     - all segments consumed  -> the line is removed
     - some segments left     -> the line stays, carrying the leftover text
   Return ContactInfo(...) and the rebuilt text.

SECTION HEADING: a line whose letters-only lowercase form is in the heading
vocabulary (education, experience, work/professional experience, employment,
skills, technical skills, projects, leadership, activities, awards, honors,
certifications, publications, summary, objective, profile, interests, volunteer,
research, coursework, relevant coursework, additional, languages, references),
OR — from the SECOND non-empty line onward only — an all-capitals line of at
most 4 words with no digits. The first non-empty line is exempt from the
all-capitals test because a name set in capitals is the commonest resume
header there is.
```

**Deterministic by requirement, not by preference.** The team's instruction: *"Code must extract
the contact block before any resume text is sent to the LLM."* An LLM-based extractor would
require sending the contact block to the model, which is exactly what NFR-106 forbids. Order of
operations is the enforcement mechanism.

The heuristic will still sometimes miss — a two-column header, a credential suffix, a name on a
line below the email. That is designed for: FR-133 puts every field in an editable panel,
pre-filled where extraction succeeded and empty where it failed. What is no longer tolerated is
the other direction. Under EC-1 a miss leaves the text in the resume, where the user can see it.

### 5.1 What the corrected algorithm fixes

Both headers below are real failures the team found by running the code, and both are now
regression tests (`test_contact_extraction.py`).

**Header A — `Ithaca, NY | alex@example.com | (607) 555-0123 | linkedin.com/in/alexchen`**

| Old behaviour | Cause | Now |
|---|---|---|
| `phone = "2021 - 2025"`, that line deleted | The phone test skipped any line containing a URL, so the real phone was never seen; the scan ran on down the resume and the next 7+ digit run was a date range | Segment-level scan finds the phone in its own segment; the year-range rule rejects `2021 - 2025` outright; the window stops at `EDUCATION` before reaching it |
| `location = "Analyst Intern, Example Co"`, that line deleted | `^Town, ST$` was matched against the whole line, which the header failed and a job title passed | `Ithaca, NY` matches as a segment; the closed country list and the no-digits rule exclude `Example Co` |

**Header B — `Alex Chen | alex@example.com | (607) 555-0123`**

| Old behaviour | Cause | Now |
|---|---|---|
| `name = "EDUCATION"`, that line deleted | The name was "the first line with no contact field and no digits". The header line had digits, so it was skipped, and the first clean line left was the section heading | The name is the first *unconsumed segment* of that same line — `Alex Chen` — and `EDUCATION` is excluded twice over: it is a heading word and it ends the window |

**Open item — CLOSED 2026-12-16** (team's decision, Unit 1 code review). `execution-plan.md`
described Unit 5's parsing as an LLM call while `component-methods.md` declared
`parse_resume(content, source)` with no `llm` parameter. The execution plan was right: parsing
**is** an LLM call, and the signature was the stale side. `component-methods.md` now declares
`parse_resume(session, text, *, llm)` plus a deterministic `extract_text()` that precedes it.

Nothing in Foundation changes. `extract_contact_block()` was always deterministic and always ran
before parsing, so NFR-106 held either way — which is why this was recorded rather than treated as
blocking. The team's three verification rules for the LLM's grouping (text copied verbatim, no
line lost, unplaceable lines kept under "other") are Unit 5's to implement.

### `create_confirmed_fact(session, question, answer) -> ConfirmedFact` (FR-320, FR-330)

```
1. fact = ConfirmedFact(id=next("fact"), question=question, answer=answer)   # verbatim
2. session.facts.append(fact)
3. session.mark_dependents_stale(changed="confirmed_fact")    # NEW — FR-903.1
4. return fact
```

Step 3 is new as of 2026-12-16. `answer` is stored **verbatim**, in the user's own words: it
becomes a verification source, and normalizing it would mean verifying suggestions against text
the user never wrote.

### `build_final_resume_content(session) -> list[ResumeItem]` (FR-412, FR-701, FR-805)

```
for item in session.resume_items:                 # original parsed order
    if item.kind == "heading":        -> emit unchanged
    s = latest suggestion with original_id == item.id
    if s is None                      -> emit original text          (FR-412)
    elif s.status in ("accepted", "edited") -> emit s.proposed_text
    else  # rejected or pending       -> emit original text          (FR-412)
```

Iteration follows the **original parsed order**. There is no accepted bullet order to honour —
bullet reordering was cut on 2026-12-16, and the stale phrase "in accepted bullet order" has been
corrected in `component-methods.md`.

### `get_style_context(session) -> tuple[StyleChoice, str | None]` (FR-601–604)

Returns `(style, writing_sample)`, with the sample returned **only** when
`style == keep_my_voice` — the other two styles have no use for it, and not returning it keeps a
third piece of personal text out of prompts that do not need it.

---

## 6. Error handling (Question 12 = A, corrected)

```python
class StorywellError(Exception):
    code: str
    http_status: int
    public_message: str

class SessionNotFound(StorywellError):    # SESSION_NOT_FOUND   404
class LLMError(StorywellError):           # LLM_UNAVAILABLE     502
class InvalidInputError(StorywellError):  # INVALID_INPUT       422
class StaleResultError(StorywellError):   # STALE_RESULT        409
class SessionBusyError(StorywellError):   # SESSION_BUSY        409   (added 2026-12-16)
```

`SessionBusyError` was added at **NFR Design** (Q2 = A), not here. It is raised by the per-session
mutation lock when a second concurrent mutation arrives for the same session. It shares 409 with
`StaleResultError` and is deliberately a **separate code**, because the two need different user
advice: `STALE_RESULT` means *do something else first*, `SESSION_BUSY` means *wait*. See
`nfr-design/nfr-design-patterns.md` §4.

| Correction | Detail |
|---|---|
| **502, not 503** | The plan's option A said 503. `services.md` and `technical-environment.md` §9's reference endpoint both already say 502. The team's correction stands. |
| **`InvalidInputError`, not `ValidationError`** | Avoids any confusion with `pydantic.ValidationError`, which is a different thing raised in a different layer. |
| **FastAPI's own errors use the same envelope** | `RequestValidationError` is remapped by an exception handler to `{"error": {"code": "INVALID_INPUT", "message": ...}}`. FastAPI's default `{"detail": [...]}` body both breaks the contract and echoes internal field paths, which NFR-209 forbids. |

Slices add their own `SCREAMING_SNAKE` codes (`UPLOAD_REJECTED`, `INVALID_SOURCE_IDS`, …) by
subclassing. The global handler maps any `StorywellError` to the envelope; anything else becomes
a generic 500 with no detail.

**`LLMError`'s message is fixed in one place** — "We could not generate that. Please retry." —
which is what makes US-FOUNDATION-04's "identical regardless of which step triggered it"
guarantee hold by construction rather than by five developers each remembering to phrase it the
same way.

---

## 7. API surface owned by Foundation

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/sessions` | Create a session (FR-101) |
| **GET** | **`/api/sessions/{sid}`** | **NEW (Q9)** — full session state + stale flags + block reasons |
| **PUT** | **`/api/sessions/{sid}/step`** | **NEW (FR-905)** — persist the wizard position. Added to this table 2026-12-16: the route was specified in §2, built, and tested, but never listed here |

Three routes, all implemented in Unit 1.

**TRANSFERRED OUT 2026-12-16** (team's decision, Unit 5 Functional Design review). Two routes this
table declared were **never implemented in Unit 1 and were not recorded as gaps**. Both are now
owned by the unit whose screen actually calls them. Foundation keeps the models and services they
use, unchanged.

| Method | Path | Now owned by | Why |
|---|---|---|---|
| PATCH | `/api/sessions/{sid}/contact` | **Unit 5 — Resume Pipeline** (`app/api/resume.py`) | Only the step 2 review screen uses it (FR-133). Uses Foundation's `ContactInfo` unchanged |
| POST | `/api/sessions/{sid}/facts` | **Unit 2 — JD & Matching** (`app/api/facts.py`) | `unit-of-work.md` §Unit 2 already lists `app/api/facts.py` as a Unit 2 responsibility, shared with Unit 3 per FR-330. Calls Foundation's `services/shared.py::create_confirmed_fact()` unchanged |

This table was the only document placing either route in Foundation. `api/facts.py` was already
assigned to Unit 2 in `unit-of-work.md`, `components.md` (twice), `application-design.md` and
`component-dependency.md` — so for facts this row was simply wrong, not a change of plan.

`GET /api/sessions/{sid}` is an addition to `technical-environment.md` §5's sketch, which §5
explicitly permits ("Application Design may refine"). The sketch contained no read route at all,
so back navigation with prior inputs preserved (US-FOUNDATION-01 AC2) had no data source.

Unknown or mismatched `sid` returns **404** on every route, including the new ones (NFR-203), so
the API never confirms whether a session ID exists.

---

## 8. Testable Properties (PBT-01)

### Session lifecycle

| ID | Property |
|---|---|
| P-SL-1 | For any timeline, a `get()` more than 2h after the previous touch raises `SessionNotFound` (FR-103) |
| P-SL-2 | For any timeline of gaps each under 2h, the session survives arbitrarily long (refresh-on-get) |
| P-SL-3 | `get()` on an evicted session raises, never returns a partially cleared state |
| P-SL-4 | Session IDs from repeated `create()` are unique |

### Staleness machine

| ID | Property |
|---|---|
| P-ST-1 | For any event sequence, a flag is in `_stale` only if it is in `_generated` (FR-903.2) |
| P-ST-2 | For any sequence, `"resume"` or `"requirements"` leaves no generated result fresh |
| P-ST-3 | For any sequence, `"suggestion_decision"` and `"confirmed_fact"` never mark `matches` or `suggestions` (FR-903.1) |
| P-ST-4 | `export_block_reasons()` is empty **iff** `_stale` is empty and `contact.name` is non-blank |
| P-ST-5 | For any sequence, generating suggestions while `matches` is stale raises (Q7) |
| P-ST-6 | For any sequence, drafting a cover letter while `matches` or `suggestions` is stale raises |
| P-ST-7 | A pending suggestion never appears in `export_block_reasons()` (FR-808) |

### Shared services

| ID | Property |
|---|---|
| P-SH-1 | `extract_contact_block` output text contains none of the lines it consumed |
| P-SH-2 | For any resume text, `len(remaining) <= len(raw)` and no non-consumed line is lost |
| P-SH-3 | `build_final_resume_content` returns exactly one entry per live `ResumeItem`, in input order |
| P-SH-4 | A rejected or pending suggestion's item emits its **original** text (FR-412) |
| P-SH-5 | `get_style_context` returns a non-`None` sample only when `style == keep_my_voice` |
| P-SH-6 | `create_confirmed_fact` stores `answer` byte-identically |

### LLM client

| ID | Property |
|---|---|
| P-LL-1 | For any `stop_reason` in `{refusal, max_tokens}`, `structured()` raises `LLMError` |
| P-LL-2 | Every `LLMError` surfaces the same message regardless of call site (US-FOUNDATION-04) |
| P-LL-3 | For any untrusted text, the prompt contains it only inside its own XML tag (NFR-206) |
| P-LL-4 | No prompt string ever contains a `ContactInfo` field value (NFR-106) |
