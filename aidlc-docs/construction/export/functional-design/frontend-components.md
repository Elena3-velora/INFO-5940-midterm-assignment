# Unit 6 — Export: Frontend Components (wizard step 9)

Reuses the shared error banner (NFR-804), `WizardShell.onMutate`'s busy handling and the
existing `role="status"` / `role="alert"` conventions. Step 9 is the last step: no Continue.

---

## 1. Hierarchy

```
WizardShell (step 9, title "Export")
  ExportStep
    PendingNotice     role="status"; only when a suggestion is pending (rules §5)
    ExportPreview     session.export_preview: "Resume" and "Cover letter" panels
    ExportChoices     two fieldsets of radios
    BlockReasons      role="alert"; the reasons for the current selection
    Download button   + a status line after success
```

## 2. `ExportStep`

| Prop | Type |
|---|---|
| `session` | `SessionStateResponse` |
| `busy` | `boolean` |
| `onDownload` | `(contents: ExportContents, format: ExportFormat) => Promise<string \| null>` (the saved file name, or null on error) |

State: `contents` (default `"resume"`), `format` (default `"docx"`, D-10), `savedAs`.

## 3. `ExportPreview` (decision 8)

- A plain rendering of `export_preview.resume`, one element per `DocLine`: `name` and `section`
  as headings, `entry` bold, `bullet` as a list item, `contact` / `line` / `paragraph` as text.
  No styling beyond that; it shows the content and order, not a print layout.
- `export_preview.cover_letter` the same way, or *"No cover letter. You can write one on step 8."*
- If the name is empty, the preview has no name line; the block reasons already say why.

## 4. `ExportChoices` (decision 1, 6)

- Fieldset **"What to export"**: Resume · Cover letter · Resume and cover letter (one .zip).
  The two letter options are **disabled** when `session.cover_letter` is null, with the hint
  *"Write a cover letter on step 8 to include it."* (`aria-describedby`).
- Fieldset **"Format"**: DOCX · PDF.
- Native radios with labels, so both are keyboard-operable (NFR-801, NFR-802).

## 5. `BlockReasons` and the Download button (decision 6, 8)

```ts
const reasons = [...session.export_block_reasons,
                 ...(contents === 'resume' ? [] : session.letter_export_block_reasons)]
```

- Non-empty: heading *"You cannot export yet:"* and a list of the reasons, word for word from the
  server. **Download disabled.**
- Download: *"Download"*; while busy *"Preparing your file…"*. On success the browser saves the
  file and a status line says *"Saved Priya_Natarajan_Resume.pdf."*
- Any error shows the server's message in the shared banner: `EXPORT_BLOCKED` (409) is added to
  `CODES_WITH_OWN_MESSAGE`; `INVALID_INPUT` (the character messages, the no-letter message) is
  there already. The selection is kept, so the user can switch to DOCX and press Download again.

## 6. API (`api/client.ts`)

| Function | Request | Returns |
|---|---|---|
| `exportFiles(sid, contents, format)` | `POST /api/sessions/{sid}/export` `{contents, format}` | `{ filename, blob }` |

`request()`'s fetch, timeout and error parsing are split into one `send()` that both the JSON path
and this binary path use, so there is still one error vocabulary. The file name comes from
`Content-Disposition`; if it is missing, a fallback by contents and format (`Resume.pdf`). The
shell saves the blob through an object URL and a temporary `<a download>`, then revokes the URL.

Types: `DocLine`, `ExportPreview`, `ExportContents`, `ExportFormat`;
`SessionStateResponse.letter_export_block_reasons` and `export_preview` added.

## 7. Wiring

- `WizardShell`: step 9 renders `ExportStep`; the "provided by its own unit" placeholder is removed.
- Export is not a mutation: the session is **not** reloaded after a download (EX-11).
- *(Step 10, 2026-12-17)* The download does not go through `onMutate` (that path expects a session
  back). It uses the same busy state, error mapping and session-ended handling, and a new reducer
  action `request-finished` ends the busy state while keeping the session as it is.
- *(Step 10)* The failed attempt records the download's choices, so **Retry after a failed download
  downloads again** with the same contents and format, rather than replaying whatever mutation
  came before it.
- *(Step 9)* If the letter disappears while a letter option is selected, the selection falls back
  to Resume.
