# Unit 4 — Cover Letter: Frontend Components (wizard step 8)

Reuses Unit 3's pieces: `flagText`, `FACT_NOTE` and the source-line helper (moved to
`suggestionText.ts` so both screens share one), the open Sources list, the edit-form pattern, the
shared error banner (NFR-804) and `WizardShell.onMutate`.

---

## 1. Hierarchy

```
WizardShell (step 8, title "Cover letter (optional)")
  CoverLetterStep
    LetterForm         company, role, Generate / Regenerate, replace-edits confirm
    LetterPreview      shown when session.cover_letter exists
      greeting line    cover_letter.greeting
      LetterParagraph  one per paragraph: text, warnings, fact note, Sources (open), Edit
      closing line     cover_letter.closing
      name line        session.contact.name, or a hint if empty
      word count       "312 words"
      Remove letter    with confirm if any paragraph is edited
```

## 2. `CoverLetterStep`

| Prop | Type |
|---|---|
| `session` | `SessionStateResponse` |
| `busy` | `boolean` |
| `onGenerate` | `(company: string, roleTitle: string) => void` |
| `onEdit` | `(paragraphId: string, text: string) => void` |
| `onDiscard` | `() => void` |

Intro text: *"A cover letter is optional. You can continue to export without one."* (decision 7)

## 3. `LetterForm`

- Two labelled inputs (NFR-802): **"Company name (optional)"** and **"Role title (optional)"**,
  each `maxLength` 100, pre-filled from `cover_letter.company` / `role_title` (D-8).
  Hint: *"Used only if you type them. We never guess them."* (FR-703)
- Button **"Write my cover letter"**; once a letter exists, **"Regenerate letter"**. While busy:
  *"Writing your letter. This can take up to a minute."*
- **Replace-edits confirm** (decision 6): if any paragraph has `edited`, pressing Regenerate shows
  inline *"You edited this letter. Regenerating replaces your edits."* with **"Replace my
  letter"** and **"Keep my letter"**. No `window.confirm`, so it is keyboard-reachable (NFR-801)
  and testable.

## 4. `LetterParagraph`

| Shown | Source |
|---|---|
| Paragraph text | `text` |
| Warnings | each flag through `flagText` (business-rules.md §8), `role="status"` |
| Fact note | `FACT_NOTE` when a source is a confirmed fact |
| Sources | `<details open>`: each ID resolved against `final_resume_items` ("From your resume: ...") or `facts` ("Your answer: ..."); none cited: *"No sources cited. This paragraph should make no claims."* |
| "Edited" tag | when `edited` |
| Edit | textarea `maxLength` 1,000 pre-filled with `text`; Save / Cancel. When flagged: *"Edit the flagged part, or regenerate the letter."* |

The draft stays open until the server accepts it; a refusal shows the server's message in the
shared error banner (as Unit 3).

## 5. Name line

`session.contact.name` under the closing. If empty, a muted note that is **not** part of the
letter: *"Add your name on the resume review step. It is needed before export."* No placeholder
is ever shown as letter text (FR-705).

## 6. Continue gate (`state/reducer.ts`, `STEP_GATES[8]`)

```ts
8: (s) => !s.cover_letter ||
          (!s.stale.cover_letter && s.cover_letter.paragraphs.every((p) => p.flags.length === 0))
```

The existing staleness banner already says *"Your cover letter is out of date."*

## 7. API (`api/client.ts`)

| Function | Request |
|---|---|
| `generateCoverLetter(sid, company, roleTitle)` | `POST /api/sessions/{sid}/cover-letter` `{company, role_title}` (blank sent as `null`) |
| `editLetterParagraph(sid, paragraphId, text)` | `PATCH /api/sessions/{sid}/cover-letter/paragraphs/{paragraphId}` `{text}` |
| `discardCoverLetter(sid)` | `DELETE /api/sessions/{sid}/cover-letter` |

All return `SessionStateResponse`. Types: `CoverLetter`, `CoverLetterParagraph`;
`SessionStateResponse.cover_letter` replaces `cover_letter_body`; `final_resume_items` added.
