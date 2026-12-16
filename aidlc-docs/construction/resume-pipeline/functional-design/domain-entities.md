# Domain Entities — Unit 5: Resume Pipeline

`ResumeItem`, `ContactInfo` and the **ID schemes** are Foundation's, specified in
`construction/foundation/functional-design/domain-entities.md` — §7 of that document settles entry,
heading, bullet and entry-less IDs (`exp2`, `exp2.h`, `exp2.b3`, `skl1`) and the prefixes
`edu/exp/prj/skl/oth`. **Not restated here.** Only this unit's own types are below.

---

## 1. Request types

```python
class ResumeUpload(BaseModel):
    """Exactly one of `file` or `text`. Pasted text is capped at 20,000 (FR-113)."""
    text: str | None = None
    # The file arrives as multipart UploadFile on the route, not in this model:
    # FR-115 requires it stay a BytesIO and never be materialised anywhere else.

class ResumeItemEdit(BaseModel):
    """One correction. FR-130, FR-134."""
    operation: Literal["edit", "section", "merge", "split", "delete", "move"]
    item_ids: list[str]                 # merge takes 2+; the rest take 1
    text: str | None = None             # edit, split (the fragments, in order)
    section: Section | None = None      # section
    to_entry_id: str | None = None      # move (FR-134)
```

`move` and `to_entry_id` are new as of 2026-12-16 (Q4 = A, FR-134).

```python
class ContactUpdate(BaseModel):
    """The contact panel's save payload (FR-133). Every field optional; `name` may be empty
    while the user is still editing -- export gating reads it live, so no flag is needed."""
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[str] | None = None
```

---

## 2. The LLM output schema

```python
class ProposedItem(BaseModel):
    lines: list[int] = Field(min_length=1)
    section: Literal["education", "experience", "project", "skills", "other"]
    kind: Literal["heading", "bullet"]

class ParsedGrouping(BaseModel):
    items: list[ProposedItem]
    section_title_lines: list[int] = Field(default_factory=list)
```

**No text field anywhere in this schema.** That absence is the enforcement mechanism for "every
item's text is copied from the resume" (Q1 = A), exactly as `wrap_untrusted()` having no tag for
`ContactInfo` is the enforcement mechanism for NFR-106. A model that has nowhere to put prose
cannot write any.

`ProposedItem` carries no `entry_id`: entries are derived by code from the `heading`/`bullet`
sequence, so the model cannot invent an entry that no heading introduces.

---

## 3. Response type — `SessionStateResponse`, not a separate one

**CORRECTED 2026-12-16 (team's code-plan review).** This section previously declared a
`ParsedResumeReview` response model. That was wrong, and the team found why:
`WizardShell.onMutate` stores every result in one state slot typed `SessionStateResponse`, so a
second shape in that slot breaks the shell — and because `GET /api/sessions/{sid}` carried
neither `entries` nor `grouping_failed`, **a reload would have silently lost the Move list and the
fallback notice.**

All three Unit 5 routes therefore return **`SessionStateResponse`**, with two fields added to it
by the team's approval (Foundation `domain-entities.md` §6.1):

```python
entries: list[EntryRef] = []        # live headings, document order -- the FR-134 Move list
grouping_failed: bool = False       # the FR-120 fallback fired; stored on SessionState

class EntryRef(BaseModel):
    id: str
    heading_text: str
    section: Section
```

`ParsedResumeReview` is **withdrawn as a response type**. The name survives only as the React
component that renders step 2.

## 4. Invariants

| ID | Invariant |
|---|---|
| RP-1 | `ResumeUpload` has exactly one of `text` or a file — never both, never neither |
| RP-2 | Every `ResumeItem.entry_id` in the response names a heading present in the same response |
| RP-3 | `entries` contains exactly the live heading items, in document order |
| RP-4 | `ResumeItemEdit.to_entry_id` is set if and only if `operation == "move"` |
| RP-5 | `ResumeItemEdit.item_ids` has length 2+ for `merge`, exactly 1 otherwise |
| RP-6 | `operation == "section"` targets a heading or an entry-less item, never a bullet with an `entry_id` (RI-4) |
| RP-7 | `entries` is empty if and only if no heading item exists — so the UI can hide the Move control on exactly the fallback cases |
