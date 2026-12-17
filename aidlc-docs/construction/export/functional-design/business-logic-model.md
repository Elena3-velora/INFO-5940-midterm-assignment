# Unit 6 — Export: Business Logic Model

Built from the team's nine decisions (2026-12-17). No LLM call. Foundation's error envelope,
`log_event()`, security headers and in-memory rule (NFR-102) apply unchanged.

---

## 1. Flow

```
 step 9 screen                      server
 -------------                      ------
 preview  <------------------------ SessionStateResponse.export_preview
 pending notice, block reasons <--- suggestions, export_block_reasons, letter_export_block_reasons
 [Resume|Cover letter|Both] [DOCX|PDF]
 Download ------------------------> B1-B4  (422 / 409 with the reasons)
                                    items = build_final_resume_content(session)
                                    lines = resume_lines() and/or letter_lines()
                                    B5 character check for the format (422 naming it)
                                    render_docx() or render_pdf()  -> bytes, in memory
                                    both: package_zip()
 file saved by the browser <------- bytes + Content-Disposition filename
```

Text alternative: the screen shows the server's preview, the pending notice and the reasons
export is blocked for what is selected. Download sends the choices. The server checks them,
builds the final resume content, lays it out as lines, checks every character can be written
in the chosen format, renders the file in memory, zips two files for "Both", and returns the
bytes with a file name. Errors return the envelope with the server's message.

## 2. Modules and functions

| Module | Function | Does |
|---|---|---|
| `services/export_layout.py` | `contact_line`, `resume_lines`, `letter_lines` | Domain-entities §4. Pure; also called by `SessionState.to_response()` for the preview |
| `services/export_render.py` | `unshowable_characters(lines, fmt) -> list[str]` | C1 (font cmap, bold face for bold kinds) or C2 (XML), distinct, in order |
| | `render_docx(lines, title) -> bytes` | `python-docx`, L6-L8 |
| | `render_pdf(lines, title) -> bytes` | `fpdf2`, L6, L8; fonts registered from `app/fonts/` |
| `services/export.py` | `assemble_export_content(session, contents) -> ExportContent` | B2-B4; raises `InvalidInputError` / `ExportBlockedError` |
| | `file_stem(name) -> str` | F2 |
| | `package_zip(files: dict[str, bytes]) -> bytes` | F5 |
| | `export_files(session, contents, fmt) -> ExportFile` | The whole path; logs F8 |
| `api/export.py` | `POST /api/sessions/{sid}/export` | Returns `Response(content, media_type, headers)` (F6) |

### 2.1 Renderer sketch (same for both formats)

```
for line in lines:
    style = STYLES[line.kind]            # size, bold, space before/after, indent
    text  = "•\t" + line.text  (docx)    # bullet; PDF draws "•" then the text with a hanging indent
    write paragraph / multi_cell(text, style)   # wrapping and page breaks by the library
```

The PDF renderer registers no fallback fonts, and `render_pdf` runs the C1 check itself before
drawing (it does not rely on the caller), so a missing glyph can never be dropped silently.

## 3. Read-back tests (decision 9)

- **DOCX**: `python-docx` reopens the bytes; paragraph texts (bullet prefix removed) equal the line
  texts one to one; name, section and entry runs are bold; every run names Liberation Sans; no
  table, no inline image, one section; no run sets a colour.
- **PDF**: `pdfplumber` (already a dependency) extracts the text of every page; with all whitespace
  removed it equals the lines' texts (with "•" for bullets) with all whitespace removed. Whitespace
  removal is what makes a wrapped line or a word broken mid-word compare correctly; the
  scratchpad probe showed exact equality across 17 pages with a URL broken mid-word. Every
  glyph's font name is the regular or bold subset; no image.
- A diagnostic scan also walks the lines in order and reports the **first line not found** after
  the previous one, so a failure names the line, not only "not equal".
- Equality is stronger than "each line once, in order": it also proves nothing extra was printed.
  Two identical bullets correctly appear twice.
- Cases: the made-up sample resume and letter; a 60-line resume that runs onto 3 pages; one
  1,000-character line; a 120-character word with no space; accented letters, curly quotes,
  dashes, ellipsis, non-breaking space; and a Hypothesis property over generated resumes (EX-2).

## 4. Findings from the built code and the libraries

| ID | Finding | Resolution |
|---|---|---|
| F1 | `component-methods.md`: `assemble_export_content` raises **422** when the name is empty | Decision 6: **409** `EXPORT_BLOCKED` with the reasons |
| F2 | `export_block_reasons()` lists letter problems with the rest, so a stale or flagged letter would block a **resume-only** export | Split into common and letter reasons (decision 6) |
| F3 | **`fpdf2` drops a character its font lacks and only logs it.** Probe: "Li 李明 end" read back as "Li end". A user named 李明 would get a PDF with no name and no error | C1 check before rendering (decision 4) |
| F4 | FR-803's fixed order has no place for the `other` section, so those lines would be lost | "Additional" section (decision 2); FR-803 amended |
| F5 | `python-docx` raises `ValueError` on a control character (probe: U+000C). Nothing upstream strips them, so this would be a 500 | C2 check with a message naming the character |
| F6 | `python-docx`'s default template sets author "python-docx" and comments "generated by python-docx" | Cleared (L8) |
| F7 | Word's `Heading` styles carry a theme colour and `List Bullet` uses the Symbol font: a second font and colour | Direct formatting on `Normal` (L7) |
| F8 | `ExportContent.pending_suggestion_count` is never read | Removed; the screen counts pending suggestions from the session |
| F9 | `component-methods.md` declares `render_docx(content: ExportContent)`; one call cannot produce two documents for "Both" | `render_docx(lines, title)` and `render_pdf(lines, title)`, one document each |
| F10 | No response sets `Cache-Control`; a downloaded resume could be cached by the browser | `no-store` on the export response (F6 of the rules) |

## 5. Design choices made here (the team may overrule any)

| ID | Choice | Why |
|---|---|---|
| D-1 | **Liberation Sans** 2.1.5, regular and bold, SIL OFL 1.1, from the official `liberationfonts` release. The DOCX names the same font | Free to bundle; covers Latin-1, Latin Extended-A, curly quotes, dashes and bullets; Arial-compatible widths. **Trade-off**: a reader without it installed sees Word's substitute in the DOCX (the PDF is always exact). Alternative: DejaVu Sans (wider coverage, wider letters) |
| D-2 | Sizes: name 16 pt, section 12 pt, everything else 10.5 pt, contact 10 pt; US Letter, 0.75 in margins | Plain and common; one font, sizes only |
| D-3 | No page numbers, header or footer | They are lines that are not the user's content, and they would break EX-2's equality |
| D-4 | Contact order: email, phone, location, links; " \| " between | One line, the details recruiters look for first |
| D-5 | File names fold accents to ASCII (José → Jose); a name with no Latin letters gets the fallback | The team's fallback "Resume.docx" implies cleaning can remove everything, which is ASCII cleaning; an ASCII header needs no encoding |
| D-6 | A blocked or impossible export returns no partial file: no zip with one file, no PDF with a dropped character | US-FOUNDATION-04: nothing partial |
| D-7 | Block reasons reworded for grammar ("Matches are out of date.") | They are shown word for word on the screen and in the 409 |
| D-8 | "Cover letter" selected with no letter: 422 with its own message, not 409 | It is not a block the user waits out; there is nothing to export |
| D-9 | The server lays out the lines once (`export_preview`); the screen shows them, the renderers draw them, the tests compare against them | The preview cannot drift from the file; no second copy of the section order in TypeScript |
| D-10 | Defaults on step 9: Resume, DOCX | DOCX has no font limit (C1) and is the usual ATS upload |
| D-11 | The pending notice adds "They will export with their original text." | FR-808 says so; it tells the user what the notice means |

## 6. Extension compliance

| Rule | Status | Note |
|---|---|---|
| SECURITY-03 | Compliant | F8: counts only; no name, line or file name |
| SECURITY-04 | Compliant | Existing middleware covers the download; `no-store` added (F10) |
| SECURITY-05 | Compliant | `Literal` body fields; F2 filename cleaning prevents header injection |
| SECURITY-09 | Compliant | Messages written for users; no paths or library errors (C2 exists so `ValueError` never reaches the user) |
| SECURITY-10 | Compliant | No new package; the font's source URL, version and SHA-256 recorded in `app/fonts/README.md` |
| SECURITY-11 | Compliant | Read-only, no lock, no partial output (D-6) |
| SECURITY-13 | Compliant | Nothing untrusted is deserialized; tests reopen only files this code made |
| SECURITY-15 | Compliant | Every failure maps to the envelope; fail closed (no file) |
| SECURITY-01/02/06/07/08 (auth bullets)/14 | N/A | Per the project scope in `aidlc-state.md` |
| PBT-02 | Compliant | Round trips: render then read back (EX-2); zip then unzip (EX-9) |
| PBT-03 | Compliant | One property per invariant EX-1 to EX-12 (the code plan maps each) |
| PBT-07 | Compliant | Domain generators: contact, items with sections, entries and kinds, text from the font's alphabet with long words |
| PBT-08 | Compliant | Shrinking on; seed printed |
| PBT-09 | Compliant | Hypothesis with pytest |
| Resiliency | Skipped | Opted out |
