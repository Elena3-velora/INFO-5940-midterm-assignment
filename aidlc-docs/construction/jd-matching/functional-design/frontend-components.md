# Frontend Components — Unit 2: JD & Matching

Four screens, wizard steps 3 to 6 (FR-902). They plug into the existing `WizardShell` the same
way Unit 5's two screens do: the shell owns navigation, busy state, the error banner and the
stale banner; a step component renders a body and calls one mutation.

---

## 1. Component hierarchy

```
WizardShell                                    (Foundation, extended)
├── step 3  JDInput                            NEW
├── step 4  RequirementListReview              NEW
│            └── RequirementRow  (xN)          NEW
├── step 5  RequirementChecklist               NEW
│            └── ChecklistRow    (xN)          NEW
└── step 6  FollowUpQuestions                  NEW
             └── QuestionCard    (x3 per round) NEW
```

`ErrorBanner`, `StaleBanner`, `StepFrame`, `ProgressIndicator` are reused unchanged.

---

## 2. Screens

### Step 3 — `JDInput` (US-MATCH-01)

| | |
|---|---|
| **Props** | `onSubmit(text: string)`, `busy: boolean`, `jdText: string \| null` |
| **State** | `text` — the textarea, seeded from `jdText` so back-navigation shows what was pasted |
| **Calls** | `POST /api/sessions/{sid}/jd` |

A textarea, a live character count, and Submit. The count turns warning-coloured past 15,000 and
Submit is disabled there — the server still enforces it (J3), the browser only avoids a pointless
round trip.

Submitting runs an LLM call, so the shell's `generating` state applies: Submit shows "Reading the
job description…" and the whole form is disabled.

**Re-submitting a different JD is allowed and is destructive** (decision 6). When
`session.requirements.length > 0`, the screen shows a short warning above Submit: *"Submitting a
different job description replaces your requirement list, matches and questions. Facts you have
confirmed are kept."* No modal — the sentence is the confirmation, consistent with how Unit 5
handles resume replacement.

### Step 4 — `RequirementListReview` (US-MATCH-02)

| | |
|---|---|
| **Props** | `requirements: string[]`, `onEdit(edits: RequirementEdit[])`, `busy` |
| **State** | `drafts` — local edit buffer; `deleted` — row positions marked for deletion; `added` — new rows not yet saved. **All three are reset from the server's list after every successful save** (see below). |
| **Calls** | `PATCH /api/sessions/{sid}/requirements` |

An ordered list of `RequirementRow`, each with inline edit and Delete, plus an Add row at the
bottom and one Save for the batch (R1–R6 are all-or-nothing, so the screen saves once).

**The order is shown and explained.** A line above the list reads *"Ordered by how strongly the
job description emphasises each one. Questions come in this order too."* The user cannot reorder:
the ordering is the model's emphasis judgement (MI-7) and hand-reordering it would silently
change which gaps get asked first.

A counter shows `N of 20` and Add is disabled at 20 (R5). Delete is disabled on the last
remaining row (R6). Each row's input caps at **300 characters** (R7) with a count that appears
past 250.

**Duplicates are blocked in the browser as well as the server** (R8, correction 5). A row whose
collapsed-lowercase text matches another is outlined and Save is disabled, with *"You already
have that requirement."* beneath it. The server rejects it regardless; the browser check exists
so the user is not told at Save time which of several edits was the problem.

**Indices are sent as the user sees them** (R9, correction 4). The screen builds one batch of
edits whose `index` values all refer to the list as rendered — the list before any edit in the
batch. It does **not** renumber after a delete. The server resolves every index against the
pre-batch list, so ticking rows 0 and 1 for deletion removes exactly those two rows. Sequential
application would delete row 0 and then "Docker", which the user never selected.

**When matching has already run**, a notice sits above Save: *"You have already matched. Saving
changes means matching runs again."* This is FR-212 made visible rather than surprising.

**After every successful save, the batch is over** (team fix, Unit 2 approval, 2026-12-16).
`drafts`, `deleted` and `added` are reset from the list the server returned, and Save is
disabled until the user changes something again. Without this the screen kept rendering its
pre-save rows and Save stayed enabled, and a second click re-sent the **same pre-batch indices
against the new, shorter list**, deleting requirements the user never selected. R9 is correct on
the server; the screen was feeding it indices into a list that no longer existed.

- **The trigger is a new `session.requirements` array identity**, not a comparison of contents.
  The shell dispatches `session-loaded` only when a request succeeds, and every response is
  freshly parsed, so a new identity arrives exactly then. Comparing contents would miss a save
  whose delete and add cancel out to an identical list.
- **A failed save resets nothing.** The session object is unchanged, so the user's edits remain
  and Retry has something to send.
- The reset is done during render, not in an effect, so stale rows never paint for one frame.
- **Required tests**: two deletes saved, then the server's list re-rendered with Save disabled;
  a second click after a save sends nothing; after a failed save the edits survive and are re-sent.

### Step 5 — `RequirementChecklist` (US-MATCH-03)

| | |
|---|---|
| **Props** | `matches`, `items`, `facts`, `questions`, `stale`, `onMatch()`, `busy` |
| **State** | none — fully derived |
| **Calls** | `POST /api/sessions/{sid}/requirements/match` |

**Matching starts from a button, never from a screen-open effect** (correction 6). With no
matches stored the screen shows an explanation and a **Match my resume** button. React
StrictMode deliberately runs effects twice in development, so an auto-start would fire two
requests; the second hits the per-session lock and returns `SESSION_BUSY` (NFR-310), showing the
user an error on a screen that is working correctly. A button also makes the LLM call something
the user chose, which is the right default for an operation that takes four seconds.

One `ChecklistRow` per match, in requirement order. Each row shows the status, the evidence, and
any confirmation.

| Status | Badge | Evidence label |
|---|---|---|
| `found` | "Found" | **"Evidence"** — always at least one (FR-222) |
| `needs_confirmation` | "Needs confirmation" | **"Partial evidence"** — may be empty |
| `not_found` | "Not found" | none — always empty (FR-222) |

The two labels are required by FR-222 and are not interchangeable: "evidence" asserts the resume
shows it, "partial evidence" asserts only that something related is there.

Evidence IDs are **resolved to their text** before display. An ID like `exp1.b1` is meaningless
to the user; the row shows the bullet it names. An ID that no longer resolves is not shown —
though M3 means one should never reach the browser.

**"You confirmed"** (decision 5) renders beneath the status, quoting the fact's answer, for any
requirement where `facts.find(f => f.requirement === match.requirement)` resolves — **read from
the fact, never from the question** (correction 1). The questions are cleared on a new JD, a
requirement edit or a successful re-run while the facts survive, so a question-sourced
confirmation would vanish from the checklist exactly when the user re-runs matching and most
needs to see what they have already told us.

The status badge is **unchanged** beside it. The row therefore says both things at once — "the
resume does not show this" and "you told us about it" — which is the honest statement and the
reason the status must not be promoted.

If `stale.matches` is true, the `StaleBanner` shows and the row list is dimmed with a Re-run
button. The button is the only way to clear it.

### Step 6 — `FollowUpQuestions` (US-MATCH-04, US-MATCH-05)

| | |
|---|---|
| **Props** | `questions`, `onGenerate()`, `onAnswer(qid, outcome, answer?)`, `busy` |
| **State** | `round` — which block of 3 is showing; `drafts` — per-question textareas |
| **Calls** | `POST /api/sessions/{sid}/questions`, `POST /api/sessions/{sid}/questions/{qid}/answer` |

**Question generation starts from a button too** (correction 6), for the same StrictMode reason.
With no questions stored the screen shows a **Find my gaps** button; pressing it makes the single
call (decision 3). With questions already stored it renders them, which is what makes a reload
lossless (F1).

**When there are no gaps** the server makes no call at all (correction 3) and returns an empty
list. The screen then shows **"No follow-up questions."** with a short line explaining that the
resume already evidences every requirement, and Continue is enabled. This state is reached
*after* pressing the button — the browser cannot tell "not generated yet" from "generated,
nothing to ask" without asking the server, since both are an empty list.

**Rounds of 3** (FR-310). `ROUND_SIZE = 3` is a named constant, not a literal. Each `QuestionCard`
shows the requirement, the question, a textarea, and three actions: **Answer**, **No**, **Skip**.

After a round, two buttons (FR-311): **Answer more** advances the round; **Continue to
suggestions** advances the wizard. Both are always available — a user may continue at any point,
and FR-312 makes the unanswered ones simply stay unconfirmed.

**The opening round on return is computed, not stored**: the first round containing an
`unanswered` question. A question already `answered`, `no` or `skipped` renders in its settled
state with its actions disabled (A2).

A footer counts progress with **three separate counts**: *"4 of 11 answered · 1 no · 2 skipped"*.
A count of zero is left out. **"No" is never counted as skipped** (team fix, Unit 2 approval,
2026-12-16): "no" is a deliberate answer that Unit 3 acts on, "skipped" is declining to say, and
decision 4 keeps them as separate states, so the footer keeps them separate too.

**The textarea caps at 1,000 characters** (A6) with a live count, and the server enforces it
regardless.

**A warning before the first submit** (correction 8): *"Your answer is saved exactly as you type
it and cannot be changed afterwards."* Shown once per screen, above the first unanswered card —
not per card, which would be nagging. This is the honest presentation of a real limitation
rather than a reversible-looking action, and it is why the Answer button reads **Save answer**,
not **Submit**.

---

## 3. Step gates (`STEP_GATES` in `state/reducer.ts`)

Four rows added to the existing table. Keeping them in one table is what the team asked for at
the Unit 5 review.

```ts
3: (s) => s.jd_text !== null && s.jd_text.length > 0,
4: (s) => s.requirements.length > 0,
5: (s) => s.matches.length > 0 && !s.stale.matches,
6: () => true,
```

- **Step 5's gate includes `!stale.matches`.** A stale match list is a list that no longer
  describes the current requirements, and advancing on it would carry a wrong checklist into
  suggestions. This is the only gate in the wizard that reads a stale flag, and it is deliberate.
- **Step 6 never gates.** FR-311 and FR-312 give the user an explicit right to continue with
  questions unanswered. A gate here would contradict them.

---

## 4. API layer additions (`src/api/client.ts`, `src/api/types.ts`)

```ts
submitJd(sessionId, text)                  // POST   /jd
patchRequirements(sessionId, edits)        // PATCH  /requirements
runMatching(sessionId)                     // POST   /requirements/match
generateQuestions(sessionId)               // POST   /questions
answerQuestion(sessionId, qid, body)       // POST   /questions/{qid}/answer
createFact(sessionId, body)                // POST   /facts
```

All six return `SessionStateResponse` and go through the existing `request()` helper, so the
shell's single-slot session store, error envelope handling and 404 session-ended path all work
unchanged. None sends `FormData`; the JSON `Content-Type` default applies.

New types: `QuestionState`, `AnswerOutcome`, `AnswerInput`, `JDInput`, and `questions` added to
`SessionStateResponse`, plus `requirement` on `ConfirmedFact` (§1 of `domain-entities.md`).

**`FollowUpQuestion` has no TypeScript interface at all** — `api/types.ts` never declared one,
because nothing returned a question. It is written from scratch with all five fields. This is F1
seen from the browser side: the field was missing at every layer, not just in `to_response()`.

`runMatching` and `generateQuestions` pass `{ generating: true }` so the shell shows the
long-operation state (NFR-402) rather than a plain spinner.

---

## 5. Accessibility and NFR notes

- Status badges carry text, never colour alone — "Found" / "Needs confirmation" / "Not found"
  are read out as written (NFR-502).
- The round footer and the character count are `aria-live="polite"`, so a screen reader hears
  progress without the focus moving.
- Each `QuestionCard` textarea is labelled by the question text itself, not by a generic
  "Answer" label, so a user tabbing through hears what they are answering.
- Evidence lists use `<ul>`; the resolved text is the list item, with the ID available as a
  `title` for anyone cross-checking.
- **Nothing is written to `localStorage`** (NFR-101). The session ID stays in `sessionStorage`,
  set by Foundation; these screens add no storage of their own and keep JD text in React state
  only.
