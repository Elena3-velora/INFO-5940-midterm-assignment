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
| **State** | `drafts` — local edit buffer; `added` — new rows not yet saved |
| **Calls** | `PATCH /api/sessions/{sid}/requirements` |

An ordered list of `RequirementRow`, each with inline edit and Delete, plus an Add row at the
bottom and one Save for the batch (R1–R6 are all-or-nothing, so the screen saves once).

**The order is shown and explained.** A line above the list reads *"Ordered by how strongly the
job description emphasises each one. Questions come in this order too."* The user cannot reorder:
the ordering is the model's emphasis judgement (MI-7) and hand-reordering it would silently
change which gaps get asked first.

A counter shows `N of 20` and Add is disabled at 20 (R5). Delete is disabled on the last
remaining row (R6).

**When matching has already run**, a notice sits above Save: *"You have already matched. Saving
changes means matching runs again."* This is FR-212 made visible rather than surprising.

### Step 5 — `RequirementChecklist` (US-MATCH-03)

| | |
|---|---|
| **Props** | `matches`, `items`, `facts`, `questions`, `stale`, `onMatch()`, `busy` |
| **State** | none — fully derived |
| **Calls** | `POST /api/sessions/{sid}/requirements/match` |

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

**"You confirmed"** (decision 5) renders beneath the status for any requirement whose question is
`answered`, quoting the fact's answer. The status badge is **unchanged** beside it. The row
therefore says both things at once — "the resume does not show this" and "you told us about it"
— which is the honest statement and the reason the status must not be promoted.

If `stale.matches` is true, the `StaleBanner` shows and the row list is dimmed with a Re-run
button. The button is the only way to clear it.

### Step 6 — `FollowUpQuestions` (US-MATCH-04, US-MATCH-05)

| | |
|---|---|
| **Props** | `questions`, `onGenerate()`, `onAnswer(qid, outcome, answer?)`, `busy` |
| **State** | `round` — which block of 3 is showing; `drafts` — per-question textareas |
| **Calls** | `POST /api/sessions/{sid}/questions`, `POST /api/sessions/{sid}/questions/{qid}/answer` |

On open with no questions stored, the screen calls `POST /questions` once (one LLM call,
decision 3). With questions already stored it renders them — which is what makes a reload lossless
(F1).

**Rounds of 3** (FR-310). `ROUND_SIZE = 3` is a named constant, not a literal. Each `QuestionCard`
shows the requirement, the question, a textarea, and three actions: **Answer**, **No**, **Skip**.

After a round, two buttons (FR-311): **Answer more** advances the round; **Continue to
suggestions** advances the wizard. Both are always available — a user may continue at any point,
and FR-312 makes the unanswered ones simply stay unconfirmed.

**The opening round on return is computed, not stored**: the first round containing an
`unanswered` question. A question already `answered`, `no` or `skipped` renders in its settled
state with its actions disabled (A2).

A footer counts progress: *"4 of 11 answered · 2 skipped"*.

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
