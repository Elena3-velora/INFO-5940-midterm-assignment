# Business Rules: Unit 1 — Foundation

**Stage**: CONSTRUCTION — Functional Design (Part 2)
**Unit**: Unit 1 — Foundation (build position 1 of 6)
**Owner**: Linghui Zhou
**Date**: 2026-12-16

The deterministic rules. Everything here is testable without an LLM, and most of it is the
enforcement half of PR-1: *the LLM proposes, deterministic code verifies.*

---

## 1. `verify_suggestion()` — the verification gate (FR-420)

```python
def verify_suggestion(proposed: str, source_ids: list[str], known: dict[str, str]) -> list[str]:
    if not source_ids or any(sid not in known for sid in source_ids):
        return ["invalid_source_ids"]                              # FR-423 — short-circuits
    sources = [known[sid] for sid in source_ids]
    return (
        [f"unsupported_number:{n}" for n in find_unsupported_numbers(proposed, sources)]
        + [f"verb_inflation:{v}" for v in find_verb_inflation(proposed, sources)]
    )
```

`known` maps ID to text for **every live `ResumeItem` (headings included) and every
`ConfirmedFact`**. Headings are in `known` because a bullet rewrite may legitimately cite its own
entry's job title as the source of a seniority claim.

`invalid_source_ids` short-circuits: with no resolvable source there is nothing to check the
numbers and verbs against, and a flag list claiming otherwise would be misleading.

An empty list means the suggestion passed. Every non-empty result has a consequence:

| Flag | Consequence | Source |
|---|---|---|
| `invalid_source_ids` | **Dropped** from the batch; counted in `withheld_count`; text never shown | FR-430 |
| `unsupported_number:<n>` | **Shown with a warning badge** naming the flag; **not acceptable as-is** | FR-431 |
| `verb_inflation:<v>` | Same as above | FR-431 |

A flagged suggestion becomes ordinary if re-verification clears every flag after the user
confirms a supporting fact (FR-432).

---

## 2. Number checking (Question 5 = D)

### The rule

A number in the proposed text is **supported** only if some cited source contains a numeric token
with **the same value and the same unit**. Anything else is flagged.

### Algorithm

**Amended 2026-12-16** to handle magnitude suffixes and multiplier units — see "The 10K gap"
below.

```
1. FIND each numeric core, scanning both sides, taking the LONGEST match at each position:
     a) optional "$", optional single space, then digits with "," and an optional ".fraction"
        SKIP any core immediately preceded by a letter  (B2B, H1B, v2 are not numbers)
     b) a WORD NUMBER, 1 to 99:
          units  one..nine
          ten, plus the teens eleven..nineteen
          tens   twenty, thirty, forty, fifty, sixty, seventy, eighty, ninety
          compounds <tens><sep><unit>, separator a hyphen or a single space
            -> ONE value: "twenty-five" and "twenty five" are both 25, never 20 and 5
        Longest match is what makes this work: at "twenty-five" the parser must take the
        compound, not stop at "twenty".
     c) the ARTICLE "a" or "an", but ONLY when immediately followed by a magnitude word
        (step 4), separator a space or a hyphen -> value 1
          "a million" -> 1,000,000;  "an hour" -> no token, hour is not a magnitude word

2. READ the SUFFIX: a run of letters immediately after the digits, with NO space.

3. CLASSIFY the suffix:
     exactly k | m | b (case-insensitive)  -> MULTIPLIER
         value *= 1_000 | 1_000_000 | 1_000_000_000
         unit still comes from "$" or a unit word
     any other non-empty run               -> that run, lowercased, IS the unit  (x, mb, gb)
     empty                                 -> continue to step 4

4. READ a MAGNITUDE WORD, if step 3 found no multiplier and no unit:
     separator: a single space OR a hyphen
     word (case-insensitive, optional trailing "s"):
         hundred -> 100 | thousand -> 1_000 | million -> 1_000_000 | billion -> 1_000_000_000
     applies after a digit core, after a word number 1..99, and after the article a/an
       "two hundred" -> 200;  "twenty-five million" -> 25,000,000;  "a thousand" -> 1,000
     AT MOST ONE multiplier per token: steps 3 and 4 are mutually exclusive.

5. READ a UNIT WORD, space allowed: %, percent, percentage, dollar, dollars, usd
     A unit word may follow a magnitude word  ("5 million dollars" -> currency).

6. NORMALIZE:
     value = float(digits, commas removed) x any multiplier     # 1,200 -> 1200.0; 10K -> 10000.0
     unit  = "percent"   if % / percent / percentage
             "currency"  if $ / dollar / dollars / usd
             <suffix>    if step 3 produced one                 # "x", "mb", ...
             "bare"      otherwise
     word numbers one..ten -> their digit value, unit "bare"

7. For each proposed token, flag it unless some source token has
     the SAME value AND the SAME unit.

8. Emit "unsupported_number:<surface>" using the surface form as written in the proposal.
```

### The 10K gap (amendment, 2026-12-16)

The rule as first approved tokenized `10K users` as the value **10**, so a source reading
`10 teams` — also bare 10 — **supported it**. An invented order of magnitude passed verification
clean. `10K`, `$5M` and `3x` are ordinary resume-bullet numbers, so this was not a corner case.

The fix has three parts, and each closes a different hole:

| Part | Closes |
|---|---|
| **K, M, B multiply the value** | `10K` is 10,000, not 10, so `10 teams` no longer supports it. It also means `10K` **is** supported by `10,000` and `1.2K` by `1,200` — the symmetry works in both directions. |
| **Any other adjacent letter run becomes the unit** | `3x` is `(3, "x")`, distinct from bare `3`. The team named `x`; stating it as "any adjacent run" also covers `5MB`, `2TB` and the rest of the family in one rule rather than enumerating units forever. |
| **A letter immediately before the digits suppresses the token** | `B2B` would otherwise read as 2,000,000,000, and `H1B` as 1,000,000,000. Neither is a metric. |

| Part 3 is the one that was not asked for. Without it, part 1 creates a new false positive while
fixing a false negative: adding `B2B` to a bullet would emit
`unsupported_number:2B`. Flagged here rather than left to be discovered in testing.

### The spelled-out magnitude gap (second amendment, 2026-12-16)

The first amendment closed the letter-suffix form and left the **written-out** form open:
`10 million users` still read as bare **10**, so `10 teams` supported it, and `$5 million` was
supported by a bare `$5`. Same defect, same consequence, different spelling.

**`hundred`, `thousand`, `million` and `billion` are multipliers** (step 4 above), after a digit
core or a word number, separated by a space or a hyphen. So `$5 million` normalizes identically
to `$5M`, and `two hundred` to `200`.

Two design points the rule had to settle, neither of them asked:

- **At most one multiplier per token.** Steps 3 and 4 are mutually exclusive, so `5K million`
  cannot compound into 5,000,000,000. There is no legitimate writing of a resume number that
  needs both forms at once.
- **A unit word may follow a magnitude word.** `5 million dollars` must normalize to
  `(5000000, currency)`, the same token as `$5 million` — otherwise the two spellings of one
  figure would not support each other, which is the bug this amendment exists to fix, inverted.

**Over-matching was the risk to guard against.** A hyphen separator is common in compound
adjectives: `10-person team`, `3-month internship`, `5-star rating`. None of those words is a
magnitude word, so each stays a bare number — required test 23 pins this.

### Word numbers 1 to 99 and the article rule (third amendment, 2026-12-16) — **residual closed**

The residual flagged by the second amendment is **fixed**. `twenty million users` and
`a million users` previously produced **no token at all**, so the checker could not flag either —
the under-flagging direction, and the same PR-1 exposure as the two reported defects.

Three additions, in step 1:

| Addition | Effect |
|---|---|
| **Word numbers 11 to 99** | `eleven` = 11, `ninety-nine` = 99 |
| **Compounds are one value** | `twenty-five` and `twenty five` are both **25, never 20 and 5** |
| **`a` / `an` before a magnitude word = 1** | `a million` = 1,000,000; `a hundred` = 100. The article is recognised **only** before a magnitude word, so `an hour` yields nothing |

**Longest match is load-bearing**, not an optimisation. A parser that scans left to right and
stops at the first match reads `twenty-five` as `twenty` (20), then `five` (5) — two tokens whose
values are both wrong, and neither of which is 25. Property P-NUM-19 states this directly.

The article rule is narrow on purpose. `a` is one of the commonest words in English; admitting it
as a number in any other position would produce a token in almost every sentence.

### Known limitations — the number rule as shipped for the MVP

**This is the final state of the rule for the MVP** (team instruction, 2026-12-16). What follows
is every limit known at that point. The **direction** column is the one that matters:

- **Over-flag** is safe. FR-431 shows the suggestion with a warning badge and requires the user to
  edit it, or confirm it with a supporting detail that is re-checked (FR-432), before accepting.
  The cost is an unnecessary edit or confirmation. *(Clarified 2026-12-17.)*
- **Under-flag** is unsafe. The number reaches the user as a clean suggestion, which is the PR-1
  failure all three reported defects shared.

| # | Limitation | Example | Direction |
|---|---|---|---|
| L-1 | **Additive chains are not parsed.** A magnitude word multiplies one preceding number; it does not sum a following one | `two hundred fifty` → tokens 200 and 50, not 250 | **Over-flag** |
| L-2 | **Word numbers above 99 only via a magnitude word** | `one hundred twenty-three` → 100 and 23 (see L-1) | **Over-flag** |
| L-3 | **Ordinal suffixes become units** | `3rd` → `(3, "rd")`, so it does not match a bare `3`. Two identical spellings still match each other | **Over-flag** |
| L-4 | **Ranges lose the shared magnitude** | `5-10 million` → 5 and 10,000,000; the 5 is not read as 5,000,000 | **Over-flag** |
| L-5 | **Written decimals are not composed** | `two point five` → 2 and 5, not 2.5 | **Over-flag** |
| L-6 | **Misspelled number words are invisible** | `fourty`, `milion` → no token | **UNDER-FLAG** |
| L-7 | **European decimal notation is misread** | `1.200` meaning 1,200 parses as 1.2, which a source `1.2` would then support | **UNDER-FLAG** |
| L-8 | **Only `$` is a currency sign** | `€5` or `£5` → `(5, bare)`, which a source `5 teams` would support | **UNDER-FLAG** |
| L-9 | **`one` is read as a number in prose** | `one of three teams` → tokens 1 and 3 | **Over-flag** |

Six of the nine over-flag, which is the correct failure direction and costs the user an edit.

**The three under-flagging limits are the ones that carry PR-1 risk**, and all three are narrow:
L-6 requires a misspelling, and L-7 and L-8 both require non-US notation in a product whose
stated market is North America (`vision.md`). None is a silent failure of the common path —
`10K`, `$5M`, `10 million`, `twenty-five` and `$5 million` are all handled correctly.

**Residual risk accepted**: all nine are left as-is for the MVP at the team's instruction. L-6,
L-7 and L-8 are the ones to fix first if the rule is revisited, in that order.

### Every named case, each a required test

The first six were named by the team on answering Question 5; the rest on 2026-12-16 with the
amendment.

| Proposed | Source | Result | Why |
|---|---|---|---|
| `1,200` | `1200` | **supported** | Both `(1200.0, bare)` |
| `40%` | `40 percent` | **supported** | Both `(40.0, percent)` |
| `40%` | `40 users` | **FLAGGED** | `(40.0, percent)` vs `(40.0, bare)` — unit differs |
| `5` | `15%` | **FLAGGED** | Tokenizing yields `(15.0, percent)`; there is no `5` token |
| `three` | `3` | **supported** | Word numbers one to ten normalize to digits |
| `40.5` | `about 40` | **FLAGGED** | `40.5 != 40.0` |
| `10K` | `10,000` | **supported** | Both `(10000.0, bare)` — the multiplier resolves |
| `10K` | `10 teams` | **FLAGGED** | `(10000.0, bare)` vs `(10.0, bare)` — **the reported gap** |
| `$5M` | `$5,000,000` | **supported** | Both `(5000000.0, currency)` |
| `$5M` | `5,000,000` | **FLAGGED** | Currency vs bare — the existing unit rule, unchanged |
| `3x` | `3` | **FLAGGED** | `(3.0, "x")` vs `(3.0, bare)` — `x` is its own unit |
| `3x` | `3x faster` | **supported** | Both `(3.0, "x")` |
| `5MB` | `5 teams` | **FLAGGED** | `(5.0, "mb")` vs `(5.0, bare)` — generalized suffix rule |
| `B2B` | *(anything)* | **no token** | A letter precedes the digits, so no number is read |
| `10 million` | `10,000,000` | **supported** | Both `(10000000.0, bare)` — magnitude word resolves |
| `10 million` | `10 teams` | **FLAGGED** | `(10000000.0, bare)` vs `(10.0, bare)` — **second reported gap** |
| `$5 million` | `$5M` | **supported** | Both `(5000000.0, currency)` — the two spellings agree |
| `$5 million` | `$5` | **FLAGGED** | `(5000000.0, currency)` vs `(5.0, currency)` |
| `two hundred` | `200` | **supported** | Word number x magnitude word |
| `two-hundred` | `200` | **supported** | Hyphen separator equals space |
| `5 million dollars` | `$5,000,000` | **supported** | Unit word after a magnitude word |
| `10-person team` | `10 people` | **supported** | `person` is not a magnitude word — both bare `10` |
| `eleven` | `11` | **supported** | Word numbers 11 to 99 |
| `twenty-five` | `25` | **supported** | Compound as one value |
| `twenty five` | `25` | **supported** | Space separator equals hyphen |
| `twenty-five` | `20 teams and 5 projects` | **FLAGGED** | 25 is not 20, and not 5 — the compound is **one** token |
| `ninety-nine` | `99` | **supported** | Top of the word-number range |
| `twenty-five million` | `25,000,000` | **supported** | Word number x magnitude word |
| `a million` | `1,000,000` | **supported** | Article before a magnitude word |
| `a hundred` | `100` | **supported** | Same rule, smaller magnitude |
| `an hour` | *(anything)* | **no token** | `hour` is not a magnitude word — the article rule stays narrow |
| `two hundred fifty` | `250` | **FLAGGED** | Known limitation L-1 — over-flags, which is the safe direction |

### Two things this rule deliberately does not do

**No substring matching.** The team's `5` / `15%` case is the reason. `technical-environment.md`
§9's reference `find_unsupported_numbers` tests `n not in source_text`, which treats `15%` as
containing `5` and would let a fabricated number pass. **§9's version is superseded**; a note
saying so has been added to §9 itself so nobody later "restores" it.

**No no-new-precision rule.** The plan recommended adding one (option C). The team declined,
correctly: exact value comparison already flags `40.5` against a source of `40`, so the extra
rule would only fire where the plain rule fires anyway.

Option C also had a defect the team caught — it strips the `%` sign before comparing, which would
let a fabricated percentage be "supported" by an unrelated bare number. Preserving the unit is
what closes that hole.

### Accepted over-flagging

A bare number is not supported by a currency amount: source `$5,000`, proposal `5,000 students`
is flagged. This is intentional. The consequence of over-flagging is FR-431's forced edit; the
consequence of under-flagging is a fabricated figure in a resume a student sends to an employer.
These costs are not symmetric.

---

## 3. Verb inflation (Question 4 = A, modified)

### The rule

Flag any verb in the proposed text whose seniority level **exceeds** the highest level found
across the cited sources, with the source level floored at 1.

```python
source_level = max((max_level(s) for s in sources), default=0)
threshold    = max(source_level, 1)                    # the team's floor
flagged      = [w for w in words(proposed) if VERB_LEVEL.get(w, 0) > threshold]
```

The floor of 1 is what makes *"took part in" → "led"* flag: "took part in" contains no listed
verb, so its level is 0; the floor raises the threshold to 1; `led` at 3 exceeds it.

### The level map

Levels come from `technical-environment.md` §9 verbatim, **including `managed` at level 3** —
the plan's option A wrongly placed it at 2 — and were **extended on 2026-12-16** at the team's
instruction. Every lemma is expanded to its common inflected forms.

| Level | Lemma | Forms recognized |
|---|---|---|
| 1 | assist | assist, assists, assisting, assisted |
| 1 | participate | participate, participates, participating, participated |
| 1 | contribute | contribute, contributes, contributing, contributed |
| 1 | support | support, supports, supporting, supported |
| 1 | help | help, helps, helping, helped |
| 2 | build | build, builds, building, built |
| 2 | develop | develop, develops, developing, developed |
| 2 | create | create, creates, creating, created |
| 2 | implement | implement, implements, implementing, implemented |
| 2 | design | design, designs, designing, designed |
| 2 | **coordinate** | coordinate, coordinates, coordinating, coordinated |
| 2 | **write** *(added 2026-12-16, Unit 3 approval)* | write, writes, writing, wrote, written |
| 3 | lead | lead, leads, leading, led |
| 3 | manage | manage, manages, managing, managed |
| 3 | own | own, owns, owning, owned |
| 3 | direct | direct, directs, directing, directed |
| 3 | spearhead | spearhead, spearheads, spearheading, spearheaded |
| 3 | **found** | founds, founding, founded — **see the exclusion below** |
| 3 | **head** | head, heads, heading, headed |
| 3 | **oversee** | oversee, oversees, overseeing, oversaw, overseen |
| 3 | **orchestrate** | orchestrate, orchestrates, orchestrating, orchestrated |
| 3 | **establish** | establish, establishes, establishing, established |
| 3 | **drive** | drive, drives, driving, drove, driven |

Bold lemmas were added 2026-12-16. `technical-environment.md` §9's literal map has been updated
to match, and `test_flags_helped_to_founded` added to its test block as the team asked.

### One exclusion — **CONFIRMED by the team 2026-12-16**

**The bare form `found` is excluded from the map** (`founds`, `founding`, `founded` are in).

`found` is a homograph: it is the past tense of *find* far more often than it is the present of
*found*. "Found and fixed 12 data errors" is an ordinary resume bullet, and with `found` at
level 3 it would be flagged as inflation against any level-1 source — a false positive that
FR-431 converts into a forced edit of a sentence that was never a truthfulness problem.

Raised as a design decision rather than a team answer, and **confirmed**. The team's reason,
verbatim: *"We confirm excluding 'found' from the verb map, because 'Found and fixed' means
'find' far more often than 'found a company'."*

A residual, accepted: `heading` and `driving` have non-verb uses ("heading" as a section label,
"driving directions"). Both are level 3 and only flag when they exceed the source level, so the
exposure is much smaller than `found`'s, and neither is a common resume word in its non-verb
sense.

### Why tier comparison rather than literal-presence

Option B — flag any seniority verb not literally in a source — would flag an equal-seniority
synonym swap (`coordinated` → `organised`) as inflation. FR-431 then makes that suggestion
un-acceptable as-is, forcing the user to edit a rewrite that never overstated anything. Tier
comparison is also what FR-422 literally describes: *"verbs implying greater seniority than any
source verb."*

---

## 4. Resume item mutation rules (Question 1 = A, FR-130)

| Operation | Rule |
|---|---|
| **edit** | Text changes; **ID unchanged**; `entry_id`, `kind` and `section` unchanged |
| **merge** | Both input IDs retired; one new ID minted; the merged text is the inputs joined by a single space (merge applies to bullets only; heading lines are joined by ` | ` at parse time, Unit 5 `business-logic-model.md` §2.1, 2026-12-17) |
| **split** | Original ID retired; one new ID per fragment, in document order |
| **delete** | ID retired permanently |

### Rejections

| Condition | Error | Message |
|---|---|---|
| Merge where inputs have different `entry_id` | `InvalidInputError` 422 | "These bullets belong to different entries. A merged bullet has to sit under one heading — edit them separately, or move one first." |
| Merge where any input is `kind == "heading"` | `InvalidInputError` 422 | "A heading can't be merged with a bullet." |
| Any operation naming a retired or unknown ID | `InvalidInputError` 422 | "That item no longer exists. Refresh the page to see your current resume." |
| Delete of a heading whose entry still has bullets | `InvalidInputError` 422 | "Delete the bullets under this heading first, or delete the whole entry." |
| Edit producing empty text | `InvalidInputError` 422 | "An item can't be empty. Delete it instead." |

The cross-entry merge rejection is the team's decision, with their instruction to *"show the user
a clear message"*. The reason it must be rejected rather than resolved: under the immutable-ID
rule a merge mints exactly one new ID, and that item must belong to exactly one entry, so a
cross-entry merge has no well-defined `entry_id`.

The heading-delete rule exists to protect invariant RI-2 (one heading per entry) — deleting a
heading and leaving its bullets would produce an entry that cannot be printed under FR-803.

### After every mutation

```
1. Re-check RI-1 to RI-5 (domain-entities.md §2).
2. If matching has already run: session.mark_dependents_stale(changed="resume")   # FR-903
3. Retired IDs are added to session.retired_ids and never reused.
```

---

## 5. Staleness and export rules

| # | Rule | Source |
|---|---|---|
| S-1 | A changed resume or requirement list marks matches, suggestions and the cover letter out of date | FR-903 |
| S-2 | Once a cover letter exists, a changed suggestion decision or a new confirmed fact marks **only** the cover letter | FR-903.1 |
| S-3 | A result is marked only if it has actually been generated | FR-903.2 |
| S-4 | Export is blocked while any flag is stale | FR-904 |
| S-5 | Export is blocked while `contact.name` is blank | FR-133 |
| S-6 | Pending suggestions produce a **notice**, never a block | FR-808 |
| S-7 | Suggestions cannot be generated while matches are stale (409) | Q7 |
| S-8 | A cover letter cannot be generated while matches or suggestions are stale (409) | Q7 + team |
| S-9 | Regenerating suggestions resets every decision to `pending` | Q9 |

S-9's interaction with S-6 is deliberate and worth stating: a regeneration resets decisions, so a
user who exports immediately afterwards sees FR-808's "N suggestions have not been reviewed"
notice and exports original text for those lines (FR-412). They are informed, not stopped.

---

## 6. Session rules

| # | Rule | Source |
|---|---|---|
| X-1 | Sessions expire after 2 hours of inactivity | FR-103 |
| X-2 | Every successful `get()` refreshes `last_touched` | Q8 + team |
| X-3 | `expire_inactive()` runs at the start of every `create()` and `get()`; no background task | Q8 |
| X-4 | Unknown, mismatched or expired `sid` returns **404** on every route | NFR-203 |
| X-5 | Session IDs are `secrets.token_urlsafe(16)` | FR-101 |
| X-6 | Restarting the server clears everything | FR-103 |
| X-7 | **The frontend must not poll** any endpoint | Team, Q8 |

X-4 covers expired as well as unknown, so the API never distinguishes "wrong ID" from "ID that
used to exist" — which is also what keeps X-1 from leaking session history.

---

## 7. Privacy rules enforced in Foundation

| # | Rule | Source |
|---|---|---|
| V-1 | `ContactInfo` is never included in any LLM prompt | **NFR-106** |
| V-2 | Resume, JD and writing-sample text are wrapped by `wrap_untrusted()` in their own XML tag | NFR-206 |
| V-3 | Logs record session IDs, item IDs, character counts and timings only — never content | NFR-103 |
| V-4 | `print()` is prohibited for diagnostics | NFR-103 |
| V-5 | Uploads are read into `BytesIO` and never written to disk or temp files | FR-115, NFR-102 |
| V-6 | `sessionStorage` holds the session ID and nothing else | Q9 + team |
| ~~V-7~~ | *Writing sample rule — removed 2026-12-16 with FR-601 to FR-604 (writing style cut)* | — |

V-1 is enforced **by order of operations**, not by review: `extract_contact_block()` runs before
any text reaches the LLM, `ContactInfo` is not a parameter of any function in `app/llm/`, and
`wrap_untrusted()` has no tag that would accept it. Property P-CI-1 tests it from the other end,
by asserting no contact value appears in any prompt `FakeLLMClient` recorded.

---

## 8. Error-code vocabulary (Question 12 = A, corrected)

| Code | HTTP | Raised by | Message |
|---|---|---|---|
| `SESSION_NOT_FOUND` | 404 | `SessionStore.get()` | "Session not found or expired" |
| `LLM_UNAVAILABLE` | **502** | `LLMClient.structured()` | "We could not generate that. Please retry." |
| `INVALID_INPUT` | 422 | Validators, FR-130 rejections, FastAPI's `RequestValidationError` | Rule-specific, user-facing |
| `STALE_RESULT` | 409 | `require_fresh()` | "Regenerate {result} first" |
| `INTERNAL_ERROR` | 500 | Global fallback | "Something went wrong." |

Rules:

1. Every response body is `{"error": {"code": str, "message": str}}` — including FastAPI's own
   validation failures, which the handler remaps from `{"detail": [...]}`.
2. **No** stack traces, internal paths, framework versions, or provider detail reach a client
   (NFR-209). `INTERNAL_ERROR` carries a fixed string; the detail goes to the log, by ID.
3. `LLM_UNAVAILABLE`'s message is defined **once** and is identical at every step
   (US-FOUNDATION-04), and nothing partial is shown alongside it.
4. Slice-specific codes are `SCREAMING_SNAKE` subclasses of `StorywellError`
   (`UPLOAD_REJECTED`, `INVALID_SOURCE_IDS`, …).

---

## 9. Testable Properties (PBT-01, PBT-03)

### Number checking — **PBT-03 enforced**

| ID | Property |
|---|---|
| P-NUM-1 | For any proposal whose tokens are a subset of a source's tokens, the flag list is empty |
| P-NUM-2 | For any value `v` not present in any source, a proposal containing `v` is flagged |
| P-NUM-3 | Formatting is irrelevant: `1,200` / `1200` / `1200.0` compare equal |
| P-NUM-4 | Unit is never ignored: equal value, different unit, is always flagged |
| P-NUM-5 | No substring effect: for any digits `d`, a source containing `1d%` never supports bare `d` |
| P-NUM-6 | Word numbers one to ten are interchangeable with their digits, both directions |
| P-NUM-7 | The function is pure — same inputs, same output, no ordering dependence |
| P-NUM-8 | For any value `v` and suffix `K`/`M`/`B`, the token value is exactly `v x 10^3` / `10^6` / `10^9` |
| P-NUM-9 | For any non-zero `v`, a source containing bare `v` never supports a proposal of `vK`, `vM` or `vB` (**the reported gap, stated as a property**) |
| P-NUM-10 | For any `v`, `v` and `vx` never support each other — equal value, different unit |
| P-NUM-11 | For any digits preceded immediately by a letter, no token is produced (`B2B`, `H1B`, `v2`) |
| P-NUM-12 | Multiplier parsing is case-insensitive: `10k` and `10K` are the same token |
| P-NUM-13 | For any value `v`, `v million` and `vM` produce the identical token — likewise `thousand`/`K` and `billion`/`B` |
| P-NUM-14 | For any token, a space separator and a hyphen separator produce the identical token |
| P-NUM-15 | At most one multiplier applies per token — no letter suffix and magnitude word compound |
| P-NUM-16 | For any non-magnitude word following a number, the token stays bare (`10-person`, `3-month`) |
| P-NUM-17 | For any non-zero `v` and magnitude word `w`, a source containing bare `v` never supports `v w` (**the second reported gap, as a property**) |
| P-NUM-18 | For every word number 1 to 99, its token equals the token of its digits |
| P-NUM-19 | For any tens/unit compound, exactly **one** token is produced, equal to their sum — never two (**the longest-match requirement**) |
| P-NUM-20 | For any magnitude word `w`, `a w` and `an w` produce the token of `1 x w` |
| P-NUM-21 | For any word that is not a magnitude word, a preceding `a`/`an` produces no token |
| P-NUM-22 | For every word number 1 to 99 and magnitude word `w`, `n w` equals the digits of `n` times `w` |

### Verb inflation — **PBT-03 enforced**

| ID | Property |
|---|---|
| P-VRB-1 | For any proposal whose maximum verb level is at most the source maximum (floored at 1), the flag list is empty |
| P-VRB-2 | For any level-3 verb in a proposal whose sources contain no verb at all, it is flagged (the floor) |
| P-VRB-3 | Every inflected form of a lemma yields the same level |
| P-VRB-4 | A verb absent from the map never appears in a flag |
| P-VRB-5 | Case is irrelevant |

### Required example tests

Beyond the properties, these specific cases are required — the first six by the team's
instruction ("Add a test for each case"), the seventh by their verb-map instruction:

1. `1,200` supported by `1200`
2. `40%` supported by `40 percent`
3. `40%` **not** supported by `40 users`
4. `5` **not** supported by `15%`
5. `three` supported by `3`
6. `40.5` **not** supported by `about 40`
7. `helped` → `founded` is flagged (`test_flags_helped_to_founded`, added to
   `technical-environment.md` §9)

Added with the 2026-12-16 magnitude-suffix amendment, one per case as the team instructed:

8. `10K` supported by `10,000`
9. `10K` **not** supported by `10 teams` — the reported gap
10. `$5M` supported by `$5,000,000`
11. `$5M` **not** supported by `5,000,000` — currency unit preserved through the multiplier
12. `3x` **not** supported by `3`
13. `3x` supported by `3x faster`
14. `5MB` **not** supported by `5 teams` — the generalized suffix rule
15. `B2B` produces no numeric token

Added with the 2026-12-16 spelled-out magnitude amendment, one per case as the team instructed:

16. `10 million` supported by `10,000,000`
17. `10 million` **not** supported by `10 teams` — the second reported gap
18. `$5 million` supported by `$5M` — the two spellings of one figure agree
19. `$5 million` **not** supported by `$5`
20. `two hundred` supported by `200`
21. `two-hundred` supported by `200` — hyphen separator
22. `5 million dollars` supported by `$5,000,000` — unit word after a magnitude word
23. `10-person team` supported by `10 people` — guards against over-matching the hyphen form

Added with the 2026-12-16 word-number amendment, one per case as the team instructed:

24. `eleven` supported by `11`
25. `twenty-five` supported by `25`
26. `twenty five` supported by `25` — space separator
27. `ninety-nine` supported by `99`
28. `twenty-five` **not** supported by `20 teams and 5 projects` — **the compound-as-one-value
    guard**; this is the test that fails if longest match is not implemented
29. `twenty-five million` supported by `25,000,000`
30. `a million` supported by `1,000,000`
31. `a hundred` supported by `100`
32. `an hour` produces no numeric token — the article rule stays narrow
33. `two hundred fifty` **not** supported by `250` — pins known limitation L-1, so the behaviour
    is deliberate rather than discovered

### Source resolution

| ID | Property |
|---|---|
| P-SRC-1 | Empty `source_ids` always yields exactly `["invalid_source_ids"]` (FR-423) |
| P-SRC-2 | Any `source_id` absent from `known` yields exactly `["invalid_source_ids"]` |
| P-SRC-3 | `invalid_source_ids` is never returned together with another flag |
| P-SRC-4 | A **retired** ID is always absent from `known`, so a stale reference always fails (**the PR-1 property from Q1**) |

### Mutation rules

| ID | Property |
|---|---|
| P-MUT-1 | A cross-entry merge always raises, for any pair of items in different entries |
| P-MUT-2 | An operation naming a retired ID always raises |
| P-MUT-3 | For any operation sequence, invariants RI-1 to RI-5 hold afterwards |
| P-MUT-4 | Deleting a heading with surviving bullets always raises |
