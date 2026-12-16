# Business Rules — Unit 2: JD & Matching

Only what is new to this unit. Foundation's rules on sessions, staleness, IDs, prompt wrapping
and error envelopes apply unchanged.

---

## 1. JD input validation (FR-113, FR-201, US-MATCH-01)

| # | Rule | Message to the user |
|---|---|---|
| J1 | Pasted text only; no URL, no file | "Please paste the job description text." |
| J2 | Not empty after stripping | "Please paste the job description." |
| J3 | At most 15,000 characters | Foundation's `validate_size()` message, unchanged |

J3 delegates to `validate_size("job_description", text)` rather than re-checking the number, so
the cap lives in one place (Cross-Unit Constraint 2). The browser may also check; the server
always does.

**No minimum length.** A short JD is a real JD. Unit 5 caps resume text below 200 characters
because a 50-character resume is a failed paste; a 50-character job ad is a terse job ad.

---

## 2. Requirement edits (FR-211, FR-212, US-MATCH-02)

| # | Rule | Message |
|---|---|---|
| R1 | `add` needs non-empty `text` | "Please type the requirement." |
| R2 | `edit` needs both `index` and non-empty `text` | "Please type the requirement." |
| R3 | `delete` needs `index` | — (shape error, 422) |
| R4 | `index` must be in range | "That requirement no longer exists. Please reload." |
| R5 | The list may not exceed 20 after edits | "You can keep up to 20 requirements." |
| R6 | The list may not be emptied | "Keep at least one requirement to match against." |
| R7 | A requirement is at most **300 characters** | "Please keep each requirement under 300 characters." |
| R8 | An edit may not create a **duplicate** requirement | "You already have that requirement." |

**All-or-nothing.** A batch of edits either applies completely or not at all, restoring
`requirements`, `matches`, `questions` and the retired set on any failure. This is Unit 5's
`_all_or_nothing` rule applied here, and for the same reason: a half-applied batch leaves a list
the user did not ask for and cannot see.

### R9 — every index in a batch refers to the pre-batch list (correction 4)

```
edits   = [delete(index=0), delete(index=1)]
before  = ["Python", "SQL", "Docker"]
after   = ["Docker"]              # both named rows removed
NOT       ["SQL"]                 # what sequential application gives
```

Applying edits one after another against a shrinking list makes the second index mean something
the user never selected: after `delete(0)`, index 1 is "Docker", not the "SQL" they ticked. The
browser sent two row positions as the user saw them, and both must resolve against that list.

**Implementation**: resolve every `index` against the original list first, then apply. Deletes
are collected as a set of original positions and removed in one pass; edits write to their
original position; adds append afterwards, so an add can never shift an index that a delete or
edit still needs.

**Required test** (correction 4 asks for it by name): *two deletes in one batch remove both
named rows.* It fails under sequential application, which is the whole point.

### R8's reason — matches and facts are keyed by text (correction 5)

Two identical requirements would produce two rows the checklist cannot tell apart, one
`ConfirmedFact.requirement` matching both (correction 1's lookup returns the first), and an
ambiguous `already_confirmed()` test. Rejecting the duplicate at the edit is the only place this
is cheap; afterwards it is unrepairable without asking the user which row they meant.

Compared case-insensitively on collapsed whitespace, the same comparison E2 uses at extraction,
so a duplicate cannot enter by either door.

**Every edit resets matching** (FR-212), per §4 of `business-logic-model.md`. The approved
`component-methods.md` settles this as *mark stale, user re-runs* rather than re-running
automatically — a silent LLM call on every keystroke-level edit is both expensive and
surprising.

---

## 3. Extraction output (FR-210, decision 1)

| # | Rule | On failure |
|---|---|---|
| E1 | Each requirement is non-empty after stripping | dropped |
| E2 | Duplicates, compared case-insensitively on collapsed whitespace, are dropped | the later one is dropped |
| E3 | At most 20 survive, in returned order | the tail is truncated, `truncated=True` logged |
| E4 | The returned order is preserved exactly | — |
| E5 | Each is at most **300 characters** (R7, SECURITY-05) | truncated at 300 |

E5 truncates rather than dropping, unlike E1 and E2. A 400-character "requirement" is a
paragraph the model failed to split, and its first 300 characters still name the thing being
asked for; dropping it would lose a requirement outright, which M5 cannot repair because the
requirement would never enter the list.

E2 exists because a JD that says "Python" in the requirements list and again in the
responsibilities list will otherwise produce two identical rows the user has to delete twice.

E4 is a rule, not a note: the model is asked for most-emphasised-first and that ordering is the
only emphasis signal FR-310 has. Any sort applied later silently discards it.

---

## 4. Matching output — M1 to M5 (FR-220–224, decision 2)

Full table in `business-logic-model.md` §2. The normalisation M4 performs:

| Model returned | Becomes | Why |
|---|---|---|
| `found` + ≥1 live evidence ID | unchanged | the normal case |
| `found` + no evidence | **`needs_confirmation`** + no evidence | decision 2. The model believes it matches but cannot cite it, which is exactly what needs_confirmation means |
| `found` + only unknown IDs | **`needs_confirmation`** + no evidence | M3 drops the IDs first, so this arrives at the row above. See §5 |
| `needs_confirmation` + any live evidence | unchanged | FR-222 permits partial evidence; the UI labels it "partial evidence" |
| `not_found` + any evidence | `not_found` + **no evidence** | decision 2. A gap with citations is a contradiction |
| a requirement with no match at all | `not_found` + no evidence | M5, decision 2's "None may be lost" |

**Required tests**, each named because each is a case the model has a real chance of producing:

| Required test | Why it exists |
|---|---|
| `found` with `evidence_ids=[]` → `needs_confirmation` | the single most likely model error, and the FR-223 invariant that would otherwise raise at construction |
| `not_found` with `evidence_ids=["exp1.b1"]` → evidence stripped | the mirror case |
| a requirement number the model never mentioned → `not_found` | MI-1, and the check that makes the checklist trustworthy |
| requirement number `99` with 4 requirements → dropped, then `not_found` via M5 | M1 hands off to M5 rather than losing the requirement |
| the same requirement number twice → the later dropped | M2 |
| `evidence_ids=["exp9.b9"]`, not in the session → dropped | MI-4 |

---

## 5. F4 — `drop_unsupported_matches()` is deleted (team's decision, 2026-12-16T21:00:30Z)

Foundation built `verification/matching.py::drop_unsupported_matches()`, whose docstring said an
unresolvable citation "becomes `not_found` with no evidence". Team decision 2 says a `found`
without evidence becomes `needs_confirmation`. For a `found` whose evidence IDs *all* fail to
resolve, those gave different answers.

**Resolved in favour of decision 2, and the function is now deleted** along with its five tests,
on the team's instruction that no unit needs it. Unit 2 composes `find_invalid_evidence()` with
its own M3 and M4 instead.

Why decision 2 wins on the merits, not just by authority:

1. It is written as an ordered pipeline — "Code drops unknown IDs. `found` without evidence
   becomes needs_confirmation" — and reading it in order produces `needs_confirmation`.
2. **The safety property the deleted docstring protected is preserved.** No `found` the user
   cannot verify ever reaches them: after M3, a surviving `found` has at least one real evidence
   ID, and one that does not has already been downgraded. Only the *label* differs.
3. `needs_confirmation` is the label that generates a question (MI-5). Under the old mapping the
   user was told "not found" and never asked; now they are asked. For a requirement the model
   believed was met, being asked is plainly better.

`find_invalid_evidence()` and `verify_match_evidence()` remain and are both used: the first
feeds M3, the second is M4's final gate before a `RequirementMatch` is constructed.
`component-methods.md` §`app/verification/matching.py` is updated to drop the deleted signature.

---

## 6. Answering (FR-320–321, decision 4)

| # | Rule | Message |
|---|---|---|
| A1 | `qid` must name a live question | "That question is no longer available. Please reload." |
| A2 | A question may be answered once; re-answering is rejected | "You have already answered that question." |
| A3 | `answer` must be non-empty after stripping, when the outcome is an answer | "Please type your answer, or choose No." |
| A4 | The answer is stored **byte-identically** | — |
| A5 | `no` and `skip` carry no answer text | — (shape error, 422) |
| A6 | An answer is at most **1,000 characters** (SECURITY-05), enforced by `AnswerInput.answer`'s `max_length`; the screen disables Save past 1,000 with a live count | Generic validation 422; the screen cannot send it. *(Friendly message removed 2026-12-16 after Unit 3 approval: it could never be reached, as with Unit 3's E3 and C2.)* |

A4 is Foundation's `create_confirmed_fact()` contract and is restated here because it is the
whole point of the feature: a fact edited on the way in is no longer the user's own words.

**A2 is deliberately strict.** Allowing a re-answer would mean either a second
`ConfirmedFact` for the same question — two facts the export cannot choose between — or
mutating a stored fact, which A4 forbids. The user can add further detail through the FR-330
facts route on the suggestions screen.

### Known limitation — a submitted answer cannot be changed (correction 8)

**Recorded, accepted, and not fixed in this unit.** Once the user submits an answer, A2 and A4
together mean there is no way to correct a typo, reword it, or withdraw it. Pasting a new JD
does not help: facts survive that too (decision 6).

The workaround is partial: the user can add a further fact through the FR-330 route on the
suggestions screen, so a *clarification* is possible, but the original text stays and both
facts go to the export.

Editing would need either fact mutation — which contradicts A4, the verbatim guarantee that is
the whole reason facts are trustworthy — or fact deletion, which nothing in the current design
supports and which would strand any suggestion already verified against it. Both are real
designs; neither is small, and neither was asked for. The step 6 screen therefore warns before
the first submit (`frontend-components.md` §2, step 6) rather than pretending the action is
reversible. Carried into `code-summary.md` as a known gap.

---

## 7. What this unit never does

Stated because each was a plausible reading of the stories:

- **Never changes a match status from an answer** (decision 5, P-JD-11). The status
  describes the resume, not the conversation.
- **Never re-extracts requirements during matching.** The user-edited list is authoritative
  (FR-211); re-extraction would silently discard their edits.
- **Never asks a question about a `found` requirement** (MI-5, Q4).
- **Never asks twice about a requirement that already has a confirmed fact** (MI-11,
  correction 2).
- **Never calls the LLM when there are no gaps** (correction 3).
- **Never deletes a confirmed fact**, including when the JD is replaced, when a requirement is
  edited, and when matching is re-run (decision 6, correction 2).
- **Never starts an LLM call from a screen-open effect** (correction 6) — every call is behind a
  button the user pressed.
- **Never sends requirements or confirmed facts to a prompt unwrapped** (correction 7).
- **Never puts JD or resume text in a log** (NFR-103, SECURITY-03).
- **Never sends contact details to a prompt.** There is no `UntrustedTag` for them, so this is
  structural rather than remembered (NFR-106).
