# Domain Entities — Unit 2: JD & Matching

Unit 2 introduces **no new stored entity**. Every entity it uses already exists in
`app/models/matching.py`, built by Foundation. What it needs is **three field additions and one
response field**, listed first because they require the team's approval.

---

## 1. Changes to Foundation models (APPROVAL REQUIRED)

These are the same shape as the `entries` / `grouping_failed` change the team approved at the
Unit 5 code-plan review: a field the single read model must carry, found by reading the built
code against the new decisions.

### F1 — `SessionStateResponse.questions` is missing

`SessionState.questions: list[FollowUpQuestion]` exists and is populated, but `to_response()`
does not return it and `SessionStateResponse` has no such field. Decision 3 requires it
explicitly, "so a reload keeps them".

```python
# app/models/api.py — SessionStateResponse
questions: list[FollowUpQuestion] = Field(default_factory=list)
```

Without this the step 6 screen loses every question on reload, because the shell's only read
path is `GET /api/sessions/{sid}`. This is the identical defect class as Unit 5's `entries`:
a field on the session but not on the response is a field lost on refresh.

### F2 — `FollowUpQuestion` cannot record "no" or "skipped"

Decision 4 puts both on the question. The model currently holds `id`, `requirement`, `question`
and nothing else.

```python
QuestionState = Literal["unanswered", "answered", "no", "skipped"]

class FollowUpQuestion(BaseModel):
    id: str
    requirement: str
    question: str
    state: QuestionState = "unanswered"      # NEW
    fact_id: str | None = None               # NEW
```

- `state` is a closed set, not a pair of booleans. `answered` and `no` and `skipped` are
  mutually exclusive, and two booleans would admit the impossible combination.
- `fact_id` is the **audit link from a question to the fact it produced**, and nothing more.
  **It is not what step 5 reads.** Under correction 1 the checklist's "You confirmed" comes from
  `ConfirmedFact.requirement`, because the questions are cleared on a new JD, a requirement edit
  or a successful re-run while the facts survive — a confirmation sourced from the question
  would disappear exactly when the user most needs it. `fact_id` earns its place by making MI-6
  checkable on the question alone.
- **Invariant**: `state == "answered"` iff `fact_id is not None` (MI-6). Enforced by a
  `model_validator`, so an inconsistent pair cannot be constructed — the same technique
  `RequirementMatch` already uses for FR-223.

The default `"unanswered"` means existing construction sites keep working; `questions` is
currently never populated by any built code, so nothing is migrated.

### F3 — `ConfirmedFact` has no requirement link

Decision 4: a fact is "linked to its requirement".

```python
class ConfirmedFact(BaseModel):
    id: str
    question: str
    answer: str
    requirement: str | None = None           # NEW
```

**Optional, and that is deliberate.** `create_confirmed_fact()` is shared with Unit 3, where
FR-330 creates a fact from a flagged *suggestion* — there is no requirement in that flow. A
required field would force Unit 3 to invent one. `None` means "not raised from a requirement".

**Linked by text, not by index.** `RequirementMatch.requirement` and
`FollowUpQuestion.requirement` are both `str` in Foundation's own models, so the chain is
already text-keyed. An index would be worse here than elsewhere: facts outlive the requirement
list (decision 6), so a stored index could later point at a different requirement, or at
nothing. A text snapshot records what the user was actually asked about and never needs to
resolve.

**This field carries two jobs under the corrections**, which is why it is load-bearing rather
than decorative:

1. **Correction 1** — step 5's "You confirmed" is looked up by `fact.requirement == match.requirement`,
   because the question that produced the fact may be long gone.
2. **Correction 2** — `already_confirmed(r)` is `any(f.requirement == r for f in session.facts)`,
   which is what stops the same question being asked after every re-run.

Both break silently if the text is not an exact snapshot, and **correction 5's duplicate ban
(R8) is what keeps the lookup unambiguous** — two identical requirements would make
`confirmation_for()` return a fact for the wrong row.

`create_confirmed_fact()` gains a keyword-only `requirement: str | None = None` parameter,
defaulting so Unit 3's existing call site is unaffected.

### F4 — `drop_unsupported_matches()` is DELETED

Not a model change. Resolved in favour of decision 2 and **the function and its five tests are
now deleted** on the team's instruction (`business-rules.md` §5). `find_invalid_evidence()` and
`verify_match_evidence()` remain and are both used.

### F5 — two new `UntrustedTag` values (correction 7)

`wrap_untrusted()` has no tag for requirements or confirmed facts, so correction 7 cannot be
satisfied without extending the set:

```python
UntrustedTag = Literal[
    "resume", "job_description",  # "writing_sample" removed 2026-12-16 (FR-603 cut)
    "requirements",      # NEW
    "confirmed_facts",   # NEW
]
SIZE_LIMITS = {..., "requirements": 8_000, "confirmed_facts": 25_000}
```

Reasoning in `business-logic-model.md` §6.1 — in short, a requirement is JD text that made a
round trip through the model and the user, and treating it as trusted on the way back is how a
prompt injection launders itself. **No tag for contact details**, unchanged: that absence is
what makes NFR-106 structural.

---

## 2. Entities used unchanged

| Entity | Role in this unit |
|---|---|
| `RequirementMatch` | one per requirement; its `model_validator` already enforces FR-223, which is why M4 must normalise **before** a model instance is built |
| `ResumeItem` | evidence source. `id` and `kind` are read; nothing is written |
| `ContactInfo` | **never touched, never sent to a prompt** (NFR-106) |
| `StaleFlags` | `matches` is this unit's flag; `suggestions` and `cover_letter` are marked by it |

`session.requirements` stays `list[str]`. No requirement entity is introduced: text is the key
(§1 F3), order is the emphasis signal (MI-7), and an ID would add a second identity to keep
consistent with no reader for it.

---

## 3. Transport-only models (not stored)

These exist to be filled by the model or the browser and are converted immediately.

### `ProposedRequirements` — what the extraction call returns

```python
class ProposedRequirements(BaseModel):
    requirements: list[str]
```

### `ProposedMatch` / `ProposedMatches` — what the matching call returns

```python
class ProposedMatch(BaseModel):
    requirement_number: int                  # 1-based, into session.requirements
    status: MatchStatus
    evidence_ids: list[str] = Field(default_factory=list)

class ProposedMatches(BaseModel):
    matches: list[ProposedMatch]
```

**There is no requirement text field, anywhere in this schema.** The model names a number; the
text is read from `session.requirements`. So the model cannot restate, paraphrase, shorten or
invent a requirement — the checklist always shows what the user approved at step 4. This is the
same structural guarantee as Unit 5's `ProposedItem`, which likewise has no text field, and it
is the reason M1 only needs to range-check an integer.

`ProposedMatch` also deliberately carries **no validator**. It must be able to hold
`found` + `[]` so that M4 can see and normalise it; validating here would raise on exactly the
input the checks exist to repair.

### `ProposedQuestions` — what the question call returns

```python
class ProposedQuestion(BaseModel):
    requirement_number: int
    question: str

class ProposedQuestions(BaseModel):
    questions: list[ProposedQuestion]
```

Same rule: a number, not the requirement text.

### `JDInput`, `RequirementEdit`, `AnswerInput` — what the browser sends

```python
class JDInput(BaseModel):
    text: str

class RequirementEdit(BaseModel):            # ALREADY EXISTS, unchanged
    op: Literal["add", "edit", "delete"]
    index: int | None = None
    text: str | None = None

class AnswerInput(BaseModel):                # NEW
    outcome: Literal["answer", "no", "skip"]
    answer: str | None = Field(default=None, max_length=1_000)   # A6, SECURITY-05
```

`RequirementEdit.text` likewise gains `max_length=300` (R7). Both caps are declared on the model
**and** checked in the service: the model stops an oversized payload at the edge with a 422, and
the service's own check is what survives if a future caller builds the model directly.

`RequirementEdit` needs a `_shape_matches_op` validator (R1–R3), matching the one
`ResumeItemEdit` already carries. `AnswerInput` needs the mirror of it: `answer` required for
`outcome == "answer"` and forbidden otherwise (A3, A5).

---

## 4. ID allocation

| Prefix | Entity | Allocated by |
|---|---|---|
| `q` | `FollowUpQuestion` | `session.next_id("q")` → `q1`, `q2`, … |
| `fact` | `ConfirmedFact` | `create_confirmed_fact()`, unchanged |

Requirements and matches get **no IDs**: a requirement is identified by its position in
`session.requirements` during a single matching run, and by its text thereafter.

Question IDs are **retired** when a new JD or a requirement edit clears them (MI-9), so an
answer posted from a stale tab is rejected by A1 rather than silently accepted against a
question that no longer exists.
