# Business Logic Model — Unit 2: JD & Matching

**Unit**: `jd-matching` · **Owner**: Xinyi Wang · **Stories**: US-MATCH-01 … US-MATCH-05
**Wizard steps**: 3 JD input · 4 requirement review · 5 checklist · 6 follow-up questions

Most rules this unit needs are already in the Foundation documents. This document covers only
what is new: the three LLM flows, the deterministic checks on their output, and how a new JD
resets the slice.

---

## 1. The three flows

Each is **one LLM call** (team decision 1). None of them calls another.

| # | Flow | Call | Entered from | Effort |
|---|---|---|---|---|
| 1 | Extract requirements | `extract_requirements()` | step 3, on submit | `medium` |
| 2 | Match | `match_requirements()` | step 5, on open or re-run | `medium` |
| 3 | Generate questions | `generate_follow_up_questions()` | step 6, on open | `medium` |

`effort` follows the project rule: `medium` for extraction and matching, `high` only for
rewriting (Unit 3). Nothing here writes prose.

### 1.1 Extraction (FR-210, US-MATCH-01)

```
validate_jd_text(text)            # FR-113, 15,000 chars, via validate_size()
  -> llm.structured(ProposedRequirements)
  -> at most 20, in the order the model returned them
  -> session.requirements = [...]
```

**The order is the design.** The model is asked to return requirements **most emphasised
first**, and that order is carried unchanged into `session.requirements`. It is the only
ordering signal the slice has, and FR-310 spends it on question order — the most important gap
is asked first. Nothing re-sorts the list afterwards.

**At most 20.** A longer list is truncated, keeping the first 20. Truncation is a product
decision, not a safety one: 21 requirements is a checklist nobody reads.

### 1.2 Matching (FR-220–224, US-MATCH-03)

```
match_requirements(llm, items, facts, requirements, jd_text)
  -> llm.structured(ProposedMatches)      # numbers + status + evidence IDs
  -> apply_match_checks(...)              # M1-M5, below
  -> list[RequirementMatch]
```

`requirements` is the **user-edited** list and is authoritative (FR-211). It is never
re-extracted from `jd_text`; the JD is passed only as context for judging emphasis.

**Evidence may name a heading.** A degree or job title is often the only evidence a requirement
has (requirements.md §7.3). Headings are citable but never rewritable.

**Confirmed facts are eligible evidence.** A fact's ID is a live source ID, so a requirement
confirmed in an earlier session pass can match on the next run.

### 1.3 Questions (FR-301, FR-310–312, US-MATCH-04)

```
gaps = [r for r in requirements
        if match_status(r) in {needs_confirmation, not_found}
        and not already_confirmed(r)]          # correction 2

if not gaps:
    return []                                  # NO LLM CALL AT ALL
                                               # step 6 shows "No follow-up questions."

generate_follow_up_questions(llm, gaps)
  -> ONE call for all of them
  -> apply_question_checks(...)                # Q1-Q5, §2.2
  -> session.questions = [...], in requirement order
```

A `found` requirement never gets a question. There is nothing to ask: the evidence is already
in the resume.

**A requirement that already has a confirmed fact never gets a question again** (correction 2).
`already_confirmed(r)` is `any(f.requirement == r for f in session.facts)` — the same text key
the rest of the chain uses. Without this, a user who answers a question, edits one requirement,
and re-runs matching is asked the identical question a second time, having already answered it.
The fact survives (decision 6); the question that produced it does not, so the fact is the only
thing that can suppress the repeat.

**No gaps means no call** (correction 3). A resume that covers every requirement is the success
case, and spending an LLM call to be told there is nothing to ask is both slow and pointless.
Step 6 shows "No follow-up questions." and Continue is enabled.

**Rounds of 3 are a display rule, not a data rule** (FR-310). Every question is generated and
stored at once; the step 6 screen shows three at a time. This is why a reload keeps them
(decision 3) and why the round index needs no storage — the first round holding an unanswered
question is computed from the questions themselves.

---

## 2. Checks on the model's output

### 2.1 Matching — M1 to M5

PR-1 in this unit: **the LLM proposes requirement numbers, deterministic code verifies.** The
schema the model fills has **no requirement text field** — only a number — so the model cannot
restate, paraphrase or invent a requirement. The text always comes from `session.requirements`.
That absence is the enforcement mechanism, exactly as in Unit 5's `ProposedItem`.

Applied in this order. The order is team decision 2's own sentence order and it is load-bearing
(§5 of `business-rules.md` explains the one case where it decides the outcome).

| Check | Rule | On failure |
|---|---|---|
| **M1** | every requirement number is in range | the match is dropped |
| **M2** | each requirement number appears at most once | the later match is dropped |
| **M3** | every evidence ID resolves to a live item or fact | the unknown ID is dropped |
| **M4** | `found` implies evidence; `not_found` implies none | `found` with no evidence becomes `needs_confirmation`; evidence on a `not_found` is stripped |
| **M5** | every requirement has exactly one match | a requirement with none becomes `not_found` |

**M5 is the check that makes this feature safe to ship**, and it is the direct analogue of Unit
5's C5. A matching model that quietly omits a requirement produces a checklist the user reads as
complete. Decision 2's "None may be lost" is this row.

**M3's known IDs** are `{item.id for item in resume_items} | {fact.id for fact in facts}`.
Computed at check time from the live session, never trusted from the response.

**M1/M2 drop a match, never a requirement.** A dropped match leaves its requirement unmatched,
and M5 then gives it `not_found`. So M1 and M2 can never lose a requirement — they only ever
route it to M5.

### 2.2 Questions — Q1 to Q5 (correction 3)

The question call gets the same treatment as the matching call, and for the same reason: its
output decides what the user is asked about their own experience. `ProposedQuestion` likewise
carries a **number, not requirement text**.

| Check | Rule | On failure |
|---|---|---|
| **Q1** | the requirement number is in range | the question is dropped |
| **Q2** | each requirement number appears at most once | the later question is dropped |
| **Q3** | `question` is non-empty after stripping | the question is dropped |
| **Q4** | the requirement is a gap — `needs_confirmation` or `not_found`, and not already confirmed | the question is dropped |
| **Q5** | every gap has exactly one question | a gap with none gets the generated default |

**Q5's default is written by code, not by the model:**

```
"Do you have experience with this: {requirement}?"
```

It is deliberately flat. A model that failed to produce a question for a gap has already shown
it has nothing useful to say about that requirement, and a hand-written fallback that *sounded*
specific would be code putting words in the user's mouth — the thing PR-1 exists to prevent.
Asked plainly, the user can still answer it.

**Q5 is the question-side analogue of M5**, and it carries the same weight: a gap with no
question is a gap the user is never asked about, which silently becomes an unconfirmed
requirement under FR-312. The user would never know they were not asked.

**Q4 is what enforces MI-5 and correction 2.** The model is told which requirements are gaps,
but being told is not the same as being verified: a model that asks about a `found` requirement
would have the user justify something their resume already proves.

---

## 3. Recording an answer (FR-320–321, US-MATCH-05)

Three outcomes, all recorded on the question itself (decision 4):

| User action | `question.state` | `ConfirmedFact` | Match status |
|---|---|---|---|
| Types an answer | `answered` | **created**, verbatim, linked to the requirement | **unchanged** |
| Answers "no" | `no` | none | **unchanged** |
| Skips, or never reaches it | `skipped` / `unanswered` | none | **unchanged** |

**An answer never changes the match status** (decision 5). This is a truthfulness rule, not a
simplification: the status records what the *resume* shows, and an answer is not resume
content. Promoting `not_found` to `found` because the user said so would make the checklist
assert evidence that does not exist. The confirmation is shown **beside** the requirement as
"You confirmed", and the status stays as matched.

**"You confirmed" is read from `ConfirmedFact.requirement`, never from the question**
(correction 1). The questions are cleared and retired on a new JD or a requirement edit, while
the facts survive (decision 6), so a confirmation sourced from the question would vanish from
the checklist the moment matching was re-run — exactly when the user most needs to see what
they have already told us. The fact is the durable record; the question is not.

```
confirmation_for(match) = next(
    (f for f in session.facts if f.requirement == match.requirement), None
)
```

This is also why `ConfirmedFact.requirement` must exist at all: without it there is no way to
place a surviving fact beside its requirement once the question is gone.

Fact creation delegates to Foundation's `create_confirmed_fact()`, which stores the answer
byte-identically and marks dependents stale (FR-903.1). Unit 2 adds only the requirement link.

`unanswered` and `skipped` are distinct states with identical consequences (FR-312): neither
produces a fact, and neither is usable in the resume or cover letter. They are kept apart
because the step 6 screen needs to know what to show on return — a skipped question is done
with, an unanswered one is still waiting.

---

## 4. A new JD resets the slice (decision 6)

```
set_jd(session, jd_text, requirements):
    session.jd_text      = jd_text
    session.requirements = requirements     # replaced
    session.matches      = []               # cleared
    session.questions    = []               # cleared
    session.mark_dependents_stale(changed="requirements")
    # session.facts is NOT touched
```

**Confirmed facts survive.** A fact is the user's own words about their own experience; it does
not stop being true because they pasted a different job description. The questions that
produced them are gone, but each fact carries its question text, so nothing is orphaned.

**Retire the cleared IDs.** Question IDs from the previous JD are passed to
`session.retire_ids()`, so a stale browser tab cannot answer a question that no longer exists
and have it silently accepted (P-ID-2).

The same reset runs on an FR-211 requirement edit, minus the `jd_text` assignment — matching
that ran against the old list is meaningless against the new one. `mark_dependents_stale` only
marks results that were actually generated (FR-903.2), so a user who never ran matching is
never blocked by it.

### 4.1 A successful re-run of matching (correction 2)

```
match_requirements(...) succeeds:
    session.retire_ids({q.id for q in session.questions})
    session.questions = []                  # cleared
    session.matches   = new_matches         # replaced
    session.clear_stale("matches")          # this result is now fresh
    session.mark_dependents_stale(changed="matches")   # addition, 2026-12-16T21:10:10Z
    # session.facts is NOT touched
```

**A successful re-run marks suggestions and the cover letter stale** (team addition). They were
generated from the *previous* matches: a suggestion exists because a requirement was a gap, and
a cover letter was written against a particular set of found and missing requirements. New
matches make both of them descriptions of a state that no longer holds.

`changed="matches"` is a **new `ChangeKind`** whose targets are exactly
`{suggestions, cover_letter}` — deliberately **not** `matches` itself, which this very operation
just refreshed. Marking all three would leave the run marking its own output stale.

**Only results that exist are marked.** `mark_dependents_stale` intersects its targets with
`_generated` (FR-903.2), so a user who has never generated suggestions is never blocked by them.
This is the existing mechanism, not a new one; the addition supplies the target set.

The order is load-bearing: `clear_stale("matches")` first, then the marking. Reversing it would
work only by accident, since `matches` is absent from the target set — stating the order keeps
it correct if that set is ever widened.

**Questions are cleared on a successful re-run, not kept.** They were generated against the
previous match statuses; a requirement that was `not_found` and is now `found` would otherwise
keep a question that Q4 would reject if it were generated fresh. Clearing is the only state
that cannot be internally inconsistent.

**The facts stay, and they are what prevents the repeat question** (§1.3). So the user's answers
are never lost by re-running matching, and they are never asked for the same thing twice. The
two halves of correction 2 are one mechanism: clear the questions *because* the facts carry the
answers.

**Only on success.** A failed re-run leaves `matches` and `questions` exactly as they were
(§6), because destroying a good previous run on a 502 would punish the user for the model's
failure.

---

## 5. API surface owned by Unit 2

All six return `SessionStateResponse`, so the shell stores one shape and a reload through
`GET /api/sessions/{sid}` loses nothing. All use `mutating_session` for the per-session lock
(NFR-310). Unknown `sid` returns 404 (NFR-203).

| Method | Path | File | Purpose |
|---|---|---|---|
| POST | `/api/sessions/{sid}/jd` | `api/requirements.py` | FR-201, FR-210 — accept the JD and extract (flow 1) |
| PATCH | `/api/sessions/{sid}/requirements` | `api/requirements.py` | FR-211 — add, edit, delete |
| POST | `/api/sessions/{sid}/requirements/match` | `api/requirements.py` | FR-220–224 — run matching (flow 2). Clears `matches`, marks `suggestions` + `cover_letter` |
| POST | `/api/sessions/{sid}/questions` | `api/requirements.py` | FR-301 — generate questions (flow 3) |
| POST | `/api/sessions/{sid}/questions/{qid}/answer` | `api/requirements.py` | FR-320–321 — answer, "no", or skip |
| POST | `/api/sessions/{sid}/facts` | `api/facts.py` | FR-330 — shared with Unit 3, uses Foundation's service unchanged |

`/requirements/match` and `/facts` are the two `components.md` names. The other four are new
and follow the Foundation precedent that the endpoint sketch "may be refined" — the sketch
contained no JD, requirement-edit or question routes at all.

**Why `/questions/{qid}/answer` is separate from `/facts`.** They look similar and are not: the
facts endpoint takes free-typed supporting detail for a *suggestion* (FR-330, Unit 3's screen),
while this one takes a question ID plus one of three outcomes and must update the question's
state whether or not a fact results. Folding them together would give one route two shapes and
make the "no" case — a fact-less POST to a facts endpoint — incoherent.

---

## 6. Failure handling

Every flow calls `LLMClient.structured()`, which already owns the deadline, the single retry
and the typed failures (NFR-304, NFR-308, NFR-405). Unit 2 adds no retry of its own — a second
call would break NFR-405, the same reasoning the team applied at Unit 5.

| Failure | Behaviour |
|---|---|
| Extraction fails | 502 with the FR-120 message. **No fallback list.** An empty requirement list is honest; a fabricated one is not |
| Matching fails | 502. `session.matches` is left untouched, so a previous good run is not destroyed by a failed re-run |
| Question generation fails | 502. The checklist remains usable; the user can continue to suggestions without answering |
| There are no gaps to ask about | **not a failure** — no call is made, step 6 shows "No follow-up questions." (correction 3) |

**There is deliberately no fallback for extraction**, unlike Unit 5's grouping fallback. Unit 5
could fall back because the resume text was already in hand and every line could be preserved as
an `other` item — nothing was invented. Here the output *is* the model's judgement; there is no
degraded version of "what does this JD require" that code can assemble honestly.

---

## 6.1 Prompt construction (NFR-206, SECURITY-05, correction 7)

Every piece of untrusted text in all three prompts goes through `wrap_untrusted()`. Two of the
four inputs have **no tag today**, so Foundation's tag set must be extended:

```python
# app/llm/prompts/__init__.py
UntrustedTag = Literal[
    "resume", "job_description",  # "writing_sample" removed 2026-12-16 (FR-603 cut)
    "requirements",      # NEW — model-extracted, then user-edited
    "confirmed_facts",   # NEW — user-typed, verbatim
]

SIZE_LIMITS = {..., "requirements": 8_000, "confirmed_facts": 25_000}
```

**Requirements are untrusted even though the model wrote them**, and that is the subtle part.
They are extracted from the JD — untrusted input — and then edited by the user, who can type
anything at all into a requirement row. Passing them into the matching prompt as bare text
would let a JD carry an instruction through extraction and into the next call, laundered by a
round trip the prompt treats as trusted. The same holds for a confirmed fact: the user types it
verbatim, by design, and it goes back to the model in the next matching run.

**Still no tag for contact details.** The absence is what makes NFR-106 structural rather than
remembered, and nothing here changes it.

| Flow | Wrapped inputs |
|---|---|
| Extract | `job_description` |
| Match | `resume`, `job_description`, `requirements`, `confirmed_facts` |
| Questions | `requirements` (the gaps only) |

The question call needs neither the resume nor the facts: it is asked to write a question about
a requirement the resume does **not** evidence, so sending the resume adds nothing it can use.
Sending less is both cheaper and a smaller NFR-206 surface.

### Length caps (SECURITY-05, correction 7)

| Input | Cap | Enforced by |
|---|---|---|
| A requirement | **300 characters** | R7, server-side, per entry |
| An answer | **1,000 characters** | A6, server-side |
| The JD | 15,000 characters | FR-113, unchanged |

Per-entry caps sit alongside the whole-payload `SIZE_LIMITS` above; they are not the same
control. A payload cap stops an oversized prompt, while a per-entry cap stops one requirement
row from consuming the whole budget and is what the user actually sees enforced.

---

## 7. Logging (NFR-103)

Four new `LogEvent` members. Counts and timings only, never JD or resume content.

| Event | Fields |
|---|---|
| `requirements_extracted` | `count`, `truncated` |
| `requirements_edited` | `count`, `op_counts` |
| `matching_completed` | `requirement_count`, `found`, `needs_confirmation`, `not_found`, `dropped_evidence` |
| `questions_generated` | `count`, `gaps`, `defaulted` (the Q5 count), `skipped_call` |

`jd_received` already exists in Foundation's enum and is reused for flow 1's entry.
`dropped_evidence` is the M3 count, which is the number worth watching: a model that cites
non-existent IDs is a model to re-prompt.

---

## 8. Invariants

| ID | Invariant |
|---|---|
| **MI-1** | every requirement in `session.requirements` has exactly one match after matching (M5, FR-224) |
| **MI-2** | `status == found` implies non-empty `evidence_ids` (FR-222, FR-223) |
| **MI-3** | `status == not_found` implies empty `evidence_ids` (FR-222, FR-223) |
| **MI-4** | every `evidence_id` resolves to a live resume item or confirmed fact (M3, NFR-207) |
| **MI-5** | a question exists only for a `needs_confirmation` or `not_found` requirement (Q4) |
| **MI-6** | a `ConfirmedFact` exists only where its question's state is `answered` |
| **MI-7** | question order equals requirement order, which equals the model's emphasis order |
| **MI-8** | `requirements` is at most 20 entries, each at most 300 characters |
| **MI-9** | a retired question ID is never reissued and never accepted (P-ID-2) |
| **MI-10** | every gap has exactly one question, defaulted if the model gave none (Q5) |
| **MI-11** | a requirement with a confirmed fact of the same text is never asked again (correction 2) |
| **MI-12** | `requirements` holds no duplicate text (correction 5) |
| **MI-13** | a successful re-run marks `suggestions` and `cover_letter` stale, and only if they exist (team addition) |

### Properties (PBT Partial — PBT-02, 03, 07, 08, 09)

One per invariant, checked off against the table above rather than written from memory. That
rule exists because the Unit 5 review found the single invariant with no property was exactly
where the bug was.

| Property | Invariant |
|---|---|
| P-JD-1 | MI-1 — no requirement is lost, whatever the model returns |
| P-JD-2 | MI-2 |
| P-JD-3 | MI-3 |
| P-JD-4 | MI-4 — unknown evidence IDs never survive |
| P-JD-5 | MI-5 |
| P-JD-6 | MI-6 |
| P-JD-7 | MI-7 |
| P-JD-8 | MI-8 |
| P-JD-9 | MI-9 |
| P-JD-10 | MI-10 — Q1–Q4 drop a question but never a gap (the Q5 hand-off) |
| P-JD-11 | MI-11 |
| P-JD-12 | MI-12 |
| P-JD-13 | M1/M2 drop a match but never a requirement (the M5 hand-off) |
| P-JD-14 | a match status is never changed by recording an answer (decision 5) |
| P-JD-15 | `set_jd` and a successful re-run clear matches and questions but never `facts` (decision 6, correction 2) |
| P-JD-16 | a batch of requirement edits resolves every index against the pre-batch list (correction 4) |
| P-JD-17 | MI-13 — never marks a result that was never generated, and never re-marks `matches` |
