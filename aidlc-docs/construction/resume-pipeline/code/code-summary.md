# Code Summary — Unit 5: Resume Pipeline

**Stage**: CONSTRUCTION — Code Generation · **Completed**: 2026-12-16 · **Plan**:
`aidlc-docs/construction/plans/resume-pipeline-code-generation-plan.md` (14 steps, all executed)

---

## 1. Measured results

| Check | Result |
|---|---|
| Backend tests | **702 passed**, 1 deselected (`-m eval`) |
| `ruff check .` | clean |
| `ruff format --check .` | clean |
| `mypy app` | clean, 35 source files |
| Frontend tests | **131 passed** |
| `tsc --noEmit` | clean |
| `eslint src` | clean |

Backend tests grew from 436 (end of Unit 1) to 702: **+266**.

### Real API call (Step 14) — now passing

**UPDATED 2026-12-16T20:34Z, after the team's approval fixes.** The first attempt failed with
`401 Invalid bearer token`. Two things changed: the team installed a new workspace key, and fix 3
pinned the client to the official endpoint and passes `api_key` explicitly, so an
`ANTHROPIC_BASE_URL` and `ANTHROPIC_AUTH_TOKEN` exported in the shell can no longer redirect the
`backend/.env` key to a service that does not know it. `uv run pytest -m eval` now **passes**.

| Measured, real API, `claude-opus-5-5`, `effort="medium"`, one call | Value |
|---|---|
| `parse_resume()` alone, run 1 / run 2 | **4,139 ms** / **3,557 ms** |
| End to end through the Vite proxy — pasted text | **3,981 ms** |
| The same via PDF upload | **3,761 ms** |
| The same via DOCX upload | **4,721 ms** |

**About 4 seconds**, against the NFR-404 server budget of 120 s and the client timeout of 150 s —
roughly 3 % of the budget, so the deadline is a safety net rather than the user's experience.

All three of the team's rules held on genuine model output: every item's text copied from the
resume, no line lost, unplaceable lines under `other`. NFR-106 held — no contact field reached the
prompt.

### The model over-segmented entries — found, then fixed

**FOUND 2026-12-16T20:34Z, FIXED 2026-12-16T20:46Z (team instruction, fourth round).**

Three real runs of the same sample produced **7, 4, 7** entries. A human would say 4. In the two
7-entry runs the model made each date line its own *heading*:

```
H exp1.h  Data Analyst Intern, Finger Lakes Health Collective   <- no bullets at all
H exp2.h  June 2026 - August 2026                               <- holds all three bullets
```

So the user's one job became two entries, with the real job title heading nothing. The parse was
**safe** throughout — the deterministic checks all passed and no text was altered or lost — but the
user would have had to repair roughly two resumes in three.

**Cause**: `PARSE_SYSTEM` said what a heading *is* ("a degree, a job title and employer, a project
name") and never that one heading can span several lines. A date line is a heading line, just not a
heading of its own.

**The fix, in two halves, per PR-1 — the LLM proposes, deterministic code verifies.**

1. *Prompt.* `PARSE_SYSTEM` now states that the company, job title, degree, dates and location lines
   of one entry belong together in **one** heading item with several line numbers, with one short
   worked example.
2. *Code.* `_merge_heading_continuations` in `app/services/grouping.py` implements
   `business-logic-model.md` §2.3: a heading carrying **only** a date range or **only** a location,
   directly below another heading in the same section with nothing between them, is absorbed into
   it. It runs inside `apply_checks`, after C1–C5 and before `build_entries`, so no ID is ever
   minted and then retired.

**Not turned into bullets, and that is deliberate** (the team's instruction): a bullet is rewritable
by Unit 3 and prints with a bullet mark (FR-803). A date range is neither a claim to verify nor a
line to restyle.

**The rule only ever tests the FOLLOWING heading.** Two headings that both carry other text are two
entries — two degrees with no bullets between them must stay apart. Over-merging would be worse
than the bug, because one degree would disappear into the other's heading.

#### Measured after the fix — five real calls, as the team asked

| Run | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Entries | **4** | **4** | **4** | **4** | **4** |
| `parse_resume()` | 3,591 ms | 2,864 ms | 2,900 ms | 3,176 ms | 2,975 ms |

Five for five against an expected 4, where before the fix it was 7, 4, 7. Items were 12 every time
and `grouping_failed` was `False` every time. The grouping is now the one a human would write:

```
H edu1.h  Cornell University, Ithaca, NY Bachelor of Science in Information Science...
H exp1.h  Data Analyst Intern, Finger Lakes Health Collective June 2026 - August 2026
            exp1.b1 / exp1.b2 / exp1.b3   <- all three bullets under the real job title
H exp2.h  Undergraduate Research Assistant, Cornell Civic Data Lab January 2026 ...
H prj1.h  Transit Delay Tracker
  skl1    Python, SQL, R, Tableau, pandas, scikit-learn, Git   <- entry-less, correct
```

**Tests**: `tests/unit/test_heading_continuation.py`, 33 tests — the three the design requires by
name (date line merges, location line merges, **two degrees do not**), six more for what the rule
must leave alone (across a section title, into a bullet, across a change of section, a leading
date-only heading, two continuations on one heading, RI-2 after the merge), the two detectors, and
properties P-RP-13 and P-RP-14.

**Proved the tests can fail**, both directions, by mutation:

| Mutation | Caught by |
|---|---|
| Merge *any* two consecutive headings | required test 3 + **P-RP-14** — 2 failed |
| Never merge (the original bug) | required tests 1 and 2, the two-continuation test, the RI-2 test, **P-RP-14** — 5 failed |

**Still not NFR-505.** Five calls on one sample is a smoke check. NFR-505 requires 8–10
resume/JD pairs reviewed by hand and remains open for Build and Test. What five runs establish is
that the specific failure is gone, not that the parse is good in general.

---

## 2. Step 13.5 — the manual walkthrough

Steps 1 and 2 were walked by hand against the running backend and Vite dev server, through the
proxy, with three inputs built from the made-up sample: **pasted text, a PDF, and a DOCX**.

Because the real model is unreachable, the walkthrough was run **twice**: once against the real
client (which exercises the failure path), and once with only the single network call stubbed by a
hand-written grouping (which exercises everything around it). Everything except the model's own
output is therefore verified through real HTTP, real multipart parsing, and the real session lock.

**All three inputs produced byte-identical results.** Contact extraction was exact every time:

```
name      'Jordan Alvarez'
email     'jordan.alvarez@example.com'
phone     '(607) 555-0142'        <- the Unit 1 parenthesis fix holds
location  'Ithaca, NY'
links     ['linkedin.com/in/jordanalvarez']
```

Entries and items, identical across all three routes:

```
edu1   [education]  Cornell University, Ithaca, NY
exp1   [experience] Data Analyst Intern, Finger Lakes Health Collective June 2026 - August 2026
exp2   [experience] Undergraduate Research Assistant, Cornell Civic Data Lab January 2026 - May 2026
prj1   [project]    Transit Delay Tracker

H edu1.h   [education ] Cornell University, Ithaca, NY
  edu1.b1  [education ] Bachelor of Science in Information Science, expected May 2027
  oth1     [other     ] Relevant Coursework: Database Systems, Machine Learning, Statistics
H exp1.h   [experience] Data Analyst Intern, Finger Lakes Health Collective June 2026 - August 2026
  exp1.b1  [experience] Built a Python pipeline that reconciled 18 months ... to 25 minutes
  exp1.b2  [experience] Wrote a SQL dashboard used weekly by 12 clinic managers ...
  exp1.b3  [experience] Presented findings on appointment gaps to a committee of 9 staff
H exp2.h   [experience] Undergraduate Research Assistant, Cornell Civic Data Lab January 2026 - May 2026
  exp2.b1  [experience] Cleaned and merged survey responses from 3,400 households ...
  exp2.b2  [experience] Co-authored a methods appendix cited in the lab's 2026 county report
H prj1.h   [project   ] Transit Delay Tracker
  prj1.b1  [project   ] Collected 40,000 bus arrival records over four months ...
  skl1     [skills    ] Python, SQL, R, Tableau, pandas, scikit-learn, Git
```

**`oth1` is the team's correction 1, working.** The stub deliberately *claimed* line 4 — "Relevant
Coursework: Database Systems, Machine Learning, Statistics" — as a section title. The closed
vocabulary refused the claim because `database`, `systems`, `machine` and `learning` are not in
it, and C4 kept the line as an `other` item instead of deleting it. Under the first version of C4
("≤5 words, no digit") that line would have been accepted as a title and **removed from the user's
resume**.

Wrapped lines joined correctly: `lines=[6, 7]` became one heading reading "Data Analyst Intern,
Finger Lakes Health Collective June 2026 - August 2026".

### Corrections, against the running server

| Action | Result |
|---|---|
| Move `skl1` → `edu1` | 200. New ID `edu1.b2`, `entry_id` `edu1`, **`section` changed to `education`** (RI-4) |
| Edit `edu1.b1` | 200, ID unchanged |
| Move an unknown item | 422, *"That item no longer exists. Refresh the page to see your current resume."* |
| Save contact | 200, phone updated, **all three stale flags unchanged** (P-RP-12) |

### Intake rejections, through the running server (NFR-804)

| Input | Status | Message |
|---|---|---|
| `.pages` file | 422 | "Please upload a PDF or DOCX file, or paste your resume text." |
| `.pdf` with a DOCX signature | 422 | "That file isn't a valid PDF. Please re-save it and try again." |
| Short paste | 422 | "That's too short to be a resume. Please paste your full resume text." |
| Neither file nor text | 422 | "Please upload a PDF or DOCX file, or paste your resume text." |
| 5-page PDF | 422 | "That PDF is 5 pages. Please upload a resume of 4 pages or fewer." |

### C5, checked from the outside

An independent check compared every non-empty line of the original sample against the committed
items and the extracted contact block. **PASS on all three inputs** — nothing was lost, including
on the fallback path.

---

## 3. Defects found and fixed

Fourteen, listed by how much damage each would have done. The last three came from the team's
approval review on 2026-12-16 and are marked **[team]**.

### 3.1 `EntryRef.id` was the heading item's ID, not the entry's (Step 8)

`entries()` returned `exp1.h`. The browser sends that value back as `to_entry_id`, and `_move()`
matches it against `item.entry_id`, which is `exp1`. **Every "Move to" the UI offered would have
failed with 422 "That heading no longer exists" — the whole of FR-134, dead on arrival.**

Both halves were individually correct and individually tested. Worse, `test_store.py`'s own Step 0
test *asserted `exp1.h`*, so it passed while encoding the bug. Now fixed, with
`test_every_entry_id_is_usable_as_a_move_destination` feeding every value from `entries` back as a
`to_entry_id` and requiring acceptance.

### 3.2 An `AuthenticationError` escaped as a bare 500 (Step 13.5)

`LLMClient.structured()`'s docstring promised *"Raises LLMError on every failure path"* and
NFR-303 requires one uniform message, but only `APITimeoutError` and three transient types were
caught. A 401 — or a 403, a 400, or anything else the SDK raises — propagated raw, so the user got
`INTERNAL_ERROR` **and the FR-120 fallback never fired**. The fallback exists precisely so the
user is never stuck on the upload screen; it was unreachable for a whole class of failure.

**Found by running the app, not by a test.** Every existing test simulated a failure the transient
tuples already name. Four new tests cover 401, 403, 400 and an undocumented exception, plus that
no permanent failure is retried and that the public message stays uniform.

### 3.3 `apply_corrections` was not transactional (Step 8)

A batch rejected part-way left earlier edits applied and IDs consumed. Each edit is validated
against the list as it stands when *it* runs — edit 2's legality can depend on edit 1 — so the
batch cannot be validated up front; it is applied and rolled back instead. `_all_or_nothing`
restores items, the ID counters **and** the retired set: without the counters, a user who merged
and got a 422 would find their next successful merge minting `exp1.b7` with b3–b6 retired against
nothing.

### 3.4 and 3.5 Two text boxes that could not be typed into (Step 11)

Both had the same shape — a box's `value` derived from parsed state, so every render destroyed
in-progress input.

- `ItemRow`'s split box used `value={fragments || item.text}`. Clearing it set `fragments` to
  `''`, and the next render put the original text straight back: **the box could not be cleared.**
- `ContactPanel`'s links box used `value={draft.links.join('\n')}`. The trailing newline was
  stripped on every render: **the user could never start a second line.**

### 3.6 A merge naming the same item twice crashed with `IndexError` (Step 6)

A **500 from a request the schema accepts**. Foundation's §4 table is silent on it. Now a 422:
*"Select two different bullets to merge."* Found by a property test, not by any of the 32 example
tests beside it. Recorded in this unit's `business-rules.md` §4 and **flagged for the team's
confirmation** — it adds to Foundation's table rather than contradicting it.

### 3.7 A line that is only a bullet mark assembled to empty text (Step 4)

`"• "` stripped to `""`, which fails `ResumeItem`'s RI-5 validator at commit: a 500 on a real
resume containing a stray bullet line. 300 Hypothesis examples did not find it, because free text
generates that exact shape essentially never. The strategy now draws bullet marks explicitly.

### 3.8 `set-state-in-effect`, twice (Step 11)

ESLint rejected `useEffect(() => setDraft(contact), [contact])` in both `ContactPanel` and
`ItemRow`. Replaced with React's documented render-time adjustment, comparing the contact **by
value** rather than by reference: every response is a fresh object, so a reference check would have
discarded a half-typed contact edit every time the user corrected an item.

### 3.9 `resume_extracted` was logged twice, once without a session (Step 13.5)

`extract_text()` logged it sessionless and the route logged it again with the session — on the two
file paths only. Useless for tracing and misleading in any count. **Found by reading the real
server's log**, and now covered by a test.

### 3.10 `test_log.py` asserted a member count (Step 2)

`len(list(LogEvent)) == 15` fails the moment any unit adds an event. Replaced with the property it
meant, plus `FOUNDATION_EVENTS` as a subset check so a unit may add but not silently remove.

### 3.11 The eval smoke test passed on a 401 (Step 14)

The fallback satisfies all three of the team's rules by construction — every text copied, no line
lost, everything under `other` — so a smoke check asserting only those **reported success while
never reaching the model**. `assert not grouping_failed` now closes it, and the test fails today,
which is the truth.

### 3.12 **[team]** Splitting a heading broke RI-2 (approval review)

A split keeps `kind` and `entry_id` on every fragment, so splitting a heading put **two headings in
one entry** — straight through `domain-entities.md`'s RI-2 and property P-ID-4. Now a 422: *"A
heading can't be split. An entry has exactly one heading — edit it instead."* The Split button is
hidden on headings too (Cross-Unit Constraint 2).

**Why no test caught it, and the fix for that**: the correction properties covered RI-1 and RI-4
but **never RI-2** — and the `_edits` strategy was already generating `split` on `exp1.h`, so the
missing property would have failed on its first run. `test_p_id_4_every_entry_has_exactly_one_heading`
now exists; removing the new guard makes it fail, which was verified rather than assumed.

### 3.13 **[team]** The step 1 message named a button that does not exist

It read *"Select Next"*; the button says *"Continue"*. Fixed, with a test asserting both the right
word and the absence of the wrong one.

### 3.14 **[team]** `backend/.env` was not the only thing deciding the key (NFR-403)

Two holes, both now closed:

- `load_dotenv()` **does not override** a variable already set in the shell. A developer whose
  shell exports `ANTHROPIC_API_KEY` for something else would have silently billed that account.
  Now `override=True`.
- The SDK read `ANTHROPIC_BASE_URL` and `ANTHROPIC_AUTH_TOKEN` from the shell. `api_key` and
  `base_url` are now passed **explicitly** to `AsyncAnthropic`, pinned to
  `https://api.anthropic.com`.

This is what made the Step 14 diagnosis take as long as it did: a gateway base URL in the shell
meant the `.env` key was being sent to a service that did not know it. Five tests now cover the
endpoint pin, the `api_key`/`auth_token` precedence, the `override=True` source check, and that
nothing prints the key.

### 3.15 **[team]** A heading item carried a bare date line (quality, fourth round)

The model made each date line its own heading, so one job became two entries and the real job title
headed nothing — **7, 4, 7** entries on three runs of a sample a human reads as 4. Fixed in two
halves (prompt + `§2.3` merge pass), now **4 on five of five runs**. Full account, the measurements
and the mutation proof are in §1.

Three things make this defect different from 3.1–3.14:

- It was never a crash or an invariant breach. Every check passed; the grouping was simply wrong in
  a way only a reader would notice. **No test could have found it** — it took five real calls.
- The obvious remedy was wrong. Turning the date line into a bullet would have handed it to Unit 3
  to rewrite and printed it with a bullet mark (FR-803). The team rejected it for that reason.
- The guard against over-correction mattered as much as the fix: two degrees with no bullets are
  two entries, and a rule that merged any two adjacent headings would have been worse than the bug.
  That case is a required test and a property, not a comment.

### The pattern across 3.1, 3.7, 3.11 and 3.12

**A test that asserts what the code does, rather than what the contract requires, cannot fail —
and an invariant with no property is an invariant with no test.** Four instances in this unit,
five counting Unit 1's phone bug. 3.12 is the sharpest: every *other* invariant in
`domain-entities.md` had a property, RI-2 did not, and that is precisely where the bug was.

Two remedies are now applied as standing practice: round-trip assertions across every contract
boundary (feed the server's own output back in and require it to be accepted), and **one property
per invariant, checked off against the invariant list rather than written from memory**. RI-1,
RI-2, RI-3, RI-4, RI-5 and RI-6 all have one now.

3.15 adds a third, and it is a limit on the other two: **a deterministic suite cannot find a
quality defect.** The §2.3 bug broke no invariant and failed no check. Only repeated real calls
exposed it, which is the argument for NFR-505 and why five runs are reported above rather than
one. The counter-practice now applied is to **mutate the new rule in both directions** and confirm
a named test fails each way, so the fix is not itself a test that cannot fail.

---

## 4. Requirements implemented

| Requirement | Where |
|---|---|
| FR-110–112 intake, extension + signature + size + pages | `services/resume.py` `validate_upload` |
| FR-113, FR-114 pasted text, both short-input messages | `validate_pasted`, `extract_text` |
| FR-115 nothing on disk | `BytesIO` throughout, asserted against `open`/`Path.write_*`/`tempfile` |
| FR-120 grouping, one LLM call | `parse_resume`, `llm/prompts/resume.py` |
| FR-120 §2 checks C1–C5 | `services/grouping.py` `apply_checks` |
| FR-120 §2.1 closed vocabulary (C4) | `SECTION_WORDS`, `QUALIFIERS`, `is_section_title` |
| FR-120 §2.2 entry construction | `build_entries` |
| FR-120 §3 fallback | `_fallback_items`, `grouping_failed` |
| FR-130 edit/merge/split/delete | `apply_corrections` |
| FR-131 section changes under RI-4 | `_change_section` |
| FR-132 contact extracted before the LLM | route ordering in `api/resume.py` |
| FR-133 contact panel and save | `ContactPanel.tsx`, `save_contact` |
| FR-134 move | `_move`, `ItemRow.tsx` |
| FR-903 staleness on every correction | `apply_corrections`, `replace_resume` |
| FR-905 step persistence | Foundation, exercised by the gate |
| NFR-106 no contact detail in any prompt | ordering; asserted end to end |
| NFR-306 `effort="medium"` | asserted via `fake.calls()` |
| NFR-405 exactly one call | asserted |
| NFR-804 the server's own 422 message | asserted at every layer |

US-RESUME-01 AC 1–4 and US-RESUME-02 AC 1–9 are all implemented. **AC 9 is the amended version**
(edit/merge/split/delete every line, or go back and submit again), per correction 4.

---

## 5. Extension compliance

| Extension | Status |
|---|---|
| **Security Baseline** (enabled) | **Compliant.** No key in code, docs or output. `.env` never opened. Resume text in memory only. `wrap_untrusted("resume", …)` on the one prompt, with `&`, `<`, `>` escaped and the text's own `</resume>` neutralised. Security headers asserted on success *and* on 422. `ContactInfo` still has no prompt tag. |
| **Property-Based Testing** (Partial: PBT-02, 03, 07, 08, 09) | **Compliant.** PBT-02 round-trip: P-RP-2. PBT-03 invariants: P-RP-1, P-RP-3/4, P-RP-8, P-RP-9, P-RP-10, P-RP-12, RI-1, RI-3, P-ID-2. PBT-07/08/09: strategies are domain-shaped, failures are reported with the input, and two defects (3.6, 3.7) came from properties rather than examples. |
| **Resiliency Baseline** | **Opted out.** Rules file never loaded. |

---

## 6. Known gaps

1. ~~**The model over-segments entries on roughly two runs in three.**~~ **CLOSED
   2026-12-16T20:46Z** by §2.3 heading continuation — 4 entries on 5 of 5 real runs (§1, §3.15).
   What remains is narrower: the merge handles a date-only or location-only line, so a
   continuation of some *other* shape (an employer's division on its own line, say) would still
   open a spurious entry. FR-130 merge and FR-134 move still cover that by hand.
2. **NFR-505 is not met and this unit does not meet it.** Five calls on one made-up sample is a
   smoke check. NFR-505 requires 8–10 resume/JD pairs reviewed by hand; that belongs to Build and
   Test. §3.15 is the standing argument for it: that defect broke no invariant and failed no
   check, so only real calls could surface it.
3. **Creating a heading by hand is out of MVP scope** (FR-134, team's decision on Q4). After a
   fallback a user can edit, merge, split and delete every line, or submit again — the amended
   AC 9 — but cannot build an entry from nothing.
4. ~~**The duplicate-merge rule (3.6) awaits the team's confirmation.**~~ **CONFIRMED by the team
   at the Unit 5 approval.**
5. **Two Foundation routes are still unimplemented**, recorded as Unit 1 gaps:
   `POST /api/sessions/{sid}/facts` belongs to Unit 2. (`PATCH …/contact` was Unit 5's and is now
   built.)
6. **Steps 3–9 still show the placeholder.** They belong to Units 2, 3, 4 and 6.

## Amendment 2026-12-17 — heading lines joined with " | "

Approved as fix 3 of the Unit 6 approval. A heading built from several lines now joins them with
` | ` (`assemble_heading_text()` in `app/services/grouping.py`); bullets keep the single space.
Design: `business-logic-model.md` §2.1, §2.3, P-RP-15; `business-rules.md` §2a. Details, safety
checks and the known limitation: `construction/export/code/code-summary.md` §7.
