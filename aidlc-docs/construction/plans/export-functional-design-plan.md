# Functional Design Plan — Unit 6: Export

**Stage**: CONSTRUCTION — Functional Design · **Unit**: `export` (build 6 of 6, the last)
**Owner**: Yunzhu Qiu · **Started**: 2026-12-17T00:15:19Z

**Stories**: US-EXPORT-01 to 04 (all Must; 4 of 23 active stories) · **Wizard step owned**: 9

---

## Step 1 — Analyse unit context

- [x] `unit-of-work.md` §Unit 6, story map, US-EXPORT-01 to 04
- [x] `requirements.md` FR-801 to FR-808, FR-133, FR-705, FR-708, FR-903.2, FR-904, NFR-102,
      NFR-106, NFR-310, NFR-804; `technical-environment.md` §2 (python-docx, fpdf2), §7
- [x] `component-methods.md` export slice
- [x] **Built code**: `store.export_block_reasons()`, `models/export.py`, `models/api.py`,
      `services/shared.build_final_resume_content`, `errors.py`, `log.py`, `api/client.ts`,
      `WizardShell.tsx` step 9 placeholder
- [x] **Probes** (scratchpad, locked versions fpdf2 2.9.0, python-docx 1.2.0): PDF read-back by
      `pdfplumber` is exact with whitespace removed across 17 pages; `fpdf2` silently drops a
      missing glyph; `python-docx` raises on a control character and writes "python-docx" as author

## Step 2 — Questions

- [x] **No questions raised.** The team's nine decisions and the approved documents settle every
      open item; what remained is listed as design choices D-1 to D-11 for approval.

| Would-be question | Settled by |
|---|---|
| Model call? Choices? Zip? | Decision 1, FR-801, FR-802 |
| Section order, other section, skills lines? | Decision 2, FR-803 |
| Letter layout? | Decision 3, FR-705, FR-804 |
| Font, missing characters? | Decision 4 (font named in D-1) |
| Disk, file names? | Decision 5, NFR-102 (cleaning detail in D-5) |
| What blocks, and what for the letter only? | Decision 6, FR-133, FR-904 |
| Pending notice? | Decision 7, FR-808 |
| Screen? | Decision 8 |
| How tests prove it? | Decision 9 |

## Step 3 — Findings from the built code and libraries

- [x] F1 to F10, in `business-logic-model.md` §4. **F2** (a letter problem blocks a resume-only
      export) and **F3** (`fpdf2` silently drops a missing glyph) change behaviour

## Step 4 — Design choices (the team may overrule any)

- [x] D-1 to D-11, in `business-logic-model.md` §5. **D-1 (Liberation Sans)** is the one most worth
      a look: the DOCX names a font many readers will not have installed

## Step 5 — Artifacts

- [x] `export/functional-design/domain-entities.md` — `DocLine`, `ExportPreview`, request and
      result, layout functions, changes to existing entities, invariants EX-1 to EX-12
- [x] `business-rules.md` — B1–B6, block reason texts, F1–F8 files, C1–C2 characters, L1–L8
      layout, pending notice
- [x] `business-logic-model.md` — flow, modules, read-back tests, findings, choices, compliance
- [x] `frontend-components.md` — step 9 screen
- [x] `requirements.md` FR-708, FR-801, FR-803, FR-804, FR-806, FR-904 amended; FR-809, FR-810,
      FR-811 added (76 → 79); `stories.md` US-EXPORT-01 AC 3–4, US-EXPORT-02 AC 1 and AC 4;
      `component-methods.md` export slice

## Step 6 — Approval

- [x] Team approval of this design together with the Code Generation plan — APPROVED 2026-12-17T00:27:43Z
