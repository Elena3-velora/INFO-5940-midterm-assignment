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
| C4 | A claimed section-title line **is made only of section words** (§2.1) | not a title; the line becomes an `other` item |
| C5 | **No line is lost**: every non-empty input line is in exactly one item or is a confirmed section title | every leftover line becomes its own `other` item |

C5 is the one that makes the feature safe to ship. A grouping model that quietly omits a bullet
produces a resume the user never notices is short.

C4 is why a bad title guess cannot delete content: a line the model called a title but that is not
one is kept as an `other` item rather than discarded.

### 2.1 What counts as a section title (CORRECTED 2026-12-16, team review)

The first version of C4 tested "at most 5 words and no digit". That was not enough, and the team
named the counter-examples: **`Python, SQL`** (2 words, no digit) and
**`Analyst Intern, Example Co`** (4 words, no digit) both passed it, so a wrong title guess would
have deleted a skills line or a job heading.

A line is a section title **only if every one of its words is in a closed vocabulary**, and at
least one is a section word.

```
SECTION WORDS   education, experience, employment, history, projects, project, skills, skill,
                leadership, activities, awards, honors, honours, certifications, certification,
                publications, summary, objective, profile, interests, volunteer, volunteering,
                research, coursework, languages, references, affiliations, training,
                qualifications, achievements, extracurricular, involvement

QUALIFIERS      relevant, selected, technical, professional, additional, other, core, key,
                work, personal, academic, and
```

Comparison is on the lowercased, punctuation-stripped form, so `EDUCATION`, `Education:` and
`education` are one entry.

| Line | Verdict |
|---|---|
| `EDUCATION` | title |
| `Relevant Coursework` | title — qualifier + section word |
| `Awards and Honors` | title |
| `TECHNICAL SKILLS` | title |
| **`Python, SQL`** | **not a title** — neither word is in the vocabulary |
| **`Analyst Intern, Example Co`** | **not a title** — `analyst` is not in the vocabulary |

Both counter-examples are **required tests** (`business-rules.md` §2).

The cost of a closed vocabulary is a resume with an unusual heading — "My Toolkit" — whose heading
line becomes an `other` item the user re-labels. The cost of the open test was deleting the user's
skills. That is not a close call.

### Text assembly (Q1 addition)

For each item, code joins its lines in order, and while doing so:

- strips a leading bullet mark — `•`, `·`, `-`, `–`, `—`, `*`, `▪`, `◦`, or `N.` / `N)` — from the
  first line only;
- joins wrapped lines with a single space, collapsing runs of whitespace — **for a bullet**;
- joins the lines of a **heading** with ` | ` (space, vertical bar, space), collapsing whitespace
  inside each line. *(AMENDED 2026-12-17, team approval of Unit 6: a heading's lines are separate
  labels — employer, job title, dates, location — and a plain space printed them as one run-on,
  "Finger Lakes Health Collective June 2026 - August 2026". A bullet's lines are one wrapped
  sentence, so bullets keep the space.)*

Nothing else is altered. The result is still the resume's own words in the resume's own order; the
only character code adds is the ` | ` separator between a heading's lines. The verifiers tokenise
on word characters, so `|` adds no word, number or verb to a cited heading (checked when the
change was made).

**Known limitation (2026-12-17)**: a heading that is one phrase physically wrapped across two lines
(`BS in Information Science, Cornell` / `University`) is printed with a bar inside the phrase. Code
cannot tell a wrapped label from two labels without guessing; the user fixes it with Edit on step 2.

### 2.2 How entries are built (ADDED 2026-12-16, team review)

The model returns `heading`/`bullet` flags but no `entry_id`: entries are derived by code, so the
model cannot invent an entry that no heading introduces.

```
walk the accepted items in document order:
  heading        -> open a NEW entry; mint its entry_id from the section prefix
  bullet         -> belongs to the NEAREST HEADING ABOVE IT

an entry ENDS at whichever comes first:
  the next heading
  a confirmed section title
  a change of section
```

A bullet with **no heading above it** gets no `entry_id` and is an entry-less item (`skl1`,
`oth3`), which `domain-entities.md` §7 already provides for. Every bullet in the Q2 fallback is
entry-less by this rule, since the fallback produces no headings at all.

"Change of section" is in the list because RI-4 requires every item sharing an `entry_id` to share
a `section`. Without it, a bullet the model labelled `project` falling under an `experience`
heading would produce an entry that violates RI-4 on construction.

### 2.3 Heading continuation (ADDED 2026-12-16, team review of the real API output)

**A resume entry's title spans several lines.** Employer, job title, dates and location are one
label for one thing:

```
Data Analyst Intern, Finger Lakes Health Collective
June 2026 - August 2026
```

Across five real calls the model split those into **two headings**, so one job became two entries
and the real job title headed nothing. The parse stayed safe — every check passed and no text was
altered or lost — but the user had to repair it on most resumes.

**These lines are NOT bullets.** The team's reason, and it is the whole point of this rule: a
bullet is rewritable by Unit 3 and prints with a bullet mark (FR-803). A date range is neither a
claim to verify nor a line to restyle. It belongs **inside the heading item**, as one more line
number on the same item.

#### The prompt side

`PARSE_SYSTEM` now states it directly, with one short made-up example — the model is told what a
multi-line heading looks like rather than left to infer it.

#### The code side — a deterministic repair

The prompt is guidance; this is the guarantee. After C1–C5 and before entries are built:

```
for each accepted item, in document order:
    IF   it is a heading
    AND  it contains ONLY a date range, or ONLY a location
    AND  the item directly before it is a heading
    AND  both are in the same section
    AND  nothing sits between them -- no bullet, no section title
    THEN append its lines to that heading and drop it as a separate item
```

**Only the FOLLOWING heading is tested.** Two headings that both carry other text are two
entries, and merging them would be worse than the problem:

| Input | Outcome |
|---|---|
| `Data Analyst Intern, Acme` then `June 2026 - August 2026` | **merged** — one heading |
| `Cornell University, Ithaca, NY` then `Ithaca, NY` | **merged** — location-only |
| `BS in Information Science, 2027` then `MS in Statistics, 2029` | **NOT merged** — two degrees with no bullets are two entries |
| A heading, then a bullet, then a date line | **NOT merged** — the bullet closed the title |
| A heading, then a section title, then a date line | **NOT merged** |
| Two headings in different sections | **NOT merged** |

"Only a date range" means the whole line is a date or a date range: `June 2026 - August 2026`,
`2021 - 2025`, `May 2027`, `Summer 2026`, `January 2026 - Present`. A line that says anything else
("Promoted June 2026") is not date-only and is never absorbed.

"Only a location" reuses Foundation's own test — the one `extract_contact_block()` applies — so
`Ithaca, NY` and `Ithaca, New York` are locations and `Analyst Intern, Example Co` is not. That
closed-set test is the same defence as C4's vocabulary, and for the same reason.

Merged text is the lines joined by ` | `, exactly as §2.1 assembles any multi-line **heading**.
*(Amended 2026-12-17; was "joined by a single space".)*
Nothing is reworded. **This rule can only ever reduce the number of items; it cannot invent, drop
or alter text**, which is what keeps C5 true after it runs.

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
  the item is re-minted under to_entry_id with:
      text    unchanged
      section = THE DESTINATION ENTRY'S SECTION        <- corrected 2026-12-16
```

**The moved bullet takes the destination's section** (team review). The first version kept the
bullet's own section, which breaks **RI-4** — `section` is identical for every item sharing an
`entry_id` — and would have failed `domain-entities.md`'s model-list validator and property P-ID-5
the moment the move committed. A move is a re-parenting, and in this model the parent owns the
section.

The same invariant constrains the `section` operation itself:

| Target | Behaviour |
|---|---|
| A **heading** | Changes the section of **the whole entry** — the heading and every bullet under it |
| A **bullet inside an entry** | **Cannot change section on its own.** The control is not offered; the server rejects it 422 |
| An **entry-less item** (`skl1`, `oth3`) | Changes its own section freely — it shares an `entry_id` with nothing |

The destination list offers **only headings that already exist**. Creating a heading by hand is
out of MVP scope (FR-134, §5.5) — a known limitation, recorded at the team's instruction.

Every correction calls `session.mark_dependents_stale(changed="resume")`, per FR-903.

---

## 5. Re-submitting a resume, and saving contact details (ADDED 2026-12-16, team review)

### Re-submission replaces everything

A second `POST /api/sessions/{sid}/resume` is a **replacement, not an append**:

```
1. session.retire_ids(*[item.id for item in session.resume_items])   # RI-3
2. session.resume_items = the newly parsed items
3. session.contact = the newly extracted ContactInfo
4. session.mark_dependents_stale(changed="resume")                   # FR-903
```

Step 1 is what keeps RI-3 true: the old IDs are gone and can never be reissued, so a match or
suggestion from Units 2 and 3 that still cites `exp1.b2` fails FR-423 **loudly** instead of
silently resolving to a bullet from a different resume. That is the whole purpose of the retired
set.

Step 4 marks matches, suggestions and the cover letter stale — only those that were generated
(FR-903.2). The user is not blocked; they are told to regenerate.

### Saving the contact panel marks nothing stale

`ContactInfo` is never sent to the LLM (NFR-106), so no generated result depends on it. Saving it
therefore calls **no** staleness method — the same reasoning as `set_current_step()` (FR-905).
Routing it through staleness would invalidate the cover letter every time the user fixed a typo in
their phone number.

Export gating is unaffected: `export_block_reasons()` reads `contact.has_name` live, so clearing
the name blocks export immediately without any flag.

**Ownership — RESOLVED 2026-12-16.** `PATCH /api/sessions/{sid}/contact` is **this unit's**, in
`app/api/resume.py`. Foundation's `business-logic-model.md` §7 had declared it, never implemented
it, and never recorded it as a gap; the team transferred it here because only the step 2 review
screen uses it. Foundation's `ContactInfo` model is used unchanged.

---

## 6. Testable properties (PBT-01)

| ID | Property |
|---|---|
| P-RP-1 | For any input text and any model output, every non-empty input line appears in exactly one `ResumeItem` (C5) |
| P-RP-2 | Every `ResumeItem.text` is derivable from its source lines by bullet-strip and whitespace-collapse alone — no other character differs |
| P-RP-3 | No line number appears in two items (C2) |
| P-RP-4 | Every item's line numbers are consecutive (C3) |
| P-RP-5 | The fallback path produces one item per non-empty line, all `other`, in document order |
| P-RP-6 | A move retires exactly one ID and mints exactly one, and never changes the item's text |
| P-RP-7 | `parse_resume()` is never called with text containing any field returned by `extract_contact_block()` (NFR-106) |
| P-RP-8 | A line is accepted as a section title only if every word is in the §2.1 vocabulary |
| P-RP-9 | After any move, all items sharing an `entry_id` share a `section` (RI-4, P-ID-5) |
| P-RP-10 | Every bullet with an `entry_id` has exactly one heading above it with that same `entry_id` (RI-2) |
| P-RP-11 | After a re-submission, no live item ID is in the retired set and every former ID is (RI-3) |
| P-RP-12 | Saving contact details changes no staleness flag |
| P-RP-13 | Heading continuation (§2.3) never changes the multiset of input lines — it only reduces the item count (so C5 still holds after it runs) |
| P-RP-14 | Two headings that both carry text other than a date or a location are never merged |
| P-RP-15 | *(added 2026-12-17)* A multi-line heading's text is its lines' own text joined by ` | `; a multi-line bullet's text is its lines joined by one space. Removing the separators gives back the same words in the same order as the space join |
