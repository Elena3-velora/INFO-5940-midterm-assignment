# Domain Entities: Unit 1 — Foundation

**Stage**: CONSTRUCTION — Functional Design (Part 2)
**Unit**: Unit 1 — Foundation (build position 1 of 6)
**Owner**: Linghui Zhou
**Date**: 2026-12-16
**Basis**: `foundation-functional-design-plan.md` (Q1, Q2, Q6, Q8, Q9, Q12 + clarification
questions 1–3), `requirements.md` §7, `technical-environment.md` §5,
`component-methods.md` (as amended 2026-12-16)

Every type in `backend/app/models/` is defined here. **These are frozen interfaces**: all five
later units are built against them, and a change requires agreement from all three developers.

---

## 1. Entity overview

### Mermaid diagram

```mermaid
flowchart TD
    Contact["ContactInfo - name, email, phone, location, links"]
    Entry["Resume entry - grouping key only, not a type"]
    Item["ResumeItem - id, entry_id, kind, section, text"]
    Fact["ConfirmedFact - id, question, answer"]
    Match["RequirementMatch - requirement, status, evidence_ids"]
    Sugg["Suggestion - id, original_id, source_ids, flags, status"]
    Batch["SuggestionBatch - suggestions, withheld_count"]
    State["SessionState - holds all of the above"]

    State --> Contact
    State --> Item
    State --> Fact
    State --> Match
    State --> Batch
    State --> Style
    Entry --> Item
    Batch --> Sugg
    Item --> Sugg
    Item --> Match
    Fact --> Match
    Fact --> Sugg

    style Contact fill:#CE93D8,stroke:#6A1B9A,stroke-width:2px,color:#000
    style Item fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style State fill:#FFA726,stroke:#E65100,stroke-width:2px,color:#000
```

### Text alternative

```
SessionState holds every other entity: ContactInfo (one), ResumeItem (many), ConfirmedFact
(many), RequirementMatch (many), SuggestionBatch (one). *(StyleChoice removed 2026-12-16 with FR-601 to FR-604 (writing style cut).)*

A resume entry is a GROUPING KEY, not a type. ResumeItem.entry_id carries it.

Reference edges (an arrow means "is referenced by ID", never "contains"):
  ResumeItem  -> RequirementMatch.evidence_ids
  ConfirmedFact -> RequirementMatch.evidence_ids
  ResumeItem  -> Suggestion.original_id and Suggestion.source_ids
  ConfirmedFact -> Suggestion.source_ids
  SuggestionBatch -> Suggestion (contains)

ContactInfo has NO reference edges. Nothing cites it, and it is never sent to an LLM
(NFR-106). It is read only by the export renderers.
```

ContactInfo being an island is the point, not an oversight: it is the one entity the LLM never
sees, and keeping it out of every reference path is what makes NFR-106 enforceable by
construction.

---

## 2. `ResumeItem` — changed from `technical-environment.md` §5

```python
class ResumeItem(BaseModel):
    id: str
    entry_id: str | None = None
    kind: Literal["heading", "bullet"] = "bullet"
    section: Literal["education", "experience", "project", "skills", "other"]
    text: str
```

| Field | Rule |
|---|---|
| `id` | Immutable for the item's lifetime; never reused, even after deletion (Q1). Scheme in §7. |
| `entry_id` | Groups a heading with its own bullets. `None` for items belonging to no entry — individual skills lines, loose `other` items. A heading and its bullets always share one `entry_id`. |
| `kind` | `"heading"` = company, job title, degree, dates. `"bullet"` = an achievement line. Decides *rewritability*, nothing else (§4). |
| `section` | Unchanged from §5. Drives the FR-803 fixed section order. |
| `text` | The user-corrected text (FR-130, FR-131). Never empty. |

### Invariants

| # | Invariant | Enforced where |
|---|---|---|
| RI-1 | `kind == "heading"` implies `entry_id is not None` — a heading with no entry has nothing to head | Model validator |
| RI-2 | Every `entry_id` present in the list has **exactly one** item with `kind == "heading"` | `store.py`, after every mutation |
| RI-3 | IDs are unique across the live list **and disjoint from the retired set** | `SessionState.retire_ids` (§7) |
| RI-4 | `section` is identical for every item sharing an `entry_id` | Model-list validator |
| RI-5 | `text` is non-empty after stripping | Model validator |
| RI-6 | `SessionStateResponse.entries` contains exactly the live heading items, in document order (added 2026-12-16) |

RI-2 is the one that bites: an FR-130 delete of a heading must either delete the whole entry or
promote a bullet, never leave orphans. Specified in `business-rules.md` §3.

---

## 3. `ContactInfo` — new (clarification question 2)

```python
class ContactInfo(BaseModel):
    name: str = ""
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[str] = []
```

| Field | Required | Note |
|---|---|---|
| `name` | **Required before export** (FR-133); may be `""` while editing | Blocking an export on an empty name is the *only* content-completeness block besides FR-904's staleness block |
| `email`, `phone`, `location` | Optional | Printed only when present; **no placeholders** (FR-705) |
| `links` | Optional | Printed one per line, in the order given |

### Invariants

| # | Invariant |
|---|---|
| CI-1 | **No field is ever included in an LLM prompt** (NFR-106). `ContactInfo` is not an argument of any function in `app/llm/`, and `wrap_untrusted()` has no tag for it. |
| CI-2 | No field appears in any log line (NFR-103) |
| CI-3 | Export raises `InvalidInputError` (422) while `name.strip() == ""` (FR-133) |
| CI-4 | Absent fields are **omitted** from export, never rendered as a placeholder (FR-705) |

**On validation**: `email` and `phone` are **not format-validated**. A student with an unusual
international phone format must not be blocked from exporting their own resume, and a wrong
email is the user's to see and fix on the FR-133 review panel. Over-validating a field the
system only ever prints would turn a cosmetic problem into a hard block.

---

## 4. `Suggestion` and `SuggestionBatch`

```python
class Suggestion(BaseModel):
    id: str
    original_id: str
    original_text: str
    proposed_text: str
    source_ids: list[str]
    rationale: str
    status: Literal["pending", "accepted", "rejected", "edited"] = "pending"
    flags: list[str] = []

class SuggestionBatch(BaseModel):          # NEW 2026-12-16 (gap 3)
    suggestions: list[Suggestion]
    withheld_count: int = 0
```

`SuggestionBatch` exists because FR-430 requires the UI to show a count of suggestions withheld
for being untraceable, **without exposing their text**. A bare `list[Suggestion]` cannot carry
that count, so the number of dropped candidates was unrepresentable in the old signature.

### Invariants

| # | Invariant | Source |
|---|---|---|
| SG-1 | `source_ids` is non-empty, and every element resolves to a live `ResumeItem` or `ConfirmedFact` | FR-423, NFR-207 |
| SG-2 | `original_id` resolves to a live `ResumeItem` with `kind == "bullet"` | FR-410 as amended |
| SG-3 | A suggestion carrying `invalid_source_ids` **never appears in `suggestions`** — it is counted in `withheld_count` instead | FR-430 |
| SG-4 | `status == "accepted"` requires `flags == []` | FR-431 |
| SG-5 | `withheld_count >= 0` | — |

SG-4 is FR-431 expressed as a model invariant rather than a UI convention: a flagged suggestion
is not acceptable as-is, and the user must edit it first (`status = "edited"`, which re-runs
verification per FR-432).

---

## 5. Unchanged entities

```python
class ConfirmedFact(BaseModel):
    id: str
    question: str
    answer: str          # the user's own words, stored verbatim

class RequirementMatch(BaseModel):
    requirement: str
    status: Literal["found", "needs_confirmation", "not_found"]
    evidence_ids: list[str]

# StyleChoice: removed 2026-12-16 with FR-601 to FR-604 (writing style cut)
```

`RequirementMatch.evidence_ids` follows `requirements.md` §7.1: non-empty for `found`, may be
non-empty for `needs_confirmation`, **must** be empty for `not_found`.

**Headings are eligible evidence.** An `evidence_id` may name a `kind == "heading"` item — a
degree or job title is frequently the only evidence a JD requirement has. This is the asymmetry
the team's review introduced: headings are *citable* but not *rewritable*.

---

## 6. Supporting types

```python
class FollowUpQuestion(BaseModel):
    id: str
    requirement: str          # the requirement that prompted it
    question: str

class ResumeItemEdit(BaseModel):
    op: Literal["edit", "merge", "split", "delete"]
    item_ids: list[str]       # 1 for edit/split/delete, 2+ for merge
    text: str | None = None   # new text for edit; split marker text for split

class RequirementEdit(BaseModel):
    op: Literal["add", "edit", "delete"]
    index: int | None = None
    text: str | None = None

class ExportContent(BaseModel):
    contact: ContactInfo
    items: list[ResumeItem]
    cover_letter_body: str | None = None  # REPLACED 2026-12-16 (Unit 4 FD, F1): cover_letter: CoverLetter | None
    pending_suggestion_count: int = 0

class ErrorBody(BaseModel):
    code: str
    message: str

class ErrorEnvelope(BaseModel):
    error: ErrorBody
```

*(2026-12-16, Unit 4 FD: replaced by `ExportContent.cover_letter: CoverLetter | None`; the rule below still holds — the name and contact block are added by the renderers.)* `ExportContent.cover_letter_body` is the **body only**. The sign-off name and the contact block
are added by the renderers, because the model that wrote the body never received them
(NFR-106).

### `SessionStateResponse` — the Q9 read model

```python
class SessionStateResponse(BaseModel):
    session_id: str
    current_step: int                     # 1..9 (FR-902)
    contact: ContactInfo
    resume_items: list[ResumeItem]
    jd_text: str | None
    requirements: list[str]
    matches: list[RequirementMatch]
    facts: list[ConfirmedFact]
    suggestions: list[Suggestion]
    withheld_suggestion_count: int
    cover_letter_body: str | None  # REPLACED 2026-12-16 (Unit 4 FD, F1): cover_letter: CoverLetter | None
    # style: removed 2026-12-16 with FR-601 to FR-604 (writing style cut)
    stale: StaleFlags
    export_blocked: bool
    export_block_reasons: list[str]

class StaleFlags(BaseModel):
    matches: bool = False
    suggestions: bool = False
    cover_letter: bool = False
```

`export_blocked` and `export_block_reasons` are computed server-side and sent down ready to
render. The browser is never asked to decide whether export is permitted — FR-904 and FR-133
are safety properties, and NFR-210 puts safety properties on the server.

*(`writing_sample` was deliberately absent from this response. Both it and `style` were
removed 2026-12-16 with FR-601 to FR-604 (writing style cut).)*

---

## 6.1 `SessionStateResponse` — two fields added 2026-12-16 (team's approval)

**AMENDED at the Unit 5 code-plan review**, with the team's explicit approval to change the
Foundation models.

| Field | Type | Why |
|---|---|---|
| `entries` | `list[EntryRef]` | The FR-134 "Move to" list. Computed server-side from the live heading items, so the UI can never offer a heading the server has retired |
| `grouping_failed` | `bool` | Whether the FR-120 fallback fired. Stored on `SessionState`, not derived, because "every item is `other`" is also what a genuinely flat resume looks like |

**The problem these solve.** `WizardShell.onMutate` stores every result as a
`SessionStateResponse`. Unit 5's design had its three routes returning a separate
`ParsedResumeReview`, which would have put a different shape into that slot — and because
`GET /api/sessions/{sid}` carries neither field, **a page reload would silently lose the Move list
and the fallback notice.** The user would reload and find the warning gone and the Move control
missing, with no error anywhere.

The fix is the one the team specified: both fields live on the single read model, and **all three
Unit 5 routes return `SessionStateResponse`.** `ParsedResumeReview` is withdrawn as a response
type. One response shape, one state slot, and a reload restores everything.

`EntryRef` is `{id: str, heading_text: str, section: Section}` — the minimum the Move list needs.

---

## 7. ID schemes (Question 1 = A)

### Allocation

| Entity | Scheme | Example |
|---|---|---|
| Entry | `<prefix><n>`, `n` monotonic per section | `exp2`, `prj1`, `edu1` |
| Heading item | `<entry_id>.h` | `exp2.h` |
| Bullet item | `<entry_id>.b<n>`, `n` monotonic **per entry, never reset** | `exp2.b3` |
| Entry-less item | `<prefix><n>` with no suffix | `skl1`, `oth3` |
| `ConfirmedFact` | `fact<n>`, monotonic per session | `fact4` |
| `Suggestion` | `sug<n>`, monotonic per session | `sug12` |
| `FollowUpQuestion` | `q<n>`, monotonic per session | `q7` |

Section prefixes: `edu`, `exp`, `prj`, `skl`, `oth`.

### Mutation behaviour (FR-130)

| Operation | IDs |
|---|---|
| **Edit** | Keeps its ID. Only `text` changes. |
| **Merge** (within one entry) | Both input IDs **retired**; one new ID minted from the entry's counter |
| **Split** | Original ID **retired**; one new ID minted per fragment |
| **Delete** | ID **retired** permanently |
| **Merge across entries** | **Rejected**, `InvalidInputError` → 422 (§3 of `business-rules.md`) |

Counters never decrease and never reuse a retired value. After `exp2.b1` and `exp2.b2` merge
into `exp2.b3`, a later split of `exp2.b3` produces `exp2.b4` and `exp2.b5` — not `b1`/`b2`.

**Why retired IDs are remembered.** The team's reason, verbatim: *"Retired IDs must never point
to different text. Otherwise source tracing breaks."* FR-903 explicitly lets the user go back and
change the resume after matching has run, so a `RequirementMatch.evidence_ids` or
`Suggestion.source_ids` entry can outlive the item it names. If IDs were recycled, that stale
reference would silently resolve to **different text** and a verified suggestion would be citing
a source it was never checked against — a PR-1 failure, not a bug. With retirement, the same
situation fails loudly at FR-423 as `invalid_source_ids`.

---

## 8. Testable Properties (PBT-01)

Named here because Units 2, 3 and 6 build their own property tests on these.

### `ResumeItem` and IDs

| ID | Property |
|---|---|
| P-ID-1 | For any sequence of FR-130 operations, all live IDs are unique |
| P-ID-2 | For any sequence of FR-130 operations, no live ID is in the retired set (**the core PR-1 property**) |
| P-ID-3 | An `edit` operation never changes any ID |
| P-ID-4 | After any operation, every `entry_id` has exactly one heading (RI-2) |
| P-ID-5 | After any operation, all items sharing an `entry_id` share a `section` (RI-4) |
| P-ID-6 | A merge or split never changes the **multiset of bullet text content** beyond the items it names |

### `ContactInfo`

| ID | Property |
|---|---|
| P-CI-1 | For any `ContactInfo`, no field value appears in any string passed to `LLMClient.structured()` (**NFR-106, the strongest available statement of it**) |
| P-CI-2 | For any `ContactInfo` with `name == ""`, `assemble_export_content()` raises |
| P-CI-3 | For any `ContactInfo`, rendered output contains no placeholder token for an absent field |

P-CI-1 is testable as stated: `FakeLLMClient` records every `system` and `user` string it
receives, so a test can generate contact values, run a whole flow, and assert none appears in
any captured prompt. This is why Q10's registration-by-schema design matters beyond convenience.

### `Suggestion`

| ID | Property |
|---|---|
| P-SG-1 | No suggestion in `SuggestionBatch.suggestions` carries `invalid_source_ids` (FR-430) |
| P-SG-2 | `withheld_count` equals the number of candidates dropped — generated candidates equals `len(suggestions) + withheld_count` |
| P-SG-3 | No suggestion targets a `kind == "heading"` item (FR-410 as amended) |
| P-SG-4 | No suggestion with non-empty `flags` has `status == "accepted"` (FR-431) |

### `RequirementMatch`

| ID | Property |
|---|---|
| P-RM-1 | `status == "found"` implies `evidence_ids` non-empty (FR-222) |
| P-RM-2 | `status == "not_found"` implies `evidence_ids` empty (FR-223) |
| P-RM-3 | Every `evidence_id` resolves to a live item or fact — **including heading items** |
