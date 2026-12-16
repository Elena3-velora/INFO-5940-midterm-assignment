# Business Logic Model — Unit 5: Resume Pipeline

**Stage**: CONSTRUCTION — Functional Design · **Approved answers**: Q1–Q6, 2026-12-16T19:06:02Z

Deliberately short. Everything this unit inherits — the error taxonomy, the per-session lock (P5),
commit-after-success (P6), `wrap_untrusted()`, the staleness rules, the ID schemes — is specified
in the Foundation documents and is **not restated here**. Only what is new to this unit is below.

---

## 1. The pipeline

```
POST /api/sessions/{sid}/resume
  1. validate_upload(filename, content)        deterministic   FR-111-114
  2. extract_text(content, source)             deterministic   pdfplumber / python-docx / as-is
  3. extract_contact_block(text)               deterministic   FR-132  (Foundation)
  4. parse_resume(session, remaining, llm=...) ONE LLM call    FR-120
  5. commit to session                         P6
```

Steps 1-3 are deterministic and all precede step 4, which is what makes NFR-106 hold by
construction: no contact detail can reach the prompt because it has already been removed from the
text the prompt is built from.

---

## 2. `parse_resume()` — the LLM groups, code verifies (Q1 = A)

**The model never returns text.** Code numbers the non-empty lines and sends them numbered. The
model returns, per item, the line numbers it belongs to, plus a section and a heading/bullet flag;
and separately, the line numbers it judged to be section titles.

```python
class ParsedGrouping(BaseModel):          # the output schema
    items: list[ProposedItem]
    section_title_lines: list[int]        # EDUCATION, EXPERIENCE, ... -- not items

class ProposedItem(BaseModel):
    lines: list[int]
    section: Literal["education", "experience", "project", "skills", "other"]   # Q5 = A
    kind: Literal["heading", "bullet"]
```

Returning indices rather than text makes "every item's text is copied from the resume" an
**invariant rather than a check**: a model that cannot emit text cannot paraphrase, cannot
silently fix a typo, and cannot smooth two bullets into one sentence.

### The five deterministic checks

| # | Check | On failure |
|---|---|---|
| C1 | Every line number is in range | that item is dropped; its lines go to the leftover set |
| C2 | **Each line number is used at most once** (Q1 addition) | the later use is dropped; the line stays with its first item |
| C3 | **An item's lines are consecutive** (Q1 addition) | the item is split at each gap |
| C4 | A claimed section-title line **looks like one**: short and contains no digit (Q1 addition) | not a title; the line becomes an `other` item |
| C5 | **No line is lost**: every non-empty input line is in exactly one item or is a confirmed section title | every leftover line becomes its own `other` item |

C5 is the one that makes the feature safe to ship. A grouping model that quietly omits a bullet
produces a resume the user never notices is short.

C4 is why a bad title guess cannot delete content: a line the model called a title but that does
not look like one is kept as an `other` item rather than discarded.

### Text assembly (Q1 addition)

For each item, code joins its lines in order, and while doing so:

- strips a leading bullet mark — `•`, `·`, `-`, `–`, `—`, `*`, `▪`, `◦`, or `N.` / `N)` — from the
  first line only;
- joins wrapped lines with a single space, collapsing runs of whitespace.

Nothing else is altered. The result is still, character for character, the resume's own words.

---

## 3. When grouping fails (Q2 = A)

**No second LLM call.** `structured()` already retries transient failures once (NFR-307), and an
application-level retry would be a second call for one flow, against NFR-405.

| Situation | Behaviour |
|---|---|
| Lines the model simply missed | **Not a failure.** They become `other` items via C5 and the user sees them |
| `LLMError`, or output unusable (no items at all, or every item dropped by C1-C3) | Fall back: **every non-empty line becomes its own item under `other`**, in document order |

The fallback shows this message, verbatim:

> We could not group your resume automatically. Please check each line, or go back and submit it
> again.

The user is never stuck on the upload screen. FR-130 and FR-134 together are enough to rebuild the
grouping by hand, which is what US-RESUME-02 acceptance criterion 9 now asserts.

---

## 4. Corrections (FR-130, FR-134)

Edit, merge, split and delete follow Foundation's `business-rules.md` §4 and `domain-entities.md`
§7 unchanged — including the two 422 rejections and the retire-and-mint ID rules. **Not restated.**

**Move (FR-134, new, Q4 = A)** is one more operation on the same mechanism:

```
move(item_id, to_entry_id):
  reject 422 if the item is a heading            "A heading can't be moved on its own."
  reject 422 if to_entry_id is not a live entry  "That heading no longer exists."
  new_id = session.next_bullet_id(to_entry_id)
  session.retire_ids(item_id)
  the item is re-minted under to_entry_id, text and section unchanged
```

The destination list offers **only headings that already exist**. Creating a heading by hand is
out of MVP scope (FR-134, §5.5) — a known limitation, recorded at the team's instruction.

Every correction calls `session.mark_dependents_stale(changed="resume")`, per FR-903.

---

## 5. Testable properties (PBT-01)

| ID | Property |
|---|---|
| P-RP-1 | For any input text and any model output, every non-empty input line appears in exactly one `ResumeItem` (C5) |
| P-RP-2 | Every `ResumeItem.text` is derivable from its source lines by bullet-strip and whitespace-collapse alone — no other character differs |
| P-RP-3 | No line number appears in two items (C2) |
| P-RP-4 | Every item's line numbers are consecutive (C3) |
| P-RP-5 | The fallback path produces one item per non-empty line, all `other`, in document order |
| P-RP-6 | A move retires exactly one ID and mints exactly one, and never changes the item's text |
| P-RP-7 | `parse_resume()` is never called with text containing any field returned by `extract_contact_block()` (NFR-106) |
