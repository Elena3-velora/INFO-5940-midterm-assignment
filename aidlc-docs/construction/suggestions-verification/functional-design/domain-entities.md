# Domain Entities — Unit 3: Suggestions & Verification

Changes to Foundation and Unit 2 models, each tied to a decision or finding. Everything else is
used as built. `StyleChoice` was removed at the start of this stage (FR-601 to FR-604 cut).

---

## 1. `Suggestion` gains `group` (decision 3, F4)

```python
SuggestionGroup = Literal["jd", "wording"]

class Suggestion(BaseModel):
    id: str                      # "sug1", "sug2", ... never reused
    original_id: str             # a live bullet; never a heading (SI-2)
    original_text: str
    proposed_text: str           # NEW validator: non-empty after strip (SG-6)
    source_ids: list[str]        # always contains original_id (SI-3)
    rationale: str               # the model's reason, at most 300 characters
    group: SuggestionGroup       # NEW, REQUIRED, set by code (FR-411)
    status: SuggestionStatus = "pending"
    flags: list[str] = []
```

`group` has **no default**. A default would let a caller forget it and every suggestion would
quietly land in one group. Existing tests and the Hypothesis generator (PBT-07) are updated to
pass it.

Flags now take three forms that the UI renders: `unsupported_number:<n>`,
`verb_inflation:<verb>`, `unsupported_term:<term>` (FR-424). `invalid_source_ids` never reaches
the UI (FR-430).

---

## 2. The LLM's output schema (decision 1)

```python
class ProposedRewrite(BaseModel):
    bullet_id: str
    proposed_text: str
    source_ids: list[str] = []   # may be empty; code adds the bullet itself (S5)
    reason: str

class ProposedRewrites(BaseModel):
    rewrites: list[ProposedRewrite] = []
```

Kept separate from `Suggestion` because the model must not set `id`, `status`, `flags` or
`group`. Unit 2 separated `ProposedMatch` from `RequirementMatch` in the same way.

---

## 3. Request bodies

```python
class SuggestionDecision(BaseModel):          # PATCH .../suggestions/{id}
    decision: Literal["accept", "reject", "edit"]
    text: str | None = Field(default=None, max_length=1_000)

class FactInput(BaseModel):                   # POST .../facts — CHANGED (F1, D-1)
    suggestion_id: str                         # NEW, required
    answer: str = Field(max_length=1_000)      # A6, unchanged
    # `question` REMOVED: code writes it from the suggestion (business-rules §3)
```

`FactInput` belongs to Unit 2's `api/facts.py`, whose only caller is this unit's FR-330
control. Two existing tests in `tests/api/test_requirements.py` change shape with it.

---

## 4. `SessionStateResponse` gains `suggestions_generated` (F3)

```python
suggestions_generated: bool = False   # session.is_generated("suggestions")
```

"Generated, and the model suggested nothing" and "never generated" both show an empty list, and
decision 9 lets the first continue but not the second. The flag is read from the store's existing
generated set, so nothing new is stored. Added to `api/types.ts` and to the contract test's
read set.

---

## 5. `verify_suggestion` gains `jd_terms` (F2)

```python
def verify_suggestion(
    proposed: str, source_ids: list[str], known: dict[str, str], *, jd_terms: frozenset[str]
) -> list[str]: ...
```

Keyword-only and **required**. With a default of `frozenset()`, a caller that forgot it would
pass every suggestion through without the term check, and no test of that caller would notice.
Existing Foundation tests pass `jd_terms=frozenset()`. The new functions live in
`app/verification/terms.py` with the fixed `COMMON_TOOLS` list (correction 2) and are
re-exported from `app.verification`.

---

## 6. `LogEvent` gains three members (F6)

`suggestions_generated`, `suggestion_decided`, `suggestion_confirmed`. Counts and IDs only,
never text (NFR-103). The existing `verification_run` and `suggestion_flagged` are reused inside
the pipeline.

---

## 7. Unchanged

`SessionState` gains no field: `suggestions`, `withheld_suggestion_count`, `retire_ids()`,
`mark_generated()` and `mark_dependents_stale(changed="suggestion_decision")` already cover every
decision. `ConfirmedFact` is unchanged; FR-330 facts keep `requirement=None`.
`build_final_resume_content()` is unchanged. No new `UntrustedTag`: `resume`, `requirements` and
`confirmed_facts` already exist.
