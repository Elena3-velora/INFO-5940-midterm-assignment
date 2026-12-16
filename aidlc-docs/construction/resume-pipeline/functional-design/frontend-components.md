# Frontend Components — Unit 5: Resume Pipeline

Two screens: wizard steps 1 and 2. The shell, `StepFrame`, `ErrorBanner`, `StaleBanner`, the
`onMutate` write path and the retry contract are Foundation's, in
`construction/foundation/functional-design/frontend-components.md`. **Not restated.**

---

## 1. Hierarchy

```
StepFrame (step 1)                StepFrame (step 2)
└── ResumeUpload                  └── ParsedResumeReview
    ├── FileDropZone                  ├── ContactPanel        (FR-133)
    └── PasteBox                      ├── ReviewNotice        (Q6 = A)
                                      └── ItemList
                                          └── ItemRow × n     (FR-130, FR-134)
```

### Text alternative

```
Step 1 is the upload screen: a file drop zone and a paste box, either of which submits the
resume. Step 2 is the review screen: an editable contact panel at the top, then a one-line
notice asking the user to check the parse, then the list of parsed items. Each row carries the
item's text and its correction controls.
```

---

## 2. `ResumeUpload` (US-RESUME-01)

| Prop | Purpose |
|---|---|
| `onSubmit(file \| text)` | Calls `onMutate(() => api.uploadResume(...))` |
| `busy` | Disables both inputs while a request is in flight |

Rejections are **422 `INVALID_INPUT`** and render the server's message verbatim (NFR-804) — the
whole point of the exemption Foundation added: "That PDF is 7 pages" is useful, "We could not
generate that" is not. Client-side pre-checks are deliberately **not** added: a second copy of the
FR-111–114 rules in the browser would drift from the server's, and the server must validate anyway.

Every field has a programmatically associated label (NFR-802).

---

## 3. `ParsedResumeReview` (US-RESUME-02)

| Prop | Purpose |
|---|---|
| `session: SessionStateResponse` | Server state, rendered as given (P-FE-9). **Corrected 2026-12-16**: was a separate `ParsedResumeReview`, which would have broken `onMutate`'s single state slot and lost `entries`/`grouping_failed` on reload |
| `onEdit(edit: ResumeItemEdit)` | One callback for all six operations |
| `busy` | — |

### `ReviewNotice` (Q6 = A)

Always rendered, unconditionally, with no threshold:

> Please check that every line is correct and in the right place.

When `session.grouping_failed` is true it additionally shows:

> We could not group your resume automatically. Please check each line, or go back and submit it
> again.

### `ItemRow` controls

| Control | Operation | Note |
|---|---|---|
| Text field | `edit` | |
| Section select | `section` | **Rendered on headings and entry-less items only** (RI-4, corrected 2026-12-16). On a heading it restates that the change applies to the whole entry. A bullet inside an entry has no control, because it cannot change section on its own |
| Merge | `merge` | Disabled across entries — the server's 422 is the authority, this is only a hint |
| Split | `split` | |
| Delete | `delete` | |
| **"Move to" select** | `move` | **New (FR-134).** Options come from `session.entries` — existing headings only. **Hidden when `session.entries` is empty**, which is every fallback case: there are no headings to move to |

The Move list is populated from server state, never derived in the browser, so it can never offer a
heading the server has retired. The moved bullet takes the destination's section (RI-4), so the
section shown on the row changes with the move — the UI renders the server's response, it does not
predict it. Headings render above their own bullets, using `entry_id`
(US-RESUME-02 AC 1).

---

## 4. Properties

| ID | Property |
|---|---|
| P-RPF-1 | The review notice renders on every visit to step 2, whatever the parse produced |
| P-RPF-2 | The fallback message renders if and only if `grouping_failed` is true |
| P-RPF-3 | The "Move to" options are exactly `session.entries`, minus the bullet's current entry |
| P-RPF-4 | A 422 on upload renders the server's message verbatim, never the uniform one |
| P-RPF-5 | Every item is rendered under its own entry's heading, in server order |
| P-RPF-6 | No contact field is ever sent to a parse or suggestion endpoint (NFR-106, UI side) |
| P-RPF-7 | No section control renders on a bullet that has an `entry_id` (RI-4) |
| P-RPF-8 | No "Move to" control renders when `session.entries` is empty |

---

## 5. The Continue gate (ADDED 2026-12-16, team's instruction)

`StepFrame.canGoNext` was `step < TOTAL_STEPS` — purely positional, so a user could press Continue
on an empty upload screen and land on a review screen with nothing to review.

The check lives in **one place**, `state/reducer.ts`, so the five remaining units add their own
rule to the same table rather than scattering guards through their components:

```ts
/** Per-step content gate. Units 2-6 add their own entries; the default is "no gate". */
export const STEP_GATES: Record<number, (s: AppState) => boolean> = {
  1: (s) => (s.session?.resume_items.length ?? 0) > 0,   // a resume has been submitted
  2: (s) => (s.session?.resume_items.length ?? 0) > 0,   // at least one item to review
}

export const canAdvance = (s: AppState): boolean =>
  (STEP_GATES[currentStep(s)] ?? (() => true))(s)
```

Step 1's gate reads `resume_items` rather than a separate "submitted" flag because the server's
state is the only authority on whether a resume exists (P-FE-9) — and after the FR-120 fallback
there is always at least one item, so a fallback parse correctly lets the user continue.

| Property | |
|---|---|
| P-RPF-9 | Continue is disabled on step 1 until `resume_items` is non-empty |
| P-RPF-10 | Continue is disabled on step 2 until `resume_items` is non-empty |
| P-RPF-11 | A step with no gate entry is never blocked |
