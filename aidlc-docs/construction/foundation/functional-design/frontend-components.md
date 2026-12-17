# Frontend Components: Unit 1 — Foundation

**Stage**: CONSTRUCTION — Functional Design (Part 2)
**Unit**: Unit 1 — Foundation (build position 1 of 6)
**Owner**: Linghui Zhou
**Date**: 2026-12-16

The wizard shell: `frontend/src/App.tsx`, routing, the shared chrome every step renders inside,
and the API client. The five feature units build their step bodies against this shell, so **the
props contract below is a frozen interface**.

Stack per `technical-environment.md` §2: React 19 + Vite, TypeScript strict, native `fetch`
wrapped in `src/api/client.ts`, `useReducer` for state, plain CSS modules. No global state
library, no UI kit.

---

## 1. Component hierarchy

```
App
├── PrivacyNotice            — shown before the first submit (NFR-104, US-FOUNDATION-03)
├── ProgressIndicator        — 9 steps, current highlighted (FR-901)
├── StaleBanner              — one per stale result (FR-903, US-FOUNDATION-02)
├── StepFrame                — title, Back button, Next/action slot, busy overlay
│   └── <step body>          — supplied by the owning unit
├── ErrorBanner              — uniform LLM-failure message (NFR-303, US-FOUNDATION-04)
└── SessionEndedScreen       — replaces everything on 404 (Q9)
```

### Text alternative

```
App is the shell. Inside it, in render order: a privacy notice (before first submit), a
nine-step progress indicator, zero or more stale banners, then StepFrame which wraps whichever
step body the current step needs. An error banner renders above the step body. If any API call
returns 404, SessionEndedScreen replaces the whole tree.

Step bodies are owned by the feature units, not by Foundation:
  step 1 resume upload            -> Unit 5
  step 2 parsed resume review     -> Unit 5  (includes the contact panel, FR-133)
  step 3 JD input                 -> Unit 2
  step 4 requirement list review  -> Unit 2
  step 5 requirement checklist    -> Unit 2
  step 6 follow-up questions      -> Unit 2
  step 7 suggestions              -> Unit 3
  step 8 cover letter             -> Unit 4
  step 9 export                   -> Unit 6
```

**Nine steps, unchanged.** Contact review folds into step 2 per clarification question 1, so
FR-901, FR-902 and US-FOUNDATION-01 needed no amendment. The team's reason: *"Checking contact
details and parsed items is one review task, and the wizard stays at nine steps."*

---

## 2. State

One `useReducer` in `App`. There is no global store and no per-step duplicate of server data.

```ts
type AppState = {
  sessionId: string | null
  session: SessionStateResponse | null   // the server's state, verbatim
  status: 'idle' | 'loading' | 'generating' | 'error' | 'session-ended'
  error: string | null                   // uniform for 502; code-specific for
                                         // STALE_RESULT and SESSION_BUSY (§amended)
  privacyAcknowledged: boolean
}

type Action =
  | { type: 'session-created'; sessionId: string }
  | { type: 'session-loaded'; session: SessionStateResponse }
  | { type: 'generation-started' }
  | { type: 'generation-failed' }
  | { type: 'session-ended' }
  | { type: 'privacy-acknowledged' }
  | { type: 'reset' }
```

**`session` is a server mirror, never a local edit buffer.** A step body edits its own draft
locally, submits it, and receives the authoritative state back. Nothing in the UI derives
staleness or export eligibility on its own — `session.stale`, `session.export_blocked` and
`session.export_block_reasons` arrive ready to render.

That is deliberate. FR-904 (staleness block) and FR-133 (name required) are safety properties,
and NFR-210 puts safety properties server-side. A browser that computes its own export
eligibility is one refresh away from being wrong, and the failure mode is a student exporting a
resume built from an answer they changed.

---

## 3. Reading state (Question 9 = A)

```
mount           -> sessionStorage.getItem('storywell.sid')
  present       -> GET /api/sessions/{sid}
      200       -> 'session-loaded'
      404       -> 'session-ended'
  absent        -> POST /api/sessions, store the ID
after mutation  -> GET /api/sessions/{sid} -> 'session-loaded'
```

Back navigation re-renders from `session`, so US-FOUNDATION-01 AC2 ("prior inputs preserved") is
satisfied by reading server state rather than by remembering anything client-side.

### `sessionStorage`

**The session ID, and nothing else.**

```ts
sessionStorage.setItem('storywell.sid', sessionId)   // the only write, ever
```

No resume text, JD text, confirmed fact, suggestion, cover letter draft or contact detail is
written to browser storage. `sessionStorage` is per-tab and cleared when the tab closes, so
NFR-101 ("in memory only") and NFR-105 (no saved history) hold. The ID is the session's
capability token, already a documented accepted risk under NFR-204.

`localStorage` is **prohibited** — it survives the tab, which would be saved history.

### Session ended (team addition)

A 404 from any call replaces the tree with `SessionEndedScreen`:

> **Your session ended**
> Sessions end after two hours of inactivity, and nothing is saved.
> [ Start over ]

"Start over" clears `sessionStorage`, POSTs a new session, and returns to step 1. Stating that
nothing is saved turns an error into a confirmation of the privacy promise made in
US-FOUNDATION-03.

### No polling

**The wizard must not poll any endpoint.** Reads happen on mount and after a mutation, never on
a timer. A poll would refresh `last_touched` on every tick and silently defeat FR-103: sessions
would never expire while a tab stayed open. See `business-logic-model.md` §2.

---

## 4. `StepFrame` — the frozen props contract

```ts
type StepFrameProps = {
  step: number                  // 1..9
  title: string
  session: SessionStateResponse
  busy: boolean                 // true while status === 'generating'
  onBack: () => void            // hidden on step 1
  onMutate: (fn: () => Promise<void>) => Promise<void>
  children: React.ReactNode
}
```

`onMutate` is the single path through which a step body performs a write. It is the shell's
contract, and it is what guarantees every step behaves identically on failure:

```
onMutate(fn):
  1. dispatch 'generation-started'            -> locks edits and navigation
  2. start a 150s timeout  # NFR-404, raised from 90s on 2026-12-16
  3. await fn()
  4. on success: GET session, dispatch 'session-loaded'
  5. on LLMError or timeout: dispatch 'generation-failed', show the uniform message
  6. on 404: dispatch 'session-ended'
  7. always: clear the timeout, release the lock
```

### Locking (team addition)

While `busy` is true: every input is disabled, Back and Next are disabled, and a non-blocking
overlay reports progress. **A 150-second client timeout always releases the lock**, so a stalled
request can never leave the user stuck with a frozen wizard and no way out. *(Raised from 90 to
150 seconds on 2026-12-16 by NFR-404: the server's total deadline is 120 seconds including its
one retry, and the client's limit must sit above it so the server always fails first and the
user always sees the server's message rather than a browser-side guess. At 90 seconds the
browser would have abandoned a request the server was still working on.)* A timeout is
presented exactly like an LLM failure — from the user's side they are the same event.

### Why the shell owns this

US-FOUNDATION-04 requires the failure message to be *identical regardless of which step
triggered it*. Putting the lock, the timeout, and the error path in `onMutate` makes that true by
construction. If each unit wrote its own submit handler, uniformity would be five developers
each remembering to phrase one string the same way — and `LLMError`'s message is already fixed
once server-side (`business-rules.md` §8), so the two halves agree.

---

## 5. Shared components

### `ProgressIndicator`

Nine labelled steps, current highlighted, completed marked. Steps ahead of the furthest reached
are not clickable; completed steps are, which is how FR-901's back navigation works alongside the
Back button.

### `StaleBanner` (US-FOUNDATION-02)

One banner per entry in `session.stale`:

> ⚠ Your **matches** are out of date because you changed your resume.
> [ Regenerate matches ]

On the export step, `session.export_block_reasons` renders instead, listing every reason export
is blocked — stale results and, where it applies, the missing name (FR-133). Listing reasons the
server computed means the UI can never claim export is available when it is not.

### `ErrorBanner` (US-FOUNDATION-04)

Renders `state.error`, which is always the uniform message:

> We could not generate that. Please retry.

**Nothing partial is ever shown alongside it** (tech-env §3). The banner carries a Retry button
that re-runs the same `onMutate` call.

**CLARIFIED 2026-12-16 (code review).** "The same `onMutate` call" means *the operation that
failed*, which the first implementation got wrong: it called `goToStep(step)`, so Retry re-saved
the wizard position and reported success while the upload, the match run or the generation the
user was actually waiting on had never been retried. The shell therefore records the last
operation passed to `onMutate` and Retry re-invokes **that**:

```
onMutate(operation, options)  ->  lastAttempt = { operation, options }
retry()                       ->  if (lastAttempt) onMutate(lastAttempt.operation,
                                                            lastAttempt.options)
```

Two consequences are load-bearing:

- The mount path (create-or-resume session) registers itself the same way, so a failure before
  any session exists is retryable too. Before, `goToStep` returned immediately with no
  `sessionId` and Retry did nothing at all.
- `options.generating` is replayed with the operation, so a retried generation shows the
  generating state rather than the plain loading state.

`ErrorBanner.onRetry` is **optional**, and the button is not rendered without it — a Retry that
cannot retry anything is worse than no button. `WizardShell` nonetheless passes it
unconditionally, because both paths that can set `state.error` record the attempt *before*
awaiting, so an error on screen always has something to replay. Gating the prop on the recorded
attempt would mean reading a ref during render, which React forbids and `eslint`'s
`react-hooks/refs` rule rejects. The optional prop is therefore a guard for callers, enforced by
its own component test, not a branch the shell ever takes.

**Amended 2026-12-16 (NFR Design Q2 = A, team addition 1).** The uniform message is the rule for
`LLM_UNAVAILABLE` (502) — the case US-FOUNDATION-04 is about. Two codes are deliberately
**exempt**, because each tells the user something specific and actionable that a uniform message
would destroy:

| Code | HTTP | Message rendered |
|---|---|---|
| `LLM_UNAVAILABLE` | 502 | "We could not generate that. Please retry." *(uniform, all nine steps)* |
| `STALE_RESULT` | 409 | "Regenerate {result} first" |
| **`SESSION_BUSY`** | **409** | **"Your last request is still running. Please wait a moment and try again."** |
| **`INVALID_INPUT`** | **422** | **The server's own message, verbatim** (NFR-804) |

**`INVALID_INPUT` added 2026-12-16 (code-plan review).** Without it, a user uploading a `.pages`
file was told "We could not generate that. Please retry." — useless advice, and wrong, because
retrying the same file fails identically. The uniform message exists to stop internal detail
leaking through five failure paths (US-FOUNDATION-04); it was never meant to suppress a message
written *for* the user. The server's 422 messages are authored as user-facing text and remain
bound by NFR-209.

`SESSION_BUSY` arises when the server's per-session lock rejects a second concurrent mutation —
a second tab, a reload during a call, or a double-submit that beat the client-side request lock.
**Both exempt codes are 409**, which is exactly why the banner branches on `error.code` and never
on HTTP status alone. The retry advice differs: `STALE_RESULT` needs a *different* action first,
`SESSION_BUSY` needs only *time*, so its banner shows Retry without a destructive alternative.

### `PrivacyNotice` (NFR-104, US-FOUNDATION-03)

Shown before the first submit, acknowledged once per session:

> Your resume text is sent to the Anthropic API for processing. Nothing is saved — your session
> ends after two hours of inactivity, and there are no accounts or history.

Acknowledgement is held in component state only, never in browser storage: persisting it would
itself be saved history.

### `ContactPanel` — Unit 5's body, Foundation's contract (FR-133)

Specified here because it reads `session.contact` and writes through `onMutate`:

| Field | Control | Required |
|---|---|---|
| Name | text | **Yes** — export blocked while blank, with the reason shown on step 9 |
| Email, Phone, Location | text | No |
| Links | repeatable text rows | No |

Fields the parser could not fill render empty and editable (FR-132, FR-133). **No field is
format-validated** in the browser, matching the server rule in `domain-entities.md` §3 — an
unusual international phone number must not block a student from exporting their own resume.

---

## 6. API client

```ts
// src/api/client.ts — the only module calling fetch
export async function apiCall<T>(path: string, init?: RequestInit): Promise<T>
```

| Rule | Reason |
|---|---|
| Every response is checked for the `{error: {code, message}}` envelope | One parse path |
| 404 throws `SessionEndedError`, which the shell turns into `SessionEndedScreen` | NFR-203 |
| 502 (`LLM_UNAVAILABLE`) throws `LLMFailureError`, which maps to the uniform message | NFR-303 |
| 409 branches on `error.code`: `STALE_RESULT` and `SESSION_BUSY` render their own messages | NFR Design P5; both are 409, so status alone is not enough |
| 422 (`INVALID_INPUT`) renders the server's `message` verbatim | NFR-804 |
| `PUT /api/sessions/{sid}/step` is called on every forward and back navigation | FR-905 |
| No `code` or `message` from the server is rendered raw for 500 | NFR-209 |
| All requests go to `/api`, proxied to port 8000 by Vite | tech-env §4 |
| Types are generated by hand from `domain-entities.md`, not inferred from responses | Keeps the frozen interface explicit |

**The fallback rule is unchanged and still load-bearing**: a `code` the client does **not**
recognise falls back to the uniform message rather than being displayed — an unrecognised code means a mismatch between client and server versions, and the
server's text is not guaranteed to be user-facing in that case.

---

## 7. Testable Properties (PBT-01)

Frontend tests use `vitest` + React Testing Library (tech-env §6). These are stated as
properties where they can be, and as required cases where the assertion is about a single
rendering.

| ID | Property |
|---|---|
| P-FE-1 | For any `SessionStateResponse`, the export button is enabled **iff** `export_blocked` is false — the UI never computes it |
| P-FE-2 | For any non-empty `stale`, one banner renders per stale flag |
| P-FE-3 | For any API error with status 502, the rendered message is the uniform string, identical across all nine steps |
| P-FE-4 | For any 404 on any call, `SessionEndedScreen` renders and `sessionStorage` is cleared on "Start over" |
| P-FE-5 | While `busy`, every input and both navigation controls are disabled |
| P-FE-6 | For any request exceeding the timeout, the lock is released and the uniform message shows |
| P-FE-7 | After any sequence of writes, `sessionStorage` contains exactly one key, `storywell.sid` |
| P-FE-8 | No test run writes to `localStorage` |
| P-FE-9 | Back navigation to any completed step renders values from `session`, never from a local cache |
| P-FE-10 | For any `contact` with blank `name`, step 9 displays the name reason among the block reasons |
| P-FE-11 | A 409 with code `SESSION_BUSY` renders the busy message, never the uniform 502 message |
| P-FE-12 | A 409 with code `STALE_RESULT` and one with `SESSION_BUSY` render **different** messages |
| P-FE-13 | A 422 `INVALID_INPUT` renders the server's own message, never the uniform 502 message (NFR-804) |
| P-FE-14 | An unrecognised error code still falls back to the uniform message (the rule NFR-804 does *not* relax) |
| P-FE-15 | Every forward and back navigation issues exactly one `PUT .../step` (FR-905) |

P-FE-7 and P-FE-8 are the browser-side half of NFR-101 and NFR-105, and they are cheap to assert
globally: one afterEach hook over the whole suite catches any step body that starts caching
resume text locally, including in units built weeks after this one.

### Required core-flow tests (tech-env §6)

Upload, accept/reject, and export button state, plus the three the team's answers added:
session restore from `sessionStorage` on reload, the expired-session screen, and the generation
lock with its timeout.

## 8. Visual style (Build and Test change request, 2026-12-17)

This section covers appearance only. Steps, gates, state, wording, ARIA attributes and what each control does are unchanged.
No libraries, web fonts or network requests are added.
- **Tokens** live in `index.css` as CSS variables. The modules already read them through `var(--name, fallback)`.
  - Page `#F5F6FA`, card `#FFFFFF`, border `#E3E6EF`, text `#1C2233`, secondary `#566078`.
  - Accent `#4F5FDD` on light accent `#EEF0FF`.
  - Success `#1F7A55` on `#E8F5EF`, warning `#8A5A00` on `#FFF9E8`, error `#B42318` on `#FEF3F2`.
  - System font stack. Every text pair is at least 4.5:1.
- **Shell.** At 900px and wider, `WizardShell` puts a fixed white sidebar (250px) on the left:
  - an accent "S" mark and the name;
  - `ProgressIndicator` as a vertical list of number circles: done shows a check, current is accent on light accent, later steps are gray.
  - Content sits on the right, up to 960px wide.
  - Below 900px the sidebar sits on top and the steps wrap.
  - The "Step n of 9" counter and the screen-reader step text stay as they are.
- **Cards**: white, 1px border, 12px radius, 24–28px padding.
- **Buttons**: the main action on a screen (`StepFrame` Continue, plus each step's generate, submit or accept action) is solid accent with white text. Others are white with a border. Delete and Reject are quiet text buttons. Hover, `:focus-visible` and disabled states are visible.
- **Step 1**: a dashed upload area labelled "Choose a PDF or Word file". The file input stays in the DOM, visually hidden but focusable, and the area shows its focus ring. There is no drag-and-drop text, because drag and drop is not implemented.
- **Per step**:
  - Step 2: each resume entry is a card, with quiet row controls.
  - Step 5: status pills keep their text.
  - Step 7: suggestions show Original and Suggested side by side. Suggested is on success colors, or warning colors when flagged. Sources and buttons sit in a light footer.
  - Steps 8 and 9: the letter and the export preview are white pages with document spacing.
- **Fixes after the team's browser check (2026-12-17)**:
  - `PrivacyNotice` ("Before you start") and `SessionEndedScreen` are each a white card, about 560px wide, centered on the page. The accent "S" mark and the name Storywell sit above the heading. "I understand" and "Start over" are solid accent.
  - Step 9: Download is solid accent.
  - Step 8: "Remove letter" keeps its own size, aligned left, in the quiet style.
