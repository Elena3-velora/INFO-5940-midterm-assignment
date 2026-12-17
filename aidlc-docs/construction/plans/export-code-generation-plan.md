# Code Generation Plan — Unit 6: Export

**Stage**: CONSTRUCTION — Code Generation, Part 1 (plan) · **Unit**: `export`
(build 6 of 6) · **Owner**: Yunzhu Qiu · **Written**: 2026-12-17

This plan is the single source of truth for Unit 6's code. Design: the four documents in
`construction/export/functional-design/`, submitted for approval together with this plan.
Code goes in `backend/` and `frontend/` only, never in `aidlc-docs/`.

**Stories**: US-EXPORT-01 to 04 (all Must; 4 of 23 active). **Depends on**: Foundation (store, models, errors,
`log_event`, `build_final_resume_content`, security headers), Unit 5 (items, contact), Unit 4
(`CoverLetter`, its flags and staleness). No other unit depends on this one. No LLM call.

Each step ends with its gates green — backend `pytest`, `ruff`, `ruff format`, `mypy`; frontend
`vitest`, `tsc`, `eslint --max-warnings 0` — **checked by the gate's own exit code**, then a
commit and push. Tests assert the contract (equality, round trips, exact messages), and each key
assertion is mutation-checked once from a scratch backup, never with `git checkout`.

---

## Step 0 — Bundled font (D-1, decision 4)
- [x] Download the official Liberation Fonts 2.1.5 release into its own empty scratchpad folder;
      copy `LiberationSans-Regular.ttf`, `LiberationSans-Bold.ttf` and the `LICENSE` (SIL OFL 1.1)
      into `backend/app/fonts/`; `README.md` there records source URL, version and SHA-256
- [x] `tests/unit/test_export_font.py`: both faces' character maps hold every character of a fixed
      set — printable ASCII, Latin-1 letters, Latin Extended-A, ‘ ’ “ ” – — • … and the
      non-breaking space; the licence file is present. Fails if a face is swapped or missing
- [x] The wheel includes `app/fonts/` (checked by building it once)

## Step 1 — Models and contract changes (F1, F2, F8, D-7)
- [x] `models/export.py`: `DocLine`, `ExportPreview`; `ExportContent` without
      `pending_suggestion_count`. `models/api.py`: `ExportRequest`; `SessionStateResponse` adds
      `letter_export_block_reasons`, `export_preview`
- [x] `store.py`: `export_block_reasons()` (matches, suggestions, name) and
      `letter_export_block_reasons()` (letter out of date, flagged), new texts; `export_blocked`
      reads the common list; `to_response()` fills both new fields
- [x] `errors.py`: `ExportBlockedError` (409, `EXPORT_BLOCKED`); `log.py`: none — Foundation's
      `export_built` and `export_blocked` are used (corrected at this step, standing rule 2)
- [x] Existing tests that assert the old reason texts or the single list updated; a test that a
      flagged letter **does not** appear in `export_block_reasons()` (F2); contract read set
*Covers*: FR-708 (amended), FR-810 (data), FR-904 (amended)

## Step 2 — Layout (`services/export_layout.py`, EX-1, EX-3, EX-12)
- [x] `contact_line`, `resume_lines`, `letter_lines` per domain-entities §4
- [x] Example tests: the sample resume's exact line list; `other` → "Additional"; empty sections
      absent; entry-less skills line is `line`, a skills bullet under an entry is `bullet`; no
      contact line when nothing is set; letter exactly name, contact, greeting, paragraphs,
      closing, name
- [x] Properties (generated contact and items): **EX-1** every item's text exactly once, document
      order within a section, `SECTION_ORDER` across sections, no empty section heading;
      **EX-3** for generated letters; **EX-12** `to_response().export_preview` equals the layout
      functions' output

## Step 3 — Character checks (`services/export_render.py`, C1, C2, EX-5, EX-6)
- [x] `unshowable_characters(lines, fmt)` and the message builder (3 named, "and N more", the
      line quoted at 30 characters)
- [x] Tests: "李明" in the name → exact C1 message for PDF, nothing for DOCX; U+000C in a bullet →
      exact C2 message for DOCX; a character missing only from the **bold** face is caught on a
      bold line; four distinct characters → "and 1 more"
- [x] Properties: a character outside the font always yields the message and never bytes (EX-5);
      any XML-invalid character the same for DOCX (EX-6)

## Step 4 — DOCX renderer (L6–L8, EX-2, EX-4)
- [x] `render_docx(lines, title) -> bytes` with `python-docx`, `Normal` style only, "•" + tab +
      hanging indent, metadata per L8
- [x] Read-back tests (`tests/unit/test_export_docx.py`): paragraphs equal lines one to one for the
      sample resume, the sample letter, a 60-line resume, a 1,000-character line and a 120-character
      unbroken word; bold exactly on name, section and entry runs; every run "Liberation Sans";
      no table, no inline shape, one section, no colour; author and comments empty
- [x] Property **EX-2 (DOCX)**: generated resumes round-trip

## Step 5 — PDF renderer (L6, L8, EX-2, EX-4, EX-5)
- [x] `render_pdf(lines, title) -> bytes` with `fpdf2`, fonts from `app/fonts/`, no fallback fonts,
      runs C1 itself before drawing
- [x] Read-back tests (`tests/unit/test_export_pdf.py`) with `pdfplumber`: whitespace-removed
      equality for the same cases as Step 4, the 60-line resume **asserted to run to at least 3
      pages**, the unbroken word asserted to wrap; the diagnostic scan names the first missing
      line; every glyph's font is the regular or bold subset; no image
- [x] Property **EX-2 (PDF)**: generated resumes round-trip (fewer examples; PDFs are slower)

## Step 6 — Service (`services/export.py`, B1–B6, F1–F8, EX-7 to EX-11)
- [x] `assemble_export_content`, `file_stem`, `package_zip`, `export_files`
- [x] Tests: each block reason's exact 409 message and order; a stale or flagged letter blocks
      `cover_letter` and `both` but **not** `resume`; no letter + letter selected → B2 message;
      pending suggestions never block and export their original text; accepted suggestions export
      their accepted text; names for "Priya Natarajan", "José O'Brien-Lee", "李明", "   "
- [x] Properties: **EX-7** (refused exactly when the reasons say), **EX-8** (stem alphabet,
      never empty, one stem for all three), **EX-9** (zip has exactly two entries, each exactly
      the bytes rendered for it and reading back equal to the single export's layout; restated at
      Step 5), **EX-10** (under a guard that fails any `open` for writing and
      any `tempfile` call, every export succeeds), **EX-11** (session state equal before and after)

## Step 7 — Route (`app/api/export.py`, registered in `main.py`)
- [x] `POST /api/sessions/{sid}/export`, no session lock (F7), `Response` with F6's headers
- [x] API tests asserting messages and headers, not only statuses: DOCX, PDF and zip each opened
      from the response bytes and read back; `Content-Disposition` file name; `Cache-Control:
      no-store`; security headers present; 409 `EXPORT_BLOCKED` text; 422 character text; 422
      no-letter text; 422 bad body; 404 unknown session; export while another request holds the
      session lock still succeeds
*Covers*: FR-801 to FR-811 end to end

## Step 8 — Frontend API layer
- [x] `api/types.ts` (`DocLine`, `ExportPreview`, `ExportContents`, `ExportFormat`, the two new
      response fields), fixtures in `test/session.ts`
- [x] `api/client.ts`: `send()` shared by `request()` and `exportFiles()`; `EXPORT_BLOCKED` in
      `CODES_WITH_OWN_MESSAGE`; file name from `Content-Disposition` with fallback
- [x] `api/unit6.test.ts`: method, URL and body; file name parsed; a 409 envelope becomes an
      `ApiError` whose message is shown; a 422 character message is shown; existing JSON calls
      unchanged

## Step 9 — The real step 9 screen
- [x] `ExportStep.tsx`, `ExportPreview.tsx`, `ExportChoices.tsx` (+ CSS modules) per
      frontend-components.md
- [x] `components/unit6.test.tsx` (RTL): preview shows every line of a fixture in order, sections
      and entries distinguishable; letter panel or the "No cover letter" note; letter options
      disabled with the hint when no letter; pending notice singular and plural, absent at 0, and
      Download still enabled with it; block reasons for the selection (a letter reason appears
      only once a letter option is chosen) and Download disabled while any show; Download sends
      the chosen contents and format; the saved-as line; a refused download shows the server's
      message and keeps the selection; keyboard: radios and Download reachable by Tab

## Step 10 — Wire step 9 into the wizard
- [x] `WizardShell.tsx`: title "Export", renders `ExportStep`, saves the blob through an object URL
      and revokes it, no session reload after a download; placeholder removed
- [x] Shell test: download path calls `exportFiles` once and never `getSession`
- [x] `npm run build` clean

## Step 11 — Walkthrough through the running backend and Vite proxy
- [x] Scripted HTTP (`backend/tests/eval/walkthrough_export.py`) on `SAMPLE_RESUME_WEAK`: export
      with the name cleared (409, exact reason); name restored; resume DOCX, resume PDF and both
      (zip) each read back and compared with `export_preview`; generate a letter, change a
      suggestion decision (letter out of date): `resume` still exports, `both` is refused with
      "Your cover letter is out of date."; a pending suggestion leaves export allowed; name set to
      "李明": PDF refused with the C1 message, DOCX exported as `Resume.docx`. Each check asserts
      the message
- [x] No browser driver: the team clicks through step 9 themselves

## Step 12 — Documentation and summary
- [x] `component-methods.md` and the design-contract test match the built signatures
- [x] `construction/export/code/code-summary.md`: files, tests, defects found, walkthrough,
      differences from the design
- [ ] `aidlc-state.md`, `audit.md`; all gates plus `npm run build`

## Step 13 — Sample files for the team to open
- [ ] `.gitignore` gains `/exports/`
- [ ] Opt-in script `backend/tests/eval/save_sample_exports.py` (needs the API key, like the other
      eval checks): through the HTTP API, parse `SAMPLE_RESUME_WEAK`, run matching and suggestions
      on `SAMPLE_JD`, accept every unflagged suggestion (so the file shows final text), then call
      `POST /export` twice and save the response bytes unchanged as
      `exports/Priya_Natarajan_Resume.docx` and `exports/Priya_Natarajan_Resume.pdf`
- [ ] Before saving, each file is read back and compared with `export_preview` (EX-2), and the
      script prints the line count, page count and byte size. Writing to `exports/` is this test
      script's job; the app itself still writes nothing (EX-10)
- [ ] `git status` shows nothing under `exports/`

---

## Files

**New (backend)**: `app/fonts/` (2 TTF, `LICENSE`, `README.md`), `app/services/export_layout.py`,
`app/services/export_render.py`, `app/services/export.py`, `app/api/export.py`; tests
`test_export_font.py`, `test_export_layout.py`, `test_export_characters.py`,
`test_export_docx.py`, `test_export_pdf.py`, `test_export_service.py`, `export_fixtures.py`,
`tests/api/test_export.py`, `tests/eval/walkthrough_export.py`,
`tests/eval/save_sample_exports.py`
**New (frontend)**: `components/ExportStep.tsx`, `ExportPreview.tsx`, `ExportChoices.tsx`, CSS
modules, `components/unit6.test.tsx`, `api/unit6.test.ts`
**Modified**: `models/export.py`, `models/api.py`, `models/__init__.py`, `store.py`, `errors.py`,
`log.py`, `main.py`, tests touched by the reason texts; `api/types.ts`, `api/client.ts`,
`components/WizardShell.tsx`, `test/session.ts`; `.gitignore`

## Risks to watch

- **PDF read-back depends on `pdfplumber`'s text order.** One column with no tables keeps it
  simple, and the probe matched exactly; the diagnostic scan names the line if it ever does not.
- **PDF speed in the Hypothesis property.** The PDF property runs fewer examples than the DOCX one;
  Step 5 reports the time.
- **Font in the DOCX** (D-1): correct in the file, but shown with a substitute where Liberation
  Sans is not installed. The Step 13 files let the team see this on their own machines.
