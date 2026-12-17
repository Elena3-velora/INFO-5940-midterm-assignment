# Code Generation Plan — Unit 5: Resume Pipeline

**Stage**: CONSTRUCTION — Code Generation (Part 1: Planning)
**Unit**: Resume Pipeline (unit number 5, **build 2 of 6**) · **Owner**: Linghui Zhou
**Created**: 2026-12-16T19:25:45Z
**Functional Design**: approved 2026-12-16T19:06:02Z with 7 corrections
**Depends on**: Unit 1 Foundation — approved; 492 tests passing

> **This plan is the single source of truth for Unit 5 Code Generation.** Part 2 executes it
> step by step; no file is created that is not listed here.

---

## 1. Unit context

**Stories**: US-RESUME-01 (upload or paste), US-RESUME-02 (review and correct, AC 1–9).

**Requirements**: FR-110 to FR-115, FR-120, FR-130, FR-131, FR-132 (Foundation's extractor,
called here), FR-133, **FR-134** (move), FR-903 (staleness).

**Depends on, and does not change**: `SessionState`/`SessionStore`, `ResumeItem`, `ContactInfo`,
`LLMClient.structured()`/`FakeLLMClient`, `wrap_untrusted()`, `extract_contact_block()`, the
`StorywellError` hierarchy, `log_event()`, `mutating_session`/`readable_session`. All frozen by
Unit 1's approval. **If a Foundation contract looks wrong during generation, stop and report it
— do not edit it.**

**Routes owned** (all three in `app/api/resume.py`, per the 2026-12-16 transfer):

| Method | Path | Staleness |
|---|---|---|
| POST | `/api/sessions/{sid}/resume` | Replaces items, retires old IDs, `changed="resume"` |
| PATCH | `/api/sessions/{sid}/items` | `changed="resume"` |
| PATCH | `/api/sessions/{sid}/contact` | **None** (NFR-106) |

---

## 2. Step ordering principle

**Ordered by dependency depth, not architectural layer** — the lesson from Unit 1, where this
made `uv run pytest` runnable from Step 2 and caught the number-tokenizer defect within seconds
of it being written. Pure functions first, orchestration next, HTTP after, UI last.

---

## 3. Steps

### Step 0 — Foundation model change *(team-approved, added 2026-12-16)*

The team found that returning a separate `ParsedResumeReview` would break
`WizardShell.onMutate`'s single `SessionStateResponse` state slot, and that because `GET` carries
neither `entries` nor `grouping_failed`, **a reload would silently lose the Move list and the
fallback notice**. Approved fix, touching Foundation:

- [x] `backend/app/models/api.py` *(modify)* — `SessionStateResponse` gains
      `entries: list[EntryRef]` and `grouping_failed: bool` *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] `backend/app/store.py` *(modify)* — `SessionState.grouping_failed: bool = False`;
      `to_response()` returns both (entries computed from the live headings) *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] `backend/tests/unit/test_design_contract.py` *(modify)* — assert both fields exist on
      `SessionStateResponse`, so the next unit cannot drop them *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] `backend/tests/unit/test_store.py` *(modify)* — `entries` is exactly the live headings in
      document order (RI-6); `grouping_failed` round-trips through `to_response()` *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*

**All three Unit 5 routes return `SessionStateResponse`.** `ParsedResumeReview` survives only as
the React component name.

### Step 1 — Models

- [x] `backend/app/models/resume.py` *(modify)* — add `ResumeUpload`, `ContactUpdate`,
      `ResumeItemEdit`, `EntryRef` *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] `backend/app/models/parsing.py` *(new)* — `ProposedItem`, `ParsedGrouping` (the LLM schema) *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] `backend/app/models/__init__.py` *(modify)* — re-export *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*

**Tests** — `backend/tests/unit/test_models_resume.py`
- [x] RP-1: exactly one of `text` or a file *(ticked 2026-12-17: tested at the API instead, `tests/api/test_resume.py` test_submitting_nothing_is_422 and test_submitting_both_a_file_and_text_is_422; the model holds only `text`)*
- [x] RP-4: `to_entry_id` set iff `operation == "move"` *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] RP-5: `item_ids` length 2+ for `merge`, exactly 1 otherwise *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] RP-6: `section` operation never targets a bullet with an `entry_id` *(ticked 2026-12-17: tested in `tests/unit/test_resume_corrections.py` test_a_section_change_on_a_bullet_inside_an_entry_is_rejected)*
- [x] `ParsedGrouping` has **no text field** — asserted by field introspection, so the
      invariant cannot be removed silently *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] `EntryRef` carries `id`, `heading_text`, `section` *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*
- [x] `ProposedItem.lines` rejects an empty list *(ticked 2026-12-17: present in the code; Unit 5 approved 2026-12-16T20:30:51Z)*

*Covers*: domain-entities.md §1–§3, RP-1 to RP-7.

---

### Step 2 — Intake validation (FR-111 to FR-115)

- [x] `backend/app/services/resume.py` *(new)* — `validate_upload(filename, content)`,
      `validate_pasted(text)`, `extract_text(content, source)`, `normalise_newlines(text)`
- [x] `backend/app/errors.py` — unchanged. `InvalidInputError` already carries a per-instance
      message (NFR-804), so no new code was needed.
- [x] `backend/app/log.py` *(modify)* — 5 Unit 5 events added
- [x] `backend/tests/fixtures/documents.py` *(new)* — `make_pdf(text, pages=1)`, `make_docx(text)`
      build real documents in memory rather than committing opaque binaries

**Tests** — `backend/tests/unit/test_resume_intake.py` — 23 tests
- [x] V1–V5 each reject with their exact message, in first-failure-wins order
- [x] **V6a** (file under 200 chars) and **V6b** (paste under 200 chars) give *different*
      messages — the FR-114 amendment, asserted both by message and by direct inequality
- [x] A `.pdf` extension with a ZIP signature is rejected, and `.docx` with a PDF signature
      (V2 checks both, FR-111)
- [x] A 5 MB boundary case passes, 5 MB + 1 byte fails
- [x] A 4-page PDF passes, 5 pages fails and names the count
- [x] `extract_text` never writes to disk — asserted by patching `open`/`Path.write_*`/`tempfile`
- [x] DOCX table cells survive extraction (two-column resumes keep whole sections in tables)

**Deviation from the plan**: the signature was written as two functions, `validate_upload(filename,
content)` and `validate_pasted(text)`, not one `validate_upload(filename, content, text)`. The
plan's single signature would have taken two mutually exclusive inputs and branched internally;
correction 6 of the Functional Design approval requires the two routes to produce different
messages, which is clearer as two functions than as one with a dead parameter on each call.
`component-methods.md` is updated to match.

**One test defect found and fixed**: `test_log.py::test_event_is_a_closed_vocabulary` asserted
`len(list(LogEvent)) == 15`, which fails the moment any unit adds an event. Replaced with the
property it was reaching for — every member's `value == name`, lowercase, alphanumeric after
underscores — plus `FOUNDATION_EVENTS` as a subset check, so a unit may add events but not
silently remove Foundation's.

*Covers*: US-RESUME-01 AC 1–4, FR-111–115, business-rules.md §1.

---

### Step 3 — Section titles and entry construction (pure)

- [x] `backend/app/services/grouping.py` *(new)* — `SECTION_WORDS`, `QUALIFIERS`,
      `SECTION_PREFIX`, `is_section_title(line)`, `strip_bullet_mark(line)`,
      `assemble_text(lines)`, `AssembledItem`, `SupportsIdAllocation`,
      `build_entries(items, *, ids)`

**Tests** — `backend/tests/unit/test_grouping.py` — 46 tests
- [x] **REQUIRED: `"Python, SQL"` is not a section title** (team-reported)
- [x] **REQUIRED: `"Analyst Intern, Example Co"` is not a section title** (team-reported)
- [x] `EDUCATION`, `Relevant Coursework`, `Awards and Honors`, `TECHNICAL SKILLS` are titles
- [x] Case and trailing punctuation are ignored (`Education:` == `EDUCATION`)
- [x] A title needs at least one section word — `Relevant Additional` is not a title; asserted
      for *every* qualifier, not just that one
- [x] Every section word alone is a title (Hypothesis over the whole vocabulary)
- [x] §2.2: a bullet belongs to the nearest heading above it
- [x] §2.2: an entry ends at the next heading, at a section title, and at a change of section
- [x] A bullet with no heading above it is entry-less (`skl1` form)
- [x] The Q2 fallback shape produces only entry-less items
- [x] Bullet numbers never reset within an entry; a heading and an entry-less item share the
      prefix counter, which is what stops `exp2` naming both an entry and an item
- [x] P-RP-10 (property): exactly one heading per `entry_id` (RI-2), and every heading has one
      (RI-1)
- [x] P-RP-9 (property): all items sharing an `entry_id` share a `section` (RI-4)
- [x] P-ID-2 (property): every minted ID is unique
- [x] (property) `build_entries` adds, drops and reorders nothing — it only assigns IDs

**Two design points settled while writing this:**

*`build_entries` takes an allocator, not a session.* `SupportsIdAllocation` is a Protocol naming
exactly the two methods it needs, `next_id` and `next_bullet_id`. `SessionState` satisfies it
structurally. The entry rules are then testable without a session, and the function cannot reach
for anything else on the session by accident.

*`AssembledItem.after_section_title` carries "a confirmed section title sits above this item"* as
a flag rather than a line number. §2.2 ends an entry at a section title, but line arithmetic
belongs to the C1–C5 checks (Step 4), not here. The flag keeps the entry rules free of it.

*Covers*: business-logic-model.md §2.1–§2.2, business-rules.md §2, RI-2, RI-4.

---

### Step 4 — The five checks and text assembly

- [x] `backend/app/services/grouping.py` *(modify)* — `apply_checks(grouping, lines)`
      implementing C1–C5, plus `CheckedGrouping`, `_consecutive_runs`, `_mark_section_titles`.
      `strip_bullet_mark` and `assemble_text` landed in Step 3.

**Tests** — `backend/tests/unit/test_grouping_checks.py` — 22 tests
- [x] C1 out-of-range line → item dropped, its lines go to the leftover set; 0 and negatives
      are out of range
- [x] C2 a line used twice → the later use dropped, the line stays with its first item
- [x] C3 non-consecutive lines → the item is split at each gap, fragments keeping section and
      kind; out-of-order numbers are sorted, not rejected
- [x] C4 a non-vocabulary "title" becomes an `other` item, **never disappears**; a title is
      settled *before* items are read, so no line is both
- [x] **C5 no line lost** — every non-empty input line lands in exactly one item or a title
- [x] Bullet marks `• · - – — * ▪ ◦ 1. 1)` stripped from the first line only
- [x] Wrapped lines joined with a single space; internal whitespace collapsed
- [x] **P-RP-2 (property): item text is derivable from its source lines by bullet-strip and
      whitespace-collapse alone — no other character differs** *(PBT-02 round-trip)*
- [x] **P-RP-1 (property): for arbitrary text and arbitrary model output, no line is lost**
      *(PBT-03 invariant — the one that makes this feature safe to ship)*
- [x] P-RP-3, P-RP-4 as properties
- [x] P-RP-8: a line is a title only if §2.1 accepts it
- [x] (property) item text is never empty — RI-5 at the point it would be violated

**`CheckedGrouping` carries `from_model` and `from_leftover` separately.** §3's fallback
condition is "no items at all, or every item dropped by C1–C3", and C5 guarantees `items` is
never empty for non-empty input — so a count of items could never express it. Step 5 branches on
`from_model == 0`.

**One defect found and fixed — and the property that missed it widened.** A line that is nothing
but a bullet mark (`"• "`, `"1. "`) assembled to empty text, which fails `ResumeItem`'s RI-5
validator at commit: a 500 on a real resume containing a stray bullet line. 300 Hypothesis
examples did not find it, because free text generates that exact shape essentially never.
`strip_bullet_mark` now returns the line unchanged when stripping would empty it — the mark is
then that line's whole content, and C5 means the user sees it and can delete it. The strategy now
draws bullet marks explicitly, and there is a parametrised regression test. *A property is only
as good as the inputs it actually reaches* — worth remembering for Units 2 and 3.

*Covers*: business-logic-model.md §2, PBT-02, PBT-03.

---

### Step 5 — `parse_resume()` and the fallback

- [x] `backend/app/llm/prompts/resume.py` *(modify)* — `PARSE_SYSTEM`, `parse_prompt(text)`,
      `numbered_lines(text)`, `number_lines(lines)`, built with `wrap_untrusted("resume", …)`
- [x] `backend/app/services/resume.py` *(modify)* — `parse_resume(session, text, *, llm)`,
      `_fallback_items(session, lines)`

**Tests** — `backend/tests/unit/test_parse_resume.py` — 14 tests, all with `FakeLLMClient`
- [x] A clean grouping produces headings and bullets with the right entry IDs
- [x] `effort="medium"` is used (NFR-306) — asserted via `fake.calls()`
- [x] **Exactly one LLM call** per parse (NFR-405) — `len(fake.calls()) == 1`
- [x] **No retry on `LLMError`** — the fallback fires instead (Q2 = A)
- [x] Fallback: every non-empty line becomes its own `other` item, in document order (P-RP-5)
- [x] Fallback fires on empty `items`, and when C1–C3 drop every item
- [x] Missed lines alone are **not** a failure — they become `other` items and
      `grouping_failed` stays `False`
- [x] **NFR-106: no contact field reaches the prompt** — a resume with a contact block runs
      through `extract_contact_block()` first and `fake.calls()[0].user` contains none of the
      extracted values (P-RP-7)
- [x] The prompt wraps the resume in the `resume` tag and escapes `& < >`, and the text's own
      `</resume>` is neutralised so it cannot break out
- [x] The prompt numbers the *same* list the checks then run against
- [x] Empty text makes no LLM call at all

**`parse_resume` returns `(items, grouping_failed)`.** The plan named only the item list, but §3's
notice is a second output of the same decision and the caller must store it on the session; a
service that returned only items would force the route to re-derive "did the fallback fire" from
the items' shape, which is exactly the kind of inference that goes stale.

**Numbering happens in `numbered_lines`, which both the prompt and the checks consume.** Blank
lines are dropped *before* numbering, so line 7 means the seventh line of content — asking a model
to skip gaps in a numbering it was handed is an error waiting to happen.

**One test expectation corrected (mine, not the code's).** The fallback test asserted raw lines;
the code correctly applies §2.1 text assembly on that path too, so `"• Cleaned…"` becomes
`"Cleaned…"`. Keeping the mark would print it twice on export, FR-803 supplying its own.

*Covers*: FR-120, business-logic-model.md §2–§3, NFR-106, NFR-306, NFR-405.

---

### Step 6 — Corrections (FR-130, FR-134)

- [x] `backend/app/services/resume.py` *(modify)* — `apply_corrections(session, edits)` with
      `edit`, `section`, `merge`, `split`, `delete`, `move`; message constants defined once

**Tests** — `backend/tests/unit/test_resume_corrections.py` — 35 tests
- [x] Edit keeps the ID; merge retires both and mints one; split retires one and mints per
      fragment; delete retires (Foundation `business-rules.md` §4)
- [x] Cross-entry merge → 422 with Foundation's exact message
- [x] Heading/bullet merge → 422 with Foundation's exact message
- [x] **Move: the bullet takes the destination entry's section** (RI-4, team correction 2)
- [x] Move: old ID retired, one new ID minted under the destination, **text unchanged** (P-RP-6)
- [x] Move of a heading → 422; move to a dead entry → 422; move to an entry whose heading was
      deleted in an earlier edit of the same batch → 422
- [x] **Section change on a heading applies to the whole entry**
- [x] **Section change on a bullet with an `entry_id` → 422**
- [x] Section change on an entry-less item succeeds, and does **not** rewrite its ID prefix —
      the prefix records where an item was born, not where it is now
- [x] Every correction calls `mark_dependents_stale(changed="resume")` — parametrised over all
      six operations
- [x] P-RP-9 after any sequence of corrections: RI-4 still holds
- [x] RI-3 / P-ID-2 as a property: live IDs unique, and disjoint from the retired set
- [x] RI-1 as a property: every heading still has an `entry_id`
- [x] An edit naming an item deleted earlier **in the same batch** is rejected — each edit is
      validated against the list as it stands when *it* runs

**One rule added, and it came from a property.** Foundation's §4 table says nothing about a merge
naming the same item twice, and the first implementation crashed with an `IndexError` on
`["skl1", "skl1"]` — a **500 from a request the schema accepts**. No example test would have found
it; `test_ri_1_every_heading_still_has_an_entry_id` did, on its first run. Now a 422: *"Select two
different bullets to merge."* Recorded in Unit 5's `business-rules.md` §4 rather than by editing
Foundation's approved table, because it **adds** to that table rather than contradicting it —
**flagged for the team's confirmation** in the final report.

**One test-side error of mine**: `SessionState.retired_ids` is a property, which I called. The
code was correct.

*Covers*: US-RESUME-02 AC 2, 3, 7, 8; FR-130, FR-131, FR-134.

---

### Step 7 — Re-submission and contact saving

- [x] `backend/app/services/resume.py` *(modify)* —
      `replace_resume(session, items, contact, *, grouping_failed=False)`,
      `save_contact(session, update)`

**Tests** — `backend/tests/unit/test_resume_replace.py` — 13 tests
- [x] A second submission **replaces** items, it does not append
- [x] **Every old ID is retired** (P-RP-11, RI-3) — a stale citation then fails FR-423 loudly
- [x] `mark_dependents_stale(changed="resume")` fires
- [x] Only *generated* results are marked (FR-903.2)
- [x] **P-RP-12: saving contact changes no staleness flag** — as a property over every
      combination of contact fields, not just one
- [x] Clearing the name blocks export immediately via `export_block_reasons()`, with no flag
- [x] A partial `ContactUpdate` leaves unset fields alone, and an explicit `None` *does* clear —
      unset and explicitly-null are different, or a user could never clear their own email
- [x] `grouping_failed` is recorded on submission and cleared by the next one
- [x] The contact block is replaced on re-submission, and `links` are replaced rather than merged

**`replace_resume` takes `grouping_failed`.** Addition 1 of the code-plan approval put the flag on
the session; the value is decided by `parse_resume` and committed by `replace_resume`, so it
belongs in the same call rather than in a separate assignment the route could forget.

**`save_contact` uses `exclude_unset=True`.** A field the panel did not send is a field the user
did not touch; without it, saving an edited phone number would blank the name. An explicitly-sent
`None` still clears, which is the distinction `exclude_unset` preserves and `exclude_none` would
have destroyed.

**One test-side error of mine**: `SessionState.stale_flags` is a property returning `StaleFlags`,
not a callable returning a dict. Same class of mistake as Step 6's `retired_ids`.

*Covers*: FR-133, FR-903, business-logic-model.md §5.

---

### Step 8 — API layer

- [x] `backend/app/api/resume.py` *(new)* — the three routes, using `mutating_session` for all
      three (contact included: it writes, and a write that skipped the lock could interleave
      with a resume replacement)
- [x] `backend/app/main.py` *(modify)* — register the router

**Tests** — `backend/tests/api/test_resume.py` — 25 tests
- [x] `POST .../resume` with multipart PDF → 200 and a `SessionStateResponse`
- [x] `POST .../resume` with multipart DOCX → 200
- [x] `POST .../resume` with pasted text → 200
- [x] Each intake rejection → **422 with the server's own message** (NFR-804)
- [x] Submitting neither a file nor text → 422; submitting both → 422
- [x] `PATCH .../items` applies a correction and returns the updated state; a move through the
      API takes the destination's section (RI-4); a rejected batch is 422 and changes nothing
- [x] A malformed edit is 422 from the schema (RP-4)
- [x] `PATCH .../contact` → 200, and `stale` is unchanged in the response
- [x] Clearing the name blocks export **in the same response**
- [x] Unknown `sid` → **404 on all three** (NFR-203)
- [x] A second concurrent mutation → **409 `SESSION_BUSY`** (NFR-310)
- [x] An `LLMError` surfaces as the fallback review, **not** a 502 (Q2 = A)
- [x] Security headers present on every response, including the 422s
- [x] `entries` is empty exactly when no heading exists (RP-7)
- [x] A second submission shares no item ID with the first

### Two defects found, one of them the kind only an API test can find

**1. `EntryRef.id` was the heading item's ID, not the entry's.** `entries()` returned `exp1.h`;
`_move()` matches `to_entry_id` against `item.entry_id`, which is `exp1`. **Every "Move to" the UI
offered would have failed 422 with "That heading no longer exists"** — the whole of FR-134, dead
on arrival, with both halves individually correct and individually tested. `test_store.py`'s own
Step 0 test *asserted the wrong value*, so it passed while encoding the bug.

Fixed in `store.entries()`, and `test_entries_lists_the_live_headings` plus
`test_every_entry_id_is_usable_as_a_move_destination` now assert the round trip: every value in
`entries` is fed back as a `to_entry_id` and must be accepted. **A test that asserts what the code
does rather than what the contract requires cannot fail.** Same class as the Unit 1 phone bug
(substring assertions) and the Step 4 bullet-mark defect (a property that never reached the
input).

**2. `apply_corrections` was not transactional.** The route cannot roll back a batch itself: each
edit is validated against the list as it stands when *it* runs (edit 2's legality can depend on
edit 1), so the batch cannot be checked up front. `_all_or_nothing` now restores items, ID
counters *and* the retired set — a rejected batch must consume no IDs, or a user who merges and
gets a 422 would see their next successful merge mint `exp1.b7` with b3–b6 retired against
nothing. Three tests (P6).

**Fixture note**: `make_pdf` maps typographic characters to latin-1 before writing, because
fpdf2's core fonts encode latin-1 only and a real resume contains `•`. This is a property of the
test fixture, not of extraction — pdfplumber reads whatever is on the page.

*Covers*: US-RESUME-01, US-RESUME-02; NFR-203, NFR-310, NFR-804.

---

### Step 9 — Frontend API layer

- [x] `frontend/src/api/types.ts` *(modify)* — `EntryRef`, `ItemOperation`, `ResumeItemEdit`,
      `ContactUpdate`, plus `entries` and `grouping_failed` on `SessionStateResponse`.
      No `ParsedResumeReview`: addition 1 of this approval replaced it with `SessionStateResponse`.
- [x] `frontend/src/api/client.ts` *(modify)* — `uploadResume`, `pasteResume`, `patchItems`,
      `patchContact`, and **the `FormData` Content-Type fix** (team addition 2): `request()`
      unconditionally set `Content-Type: application/json`, which breaks a multipart upload — the
      browser must set the header itself so it carries the boundary. The header is now omitted
      when the body is `FormData`

**Tests** — `frontend/src/api/client.test.ts` *(modify)* — 8 tests added, 23 in the file
- [x] `uploadResume` sends `FormData`, not JSON, carrying the `File` itself
- [x] `pasteResume` sends the text as `FormData` too, so the server has one code path
- [x] `patchItems` sends the edits as a JSON array
- [x] A 422 keeps the server's message (`CODES_WITH_OWN_MESSAGE`)
- [x] A 404 raises `SessionEndedError`
- [x] The 150 s timeout applies to the upload call
- [x] **A `FormData` body sends no `Content-Type` header** (team addition 2)
- [x] A JSON body still sends `Content-Type: application/json`

Two existing test factories needed `entries: []` and `grouping_failed: false` — `tsc` caught both
immediately, which is the reason `types.ts` is hand-written rather than inferred.

---

### Step 10 — Step 1 screen: `ResumeUpload` *(real, not a placeholder)*

- [x] `frontend/src/components/ResumeUpload.tsx` + `.module.css`

**Tests** — `frontend/src/components/ResumeUpload.test.tsx` — 13 tests
- [x] A file chosen → one `uploadResume` call, with the `File` itself
- [x] Text pasted → one `pasteResume` call
- [x] Both inputs disabled while busy; empty and whitespace-only text cannot be submitted
- [x] Both routes offered at once, not behind a toggle — a user whose PDF was rejected as a scan
      is told to paste instead, and that advice is useless if the paste box is two clicks away
- [x] The same file can be chosen twice after a failure (the input is cleared on change, or a
      user retrying would have to pick a *different* file to get any response)
- [x] Every field has an associated label (NFR-802)
- [x] Keyboard reachable in document order (NFR-801)
- [x] The character count is shown against the server's limit

P-RPF-4 (the server's 422 message rendered verbatim) is asserted in
`client.test.ts` and in `test_resume.py`, where the message is actually produced; the component
renders whatever `WizardShell` hands it, which Step 12 covers.

*Covers*: US-RESUME-01.

---

### Step 11 — Step 2 screens *(real, not placeholders)*

- [x] `frontend/src/components/ParsedResumeReview.tsx` + `.module.css`
- [x] `frontend/src/components/ContactPanel.tsx` + `.module.css` (FR-133)
- [x] `frontend/src/components/ReviewNotice.tsx` + `.module.css`
- [x] `frontend/src/components/ItemList.tsx` + `.module.css`
- [x] `frontend/src/components/ItemRow.tsx` + `.module.css`

**Tests** — `frontend/src/components/ParsedResumeReview.test.tsx` — 28 tests
- [x] **P-RPF-1: the notice renders on every visit**, parametrised over a full parse, a single
      item, no items at all, and a fallback
- [x] **P-RPF-2: the fallback message renders iff `grouping_failed`**, and *in addition* to the
      standing notice, not instead
- [x] **P-RPF-5: headings render above their own bullets**, in server order (AC 1) — asserted on
      `data-item-id`, and the order is never recomputed in the browser
- [x] **P-RPF-3: "Move to" options are `entries` minus the current entry**; an entry-less item
      is offered all of them
- [x] **P-RPF-8: no "Move to" control when `entries` is empty** (every fallback case), and none
      on a heading
- [x] The Move control sends the **entry id**, not the heading item id — the disagreement Step 8
      found server-side, now asserted from the browser's side too
- [x] **P-RPF-7: no section control on a bullet with an `entry_id`** (RI-4)
- [x] Section control **is** rendered on headings and entry-less items, and sends a `section` edit
- [x] Save appears only once the text has changed; edit, delete and split all send the right edit
- [x] Every control disabled while busy
- [x] `ContactPanel` pre-fills found fields and leaves missing ones empty (AC 4, 5), and renders
      a box for every field even when nothing was found
- [x] Editing a contact field and saving issues one `patchContact`
- [x] Links are taken one per line
- [x] Every control labelled (NFR-802) — visually-hidden labels carry the item's own text, so a
      screen reader hears *which* line each control belongs to

### Three defects found while writing these tests

**1 & 2 — two text boxes that could not be typed into.** Both had the same shape: the box's
`value` was derived from parsed state, so every render destroyed in-progress input.

- `ItemRow`'s split box used `value={fragments || item.text}`. Clearing it set `fragments` to
  `''`, and the next render put the original text straight back — **the box could not be
  cleared**. Now seeded on open.
- `ContactPanel`'s links box used `value={draft.links.join('\n')}`. A trailing newline was
  stripped on every render, so **the user could never start a second line**. The box now holds
  raw text and parses only on save.

**3 — `set-state-in-effect`, again.** ESLint rejected `useEffect(() => setDraft(contact), ...)`
in both `ContactPanel` and `ItemRow`. Replaced with React's documented render-time adjustment,
comparing the contact **by value** rather than by reference: every response is a fresh object, so
a reference check would have discarded a half-typed contact edit every time the user corrected an
item. This is the second time this rule has caught a real bug — the first was Unit 1's Retry
button.

*Covers*: US-RESUME-02 AC 1–9, FR-133, FR-134.

---

### Step 12 — Wire into the wizard, and the Continue gate

- [x] `frontend/src/components/WizardShell.tsx` *(modify)* — the real step 1 and step 2 bodies,
      routed by `currentStep`, plus `uploadResume`, `pasteResume`, `editItems`, `saveContact`
      (each hands `onMutate` an operation and nothing else) and `STEP_TITLES`
- [x] `frontend/src/state/reducer.ts` *(modify)* — **team addition 3**: `STEP_GATES` and
      `canAdvance(state)`, in **one place** so Units 2-6 add a row rather than scattering guards.
      Step 1 and step 2 both gate on `resume_items` being non-empty — the server's state is the
      only authority on whether a resume exists (P-FE-9), and the FR-120 fallback always produces
      at least one item, so a fallback parse correctly lets the user continue

**Tests** — `WizardShell.test.tsx` (+9, 25 in the file) and `reducer.test.ts` (+13)
- [x] Step 1 renders `ResumeUpload`; step 2 renders `ParsedResumeReview`
- [x] Pasting sends `FormData` with **no** `Content-Type`, asserted through the whole shell
- [x] The retry contract still holds for an upload failure (Unit 1's `lastAttempt`) — a 422 shows
      the server's own message, and Retry re-runs *the submission*, not the step save
- [x] No placeholder text on steps 1 and 2. It remains for steps 3–9, which belong to their own
      units — removing it there would leave those steps blank.
- [x] **P-RPF-9: Continue disabled on step 1 until a resume is submitted**
- [x] **P-RPF-10: Continue disabled on step 2 until there is at least one item**
- [x] **P-RPF-11: a step with no gate entry is never blocked** — asserted for every ungated step
      3–8, so Units 2-6 are unaffected until they add their own row
- [x] `canAdvance` blocks any gated step before the session has loaded, and blocks step 9, which
      has nowhere to advance to
- [x] `STEP_GATES` has exactly the two expected keys — a unit adding a guard elsewhere breaks this

**Six existing Foundation tests needed their fixture changed**, not their assertions: they used
Continue as the *vehicle* for testing step persistence, error display and retry, and with no
resume in the fixture the gate correctly refused to let them past step 1. The fixture now carries
a resume by default; the gate itself is tested explicitly, with an empty session.

---

### Step 13 — Documentation

- [x] `backend/README.md` *(modify)* — a full route table with owners, and the upload rules
- [x] `aidlc-docs/construction/resume-pipeline/code/code-summary.md` *(new)* — measured results,
      eleven defects, requirements implemented, extension compliance, six known gaps
- [x] `aidlc-docs/aidlc-state.md`, `audit.md` *(modify)*

---

### Step 13.5 — Manual walkthrough *(team's instruction, added 2026-12-16)*

- [x] Start the backend and the frontend, and go through steps 1 and 2 once by hand with
      **three inputs built from the made-up sample**: pasted text, a PDF, and a DOCX
- [x] Report anything that does not work, without smoothing it over — **three things did not
      work, and all three are reported**: a 401 from the key in `backend/.env`, an
      `AuthenticationError` escaping as a 500, and a duplicated sessionless log event

### Step 14 — One real API call *(the team's instruction)*

- [x] `backend/tests/eval/sample_resume.py` *(new)* — a **made-up** resume: fictional name,
      fictional university, fictional employers, invented numbers. No real person's data.
- [x] `backend/tests/eval/test_parse_smoke.py` *(new)* — marked `@pytest.mark.eval`, so it is
      **excluded from the default run** by `addopts = "-m 'not eval'"` and only runs on
      `uv run pytest -m eval`. **It fails today**: the key in `backend/.env` is rejected with
      `401 Invalid bearer token`. The failure is deliberate — see the note below.

What it does, exactly once:

1. Builds a real `LLMClient()`. The key comes from `backend/.env` via `app/config.py`, which
   already reads it through `python-dotenv` and overrides `Settings.__repr__` so the key cannot
   reach a log or a traceback.
2. Runs `extract_contact_block()` then **one** `parse_resume()` call against the real API.
3. Asserts the three team rules on genuine model output: **every item's text is copied from the
   resume**, **no line is lost**, and unplaceable lines are under `other`.
4. Reports: elapsed wall-clock **milliseconds**, the item count, the entry count, and whether
   the fallback fired.

**Key handling — absolute:**
- The file `backend/.env` is **never opened, never read, never printed** by me at any point.
- Nothing prints `settings.api_key`, `os.environ`, or any `Settings` instance.
- Output is limited to timings, counts, and pass/fail. No key, no key prefix, no key length.
- `.env` stays git-ignored; only `.env.example` with an empty value is committed.

**Honest scope limit**: one sample is a smoke check, **not** NFR-505. NFR-505 requires 8–10
resume/JD pairs reviewed manually, and that remains unmet and belongs to Build and Test. This step
must not be recorded as satisfying it.

*Covers*: a real end-to-end confirmation that FR-120 works against the actual API, and a first
measured latency figure for the NFR-404 budget.

---

## 4. Files: 31 new, 12 modified

| Area | New | Modified |
|---|---|---|
| Backend source | `models/parsing.py`, `services/resume.py`, `services/grouping.py`, `api/resume.py` | `models/resume.py`, `models/__init__.py`, `models/api.py`, `store.py`, `llm/prompts/resume.py`, `main.py`, `errors.py`\* |
| Backend tests | 7 files (Steps 1–8) | `test_design_contract.py`, `test_store.py` |
| Frontend source | 6 components + 6 CSS modules | `api/types.ts`, `api/client.ts`, `WizardShell.tsx`, `state/reducer.ts` |
| Frontend tests | 2 files | `client.test.ts`, `WizardShell.test.tsx` |
| Eval | `tests/eval/sample_resume.py`, `tests/eval/test_parse_smoke.py` | — |
| Docs | `resume-pipeline/code/code-summary.md` | `backend/README.md`, `aidlc-state.md`, `audit.md` |

\* only if a new error code proves genuinely necessary.

---

## 5. Gates after every step

`uv run pytest` · `uv run ruff check .` · `uv run ruff format --check .` · `uv run mypy app`
· `npm test` · `npm run lint` · `npx tsc --noEmit`

Coverage floor **80%** on `app/services` and `app/verification` (NFR-502). Commit and push after
each major step. Report **real** results, including anything that fails.

---

## 6. Standing Rule 1 — impact assessment

**Still no impact on `requirements.md` or `stories.md`** after the three team additions. All three
are implementation-level: a response-shape correction, an HTTP header fix, and a UI gate. None
adds or changes a requirement or an acceptance criterion. The Foundation **model** change is
approved by the team and documented in Foundation's `domain-entities.md` §6.1 and
`business-logic-model.md` §1.

**Original assessment:** FR-134 and the FR-114 amendment were applied
and approved at the Functional Design gate; this plan implements what those documents already say
and introduces no new requirement. Should generation reveal a genuine gap, Standing Rule 1 applies
and I will stop and prompt before changing either document.

---

## 7. Risks

| Risk | Handling |
|---|---|
| The model returns indices that do not survive C1–C5 on a real resume (Step 14) | That is the fallback path working, not a failure. It will be reported with the measured numbers, not hidden |
| A Foundation contract looks wrong mid-generation | **Stop and report.** Unit 1 is approved; five units depend on it |
| The closed title vocabulary mis-files an unusual heading | Accepted at the design gate: the cost is a re-labelled item, never lost content |
| Real latency exceeds the NFR-404 budget | Step 14 measures it. A number that is bad is still the point of measuring |


---

## 8. Team additions, 2026-12-16 — all three verified against the code

| # | Claim | Verified | Applied in |
|---|---|---|---|
| 1 | `onMutate` stores everything as `SessionStateResponse`; the new routes returned `ParsedResumeReview`; `GET` carries neither `entries` nor `grouping_failed`, so a reload loses them | **Confirmed.** `WizardShell.tsx:31` dispatches `session-loaded` with whatever the operation returns, and `AppState.session` is typed `SessionStateResponse`. `models/api.py:31-45` has neither field | **Step 0** (new), Foundation `domain-entities.md` §6.1, `business-logic-model.md` §1, Unit 5 `domain-entities.md` §3 |
| 2 | `request()` always sends `Content-Type: application/json`, breaking multipart | **Confirmed.** `client.ts:58` sets it unconditionally; a `FormData` body needs the browser to set the header so it carries the multipart boundary | **Step 9** |
| 3 | Continue is not gated on content | **Confirmed.** `WizardShell.tsx` passes `canGoNext={step < TOTAL_STEPS}` — purely positional | **Step 12**, Unit 5 `frontend-components.md` §5 |

Addition 1 is the one that would have been hardest to find later: nothing errors, nothing logs, and
the symptom is a user reloading step 2 to find the fallback warning gone and the Move control
missing.


---

## 7. Outcome (added 2026-12-16T20:17:41Z, after execution)

All 14 steps executed without stopping. No conflict with an approved document was hit; one rule
was **added** where Foundation's table was silent (the duplicate-merge 422), recorded in this
unit's own `business-rules.md` and flagged for confirmation rather than resolved unilaterally.

**The eval test fails on purpose, and that matters.** Without `assert not grouping_failed`, Step
14 would pass on a 401: the FR-120 fallback satisfies all three of the team's rules by
construction — every text copied, no line lost, everything under `other` — so a smoke check
asserting only those would report success while never reaching the model. That is the fourth
instance in this unit of *a test that asserts what the code does rather than what the contract
requires*, after the `EntryRef` mismatch, the bullet-mark property, and Unit 1's phone bug. The
assertion closes it, and the honest result is a red test.

Full measured results, the eleven defects, and the six known gaps are in
`aidlc-docs/construction/resume-pipeline/code/code-summary.md`.
