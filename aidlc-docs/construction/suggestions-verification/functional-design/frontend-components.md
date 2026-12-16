# Frontend Components — Unit 3: Suggestions & Verification

Wizard step 7. The shell, `StepFrame`, `ErrorBanner` (including 409 `SESSION_BUSY`),
`StaleBanner` and the single `SessionStateResponse` slot are Foundation's and used as built.
There is no style picker (FR-601 to FR-604 cut).

---

## 1. Component tree

```
SuggestionsReview            step 7 body; props: session, onSession
+-- GenerateBar              Generate / Regenerate button, busy state, reset warning
+-- WithheldNotice           FR-430 count, only when > 0
+-- EmptyResult              "No changes suggested...", only when generated with 0 suggestions
+-- SuggestionGroup "jd"     heading "Matches the job"; hidden when empty
|   +-- SuggestionCard (many)
+-- SuggestionGroup "wording" heading "Clearer wording"; hidden when empty
    +-- SuggestionCard (many)
        +-- FlagBadge (many)
        +-- FactNote         "Uses your answer. Check that it belongs here."
        +-- EditForm         textarea + Save / Cancel
        +-- ConfirmFactForm  textarea + Confirm / Cancel
```

Plain text throughout; no `dangerouslySetInnerHTML`. Model and user text render as text.

---

## 2. Components

**SuggestionsReview** — renders groups in this order: `jd` first (FR-411). Within a group,
suggestions appear in the server's order (document order). Holds no copy of suggestions: every
action replaces the session from the response.

**GenerateBar** — before generation: **Generate suggestions**. After: **Regenerate**. If any
suggestion is not `pending`, the first click shows *"Regenerating replaces all suggestions and
clears your decisions."* with **Regenerate anyway** and **Cancel** (decision 8). Disabled while a
request is in flight. A button, never a screen-open effect (StrictMode would fire it twice — the
Unit 2 C6 lesson).

**WithheldNotice** — *"N suggestions were withheld because they could not be traced to your
resume."* (FR-430). No withheld text is shown.

**EmptyResult** — *"No changes suggested. Your lines will be used as they are."*

**SuggestionCard** (one suggestion)

| Part | Content |
|---|---|
| Original | `original_text` |
| Suggested | `proposed_text` |
| Sources | Each `source_id` resolved against `resume_items` ("From your resume: …") or `facts` ("Your answer: …") — PR-1.5. **Shown open by default** (Unit 3 approval, change 3) |
| Reason | `rationale` |
| Status | Pending / Accepted / Rejected / Edited |
| Actions | **Accept**, **Reject**, **Edit**, and **This is true, let me confirm it** when flagged |

- **Accept** is disabled when `flags` is non-empty, with the hint *"Edit this first."*
  (FR-431). The server also refuses (A1); the button state is a convenience.
- Actions stay available after a decision, so a decision can be changed (FR-440).
- **FactNote** shows when any `source_id` is a fact ID (FR-334).

**FlagBadge** — one per flag:

| Flag | Badge text |
|---|---|
| `unsupported_number:<n>` | "Number not in your sources: <n>" |
| `verb_inflation:<verb>` | "Stronger verb than your sources: <verb>" |
| `unsupported_term:<term>` | "Not in your sources: <term>" |
| anything else | the raw flag |

**EditForm** — textarea pre-filled with `proposed_text`, `maxLength` 1,000. Save sends
`{decision: "edit", text}`. A 422 (E3, E4) shows the server's message inline and keeps the
draft (NFR-804). Cancel discards the draft.

**ConfirmFactForm** — label *"Tell us in your own words what makes this true."*, hint
**"Include the tool, number or role itself."** (correction 3), `maxLength` 1,000. Confirm posts to `/facts` with `{suggestion_id, answer}`. On success the card shows the
re-checked flags; if none remain, Accept becomes enabled (FR-432).

---

## 3. API calls (`api/client.ts`)

| Function | Request |
|---|---|
| `generateSuggestions(sid)` | `POST /api/sessions/{sid}/suggestions` |
| `decideSuggestion(sid, id, body)` | `PATCH /api/sessions/{sid}/suggestions/{id}` |
| `createFact(sid, suggestionId, answer)` | `POST /api/sessions/{sid}/facts` — **CHANGED**: was `(sid, question, answer)`; no screen called it |

All return `SessionStateResponse`. Generation uses the 150-second client lock (NFR-404).

`types.ts`: `Suggestion` gains `group: 'jd' | 'wording'`; `SessionStateResponse` gains
`suggestions_generated: boolean`; new `SuggestionDecision`.

---

## 4. Step gate

```ts
7: (session) => session.suggestions_generated && !session.stale.suggestions,
```

Pending suggestions never block (decision 9, FR-444). Out-of-date suggestions do (D-2), for the
same reason step 5 reads `stale.matches`: the cover letter would refuse them anyway. The comment
in `reducer.ts` calling step 5 "the only gate that reads a stale flag" is updated.

---

## 5. Required tests (RTL)

1. Generate button sends one POST; nothing is sent on mount.
2. Regenerate with a decided suggestion asks first; Cancel sends nothing.
3. `jd` group renders above `wording`; an empty group is hidden.
4. Accept is disabled on a flagged card; enabled after a confirm response clears the flags.
5. Each flag form renders its badge text.
6. FactNote appears exactly when a source is a fact ID.
7. Edit sends `{decision: "edit", text}`; a 422 shows the server message and keeps the draft.
8. Confirm sends `{suggestion_id, answer}` to `/facts`, and the form shows the hint text.
9. Withheld notice and empty result render only in their cases.
10. Gate 7: false before generation, true after generation with pending suggestions, false when
    stale.
