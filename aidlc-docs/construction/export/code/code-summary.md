# Unit 6 — Export: Code Summary

**Unit**: `export` (build 6 of 6) · **Plan**: `construction/plans/export-code-generation-plan.md`
(Steps 0–13) · **Design**: `construction/export/functional-design/` · **Written**: 2026-12-17

No LLM call anywhere in this unit. Every step ended with all gates green (checked by each gate's
own exit code), then a commit and a push.

---

## 1. Files

| Area | New | Modified |
|---|---|---|
| Font | `app/fonts/` — Liberation Sans 2.1.5 Regular and Bold, `LICENSE` (OFL 1.1), `README.md` (source, SHA-256), `__init__.py` (paths) | — |
| Backend | `app/services/export_layout.py`, `export_render.py`, `export.py`; `app/api/export.py` | `models/export.py`, `models/api.py`, `models/__init__.py`, `store.py` (split reasons, preview), `errors.py` (`ExportBlockedError`), `main.py` |
| Backend tests | `test_export_font.py`, `test_export_models.py`, `test_export_layout.py`, `test_export_characters.py`, `test_export_docx.py`, `test_export_pdf.py`, `test_export_service.py`, `export_fixtures.py`, `export_readback.py`, `tests/api/test_export.py`, `tests/eval/walkthrough_export.py`, `tests/eval/save_sample_exports.py` | Five tests that asserted the old single reason list and texts; `walkthrough_cover_letter.py` (new reason text and list); `test_design_contract.py` (+14 signatures) |
| Frontend | `ExportStep.tsx`, `ExportPreview.tsx`, `ExportChoices.tsx` (+ CSS modules), `exportText.ts`, `api/unit6.test.ts`, `components/unit6.test.tsx` | `api/types.ts`, `api/client.ts` (shared `send()`, `exportFiles`, `EXPORT_BLOCKED`), `state/reducer.ts` (`request-finished`), `WizardShell.tsx`, `test/session.ts`, `WizardShell.test.tsx`, `reducer.test.ts` |
| Repo | — | `.gitignore` (`/exports/`) |

## 2. Tests

| Gate | Result |
|---|---|
| Backend `pytest` | **1,289 passed**, 5 opt-in eval deselected (1,137 before Unit 6: +152) |
| Coverage | 100% on all six new modules; **99%** overall |
| Frontend `vitest` | **256 passed** (227 before: +29) |
| `ruff`, `ruff format`, `mypy` (52 files), `tsc`, `eslint --max-warnings 0`, `npm run build` | Clean |

Properties, one per invariant: EX-1 (each item once, section order), EX-2 (DOCX and PDF round
trips over generated resumes, with long unbroken words), EX-3 (letter layout), EX-5 and EX-6
(an unwritable character always refuses, never returns bytes), EX-7 (refused exactly when the
reasons say, with the exact message), EX-8 (file stem alphabet, idempotent), EX-9 (zip round
trip), EX-10 (no file opened for writing, no temp file, under a guard that is itself tested),
EX-11 (session unchanged), EX-12 (response preview equals the layout). EX-4 is example-tested
(font on every DOCX run and every PDF glyph, no colour, table, image or drawing).

Every key assertion was mutation-checked once from a scratch backup; all mutations were caught
except one, which exposed dead code (§3, item 2).

## 3. Found during generation

| # | Finding | What was done |
|---|---|---|
| 1 | Foundation already declares `export_built` and `export_blocked` log events; the design named two new ones | Existing events used; design corrected before code (Step 1) |
| 2 | The C1 "ordinary space is exempt" rule is dead code: U+0020 is in the font. The mutation that removed it survived | Exemption removed; behaviour identical (Step 3) |
| 3 | `fontTools` has no type stubs and is only an indirect dependency; `uv` is not on PATH to declare it | The character map is read through `fpdf2`'s own font loader, the same object that draws the PDF (Step 3) |
| 4 | The regular and bold faces have identical character maps | The bold-face test substitutes a reduced map; the check still uses the face each line is printed in (Step 3) |
| 5 | Renders are not byte-repeatable (DOCX zip timestamps, PDF creation date) | EX-9 restated: zip entries are exactly the rendered bytes and read back equal to the single export's layout (Step 5) |
| 6 | `fpdf2` prints a soft hyphen (U+00AD) as Word does: invisible unless a line breaks at it | Recorded as correct; the read-back treats it as invisible (Step 5) |
| 7 | NFKD cannot fold Ø, Ł, ß, Æ, Œ, Đ, Þ: "Øystein Ås" became `ystein_As` | Folding table added: `Oystein_As`, `Lukasz_Walesa` (Step 6) |
| 8 | Retry after a failed download would have replayed the previous session mutation | The attempt records the download; Retry downloads again (Step 10) |

## 4. Differences from the approved design

All are recorded in the design documents with dated notes; none changes what the user is promised.

1. Log events are Foundation's `export_built` / `export_blocked` (§3, item 1).
2. C1 has no space exemption (dead code, §3, item 2).
3. C2's message names the step where the line is fixed: "the cover letter step" for a letter
   paragraph, otherwise "the resume review step". Characters that do not print are named by code
   point alone and left out of the quoted line (business-rules §3).
4. EX-9 restated (§3, item 5).
5. File-name folding table (§3, item 7).
6. `render_docx` runs the C2 check itself, as `render_pdf` runs C1, so neither renderer depends on
   its caller.
7. Four helpers not named in the original slice: `export_preview`, `character_message`,
   `check_characters`, `file_name`. All in `component-methods.md` and the contract test.
8. Shell: the download bypasses `onMutate`, adds reducer action `request-finished`, and Retry
   re-downloads (frontend-components §7).
9. A character refusal (422) is not logged; the design logs `export_blocked` for block reasons only.

## 5. Walkthrough (Step 11) — 22 of 22 checks passed

Live backend through the Vite proxy, `SAMPLE_RESUME_WEAK` parsed by the real model (14 items, name
"Priya Natarajan"), 7 suggestions with 6 accepted and 1 left pending.

| Check | Result |
|---|---|
| Empty name: listed on the session, export 409 `EXPORT_BLOCKED` "Your name is required before export." | Pass |
| Resume DOCX and PDF: 200, `Priya_Natarajan_Resume.*`, `Cache-Control: no-store`, read back equal to `export_preview` (20 lines, 1 page) | Pass |
| 1 pending suggestion did not block | Pass |
| Both with no letter: 422 "There is no cover letter to export. Choose the resume only." | Pass |
| Both as PDF: one `Priya_Natarajan_Application.zip` with exactly the two files, each read back | Pass |
| Letter DOCX read back; name first, greeting, "Sincerely,", name last, no placeholder | Pass |
| A decision change makes the letter out of date: resume still exports; both refused with "Your cover letter is out of date." | Pass |
| Name "李明": PDF 422 with the exact C1 message; DOCX exported as `Resume.docx` | Pass |

**Did not work**: nothing failed. **Not shown by the walkthrough**: the model wrote no flagged
letter paragraph this run, so the flagged-letter path was not exercised live (it is covered by the
unit and API tests). The "rejected line prints its original text" check compares the file with the
server's preview; it does not separately name the line. Server log: counts only; no name, line or
file name; no errors.

## 6. Sample files (Step 13)

`backend/tests/eval/save_sample_exports.py` (opt-in; real model; both servers) parsed
`SAMPLE_RESUME_WEAK` (14 items), ran matching and suggestions on `SAMPLE_JD`, accepted all 7
unflagged suggestions, and saved the two `POST /export` responses unchanged. Each file was read back
equal to `export_preview` before it was saved.

| File (git-ignored `exports/`) | Lines | Size |
|---|---|---|
| `exports/Priya_Natarajan_Resume.docx` | 20 | 37,421 bytes |
| `exports/Priya_Natarajan_Resume.pdf` | 20, 1 page | 28,374 bytes |

The PDF was also opened and looked at: one column, Liberation Sans only, bold name, sections and
entries, "•" bullets with a hanging indent, black text.

**Observation for the team (not an export defect)**: Unit 5's heading-continuation rule merges a
heading with the line under it, so entries print as one line with their dates, e.g. "Student
Assistant, Lakeview State College Admissions Office September 2025 - May 2026". Export prints
exactly what the parser produced (EX-1). The user can split the line on the step 2 review screen.

## 7. Approval fixes (2026-12-17)

Unit 6 Code Generation was approved with three fixes. The team clicked through all nine steps in a
browser and downloaded all six export combinations with no errors.

| # | Fix | What changed | Proof |
|---|---|---|---|
| 1 | `unit6.test.ts` "posts the contents and format…" failed on Node 20 and 22 | The stubbed `fetch` returns Node's own `Response`, so `blob()` gives Node's `Blob`, which jsdom's `FileReader` rejects. `bytesOf()` now uses `Blob.arrayBuffer()` when the Blob has it and falls back to `FileReader` (jsdom's Blob) otherwise. The assertion is unchanged | Passes on Node 20, 22, 24, 26 |
| 2 | `WizardShell.test.tsx` "writes nothing to localStorage" failed on Node 26 | Node 25+ defines its own global `localStorage`, undefined without `--localstorage-file`, shadowing jsdom's. The test now installs a recording in-memory `Storage` and asserts three things: `setItem` never called, length 0, no own properties. That is stricter than the old single `Object.keys` check | Passes on all four; a planted `localStorage.setItem` fails it on Node 20 and 26 |
| 3 | Multi-line headings printed as a run-on ("Finger Lakes Health Collective June 2026 - August 2026") | **Design first**: Unit 5 `business-logic-model.md` §2.1 and §2.3, `business-rules.md` §2a, property **P-RP-15**, Foundation `business-rules.md` merge row. **Code**: `assemble_heading_text()` joins a heading's lines with ` \| `; bullets keep the single space. Used for model-returned multi-line headings and for §2.3 continuation merges | See below |

**Fix 3 safety checks.** RI-2 is unaffected: only the text changes, not which items are headings
(`test_the_merged_heading_still_heads_exactly_one_entry` still passes with the new text). Grounding:
P-RP-2 now asserts that each item's text can be built from a run of input lines assembled *as its
kind is*, and P-RP-15 asserts that the bar join has the space join's words in the same order.
Verification: the term check reads source tokens with `[A-Za-z0-9]…`, so `|` adds no word. The
number and verb checks gave identical results on four heading samples with either join. The one
difference, the sentence-start flag after "Co.", is discarded for sources. Headings are never the
proposed text (FR-410). Export: a new test builds the heading through grouping and entries, then
checks that the preview shows it and that the DOCX and PDF read back equal to the preview. `|` is
in the bundled font, and the contact line has always printed with ` | `.

**Mutation checks.** Setting the separator back to a space fails 7 tests. Stripping a bullet mark
from every heading line, not just the first, fails 2. That second case was a real bug in the first
version of the helper, caught before it was committed.

**Real API.** The opt-in parse eval (`tests/eval/test_parse_smoke.py`) now builds its "copied from
the resume" set by kind. Run once against the real API on 2026-12-17 and passed: 4 entries,
`Data Analyst Intern, Finger Lakes Health Collective | June 2026 - August 2026`.

**Known limitation.** A single phrase that wraps across two heading lines prints with a bar inside
it. Code cannot tell a wrapped label from two separate labels without guessing. The user fixes it
with Edit on step 2.

**Gates after the fixes**: 1,296 backend tests (+7) and 256 frontend tests on Node 20.20.2,
22.24.0, 24.24.0 and 26.15.0. ruff, ruff format, mypy (52 files), tsc and eslint are clean.
