# Unit 6 — Export: Business Rules

Every message below is shown to the user as written (NFR-804). No rule here calls the model.

---

## 1. Export — `POST /api/sessions/{sid}/export` `{contents, format}`

Checked in this order; the first failure answers.

| Rule | Check | On failure |
|---|---|---|
| B1 | `contents` is `resume`, `cover_letter` or `both`; `format` is `docx` or `pdf` | Generic validation 422 (the screen offers only these) |
| B2 | If the letter is included, a letter exists | 422 "There is no cover letter to export. Choose the resume only." (the screen disables the option; this is the server's backstop) |
| B3 | `export_block_reasons()` is empty: name set, matches and suggestions not out of date | 409 `EXPORT_BLOCKED`, message = the reasons joined by one space |
| B4 | If the letter is included, `letter_export_block_reasons()` is empty too: letter not out of date, no flagged paragraph | Same 409; B3's reasons first, then the letter's |
| B5 | Every character can be written (§3) | 422, §3 messages; no file |
| B6 | Pending suggestions | **Never block** (FR-808); those lines print their original text (FR-412) |

Block reason texts, in the order they are listed:

| Reason | Text | Blocks |
|---|---|---|
| Matches out of date | "Matches are out of date." | Every export |
| Suggestions out of date | "Suggestions are out of date." | Every export |
| Name empty | "Your name is required before export." | Every export |
| Letter out of date | "Your cover letter is out of date." | Exports that include the letter |
| Letter flagged | "Your cover letter has warnings to resolve." | Exports that include the letter |

A result never generated is never out of date (FR-903.2), so a user who skipped the letter is
never blocked by it.

## 2. Files (decisions 1 and 5)

| Rule | Rule text |
|---|---|
| F1 | Everything is built in memory (`BytesIO`, `bytes`). Nothing is written to disk or a temp file (NFR-102). Reading the bundled font is the only file access |
| F2 | **Stem** from `contact.name`: Unicode NFKD, accents dropped, then every run of characters other than ASCII letters, digits and `-` becomes one `_`; `_` trimmed from both ends; at most 60 characters. "Priya Natarajan" → `Priya_Natarajan`; "José O'Brien-Lee" → `Jose_O_Brien-Lee`. *(Step 6, 2026-12-17)* Letters NFKD cannot decompose are folded by a fixed table first — Ø→O, Ł→L, Đ/Ð→D, Æ→AE, Œ→OE, ß→ss, Þ→Th, ı→i, Ħ→H (and lower case) — so "Øystein Ås" → `Oystein_As`, not `ystein_As` |
| F3 | Names: `<stem>_Resume.<ext>`, `<stem>_Cover_Letter.<ext>`, `<stem>_Application.zip` |
| F4 | Empty stem after cleaning: `Resume.<ext>`, `Cover_Letter.<ext>`, `Application.zip` (e.g. "李明") |
| F5 | `both`: one `.zip` (deflated) holding exactly the resume and the letter, each in the chosen format, named by F3/F4 |
| F6 | Response: `Content-Type` per format (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`, `application/pdf`, `application/zip`); `Content-Disposition: attachment; filename="<name>"`; `Cache-Control: no-store`. F2 makes header injection impossible: no quote, no line break, no non-ASCII |
| F7 | Export changes nothing in the session and takes no session lock: it reads, and assembly and rendering run with no `await` in between, so no edit can interleave (NFR-310 "reads never contend") |
| F8 | Log `export_built` with format, contents, line count and byte count; `export_blocked` with the reason count (Foundation already declared both events; corrected 2026-12-17 at Step 1). Never a name, a line or a file name (SECURITY-03) |

## 3. Characters (decision 4)

| Rule | Format | Check | On failure (422 `INVALID_INPUT`) |
|---|---|---|---|
| C1 | PDF | Every character of every printed line is in the bundled font's character map (the bold face for bold lines). Only the ordinary space is exempt | "The PDF font cannot show "李" (U+674E) in "李明". Please export as DOCX instead." |
| C2 | DOCX | No character XML cannot hold: U+0000–U+0008, U+000B, U+000C, U+000E–U+001F, U+FFFE, U+FFFF | "There is a hidden control character (U+000C) in "Helped with SQL que…". Please remove it on the resume review step." |

- The message names up to **3** distinct characters in order of first appearance, then "and N
  more". An invisible character is named by its code point, so it can still be found.
- The quoted line is the first line that holds the first character, cut at 30 characters with "…";
  characters that do not print (controls, zero-width) are left out of the quote, and a character
  that does not print is named by code point alone, without quotes.
- *(Step 3, 2026-12-17)* C2 names the step where the line can be fixed: "the cover letter step"
  when the line is a letter paragraph, otherwise "the resume review step" (name, contact and resume
  lines are all edited there). Several characters: "There are hidden control characters (U+000C,
  U+0001) in "…". Please remove them on the … step."
- **Never** replaced, dropped or swapped for another font (F3 of the logic model: `fpdf2` alone
  drops it silently).
- C1 runs on PDF only and C2 on DOCX only; a character the PDF font lacks is fine in a DOCX.
- *(Step 5, 2026-12-17)* A soft hyphen (U+00AD) is in the font and is printed as Word prints it:
  invisible, shown as a hyphen only where a line breaks at it. That is the character's meaning, not
  a replacement, so it passes C1; the read-back treats it as invisible, like whitespace.
- C2 is a separate check because `python-docx` raises a `ValueError` for these characters. Without
  C2 the user would get a 500.

## 4. Layout (decisions 2 to 4)

| Rule | Rule text |
|---|---|
| L1 | Resume: name, contact line, then Education, Experience, Projects, Skills, Additional; empty sections left out; each section's items in document order (EX-1) |
| L2 | Heading item → bold entry line; its bullets follow it because they follow it in document order |
| L3 | Entry-less `skills` bullet → plain line, no "•". Every other bullet → "•" with a hanging indent |
| L4 | Letter: name, contact line, "Dear Hiring Manager,", paragraphs, "Sincerely,", name. No date, recipient address or placeholder |
| L5 | Contact line: email, phone, location, then each link, joined by " \| "; fields that are not set are skipped; no line when none are set. It wraps if long |
| L6 | US Letter, 0.75 in margins, one column. Liberation Sans only (regular and bold); black text; no table, image, icon, rule line, header, footer or page number |
| L7 | DOCX: direct formatting on the `Normal` style only. Word's `Heading` styles (theme colour) and `List Bullet` (Symbol-font bullet) are not used. The bullet is a "•" character, a tab and a hanging indent |
| L8 | Document metadata: title "Resume" or "Cover Letter"; author and comments empty (python-docx's template otherwise says "python-docx") |

## 5. Pending notice (decision 7, FR-808)

Shown on step 9 when any suggestion is `pending`; never blocks:
- 1: "1 suggestion has not been reviewed. It will export with its original text."
- N: "N suggestions have not been reviewed. They will export with their original text."
