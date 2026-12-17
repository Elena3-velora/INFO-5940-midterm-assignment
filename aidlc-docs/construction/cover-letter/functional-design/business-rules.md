# Unit 4 — Cover Letter: Business Rules

Every message below is shown to the user as written (NFR-804). The LLM failure message is
Foundation's uniform "We could not generate that. Please retry." (502).

---

## 1. Generate — `POST /api/sessions/{sid}/cover-letter`

| Rule | Check | On failure |
|---|---|---|
| G1 | Matches have been generated | 409 "Please check your requirements first." |
| G2 | Suggestions have been generated | 409 "Please review the suggestions first." |
| G3 | Matches and suggestions are current (`require_fresh("matches", "suggestions")`) | 409 "Please regenerate matches, suggestions first." (Foundation's message) |
| G4 | `company`, `role_title` at most 100 characters each | Generic validation 422 (the boxes stop at 100) |
| G5 | `company`, `role_title` stripped; blank becomes `None` and its block is left out of the prompt | — |

## 2. Checking the model's letter (before anything is stored)

| Rule | Check | On failure |
|---|---|---|
| L1 | 3 or 4 paragraphs | Whole result is a failed call: 502, nothing stored (D-2) |
| L2 | Each paragraph stripped, 1–1,000 characters | Same as L1 |
| L3 | Each paragraph's `source_ids`: duplicates removed, IDs that name no live resume item or fact **removed**; the number removed is logged | — (decision 4) |
| L3a | *(added 2026-12-17, Unit 4 approval change 2)* **Skills-line sources, for tools only.** If the paragraph names a tool (a term `find_unsupported_terms` would flag) that its sources do not contain, and an **entry-less skills line** of the final resume (`section == "skills"`, `entry_id is None`) contains it, code appends that line's ID to `source_ids`, in document order, one line per tool still missing. Never for numbers or verbs: such a line supports **only** the term check (L4), because numbers and verbs could belong to a different job | — |
| L4 | Claim checks per paragraph (FR-707): `find_unsupported_numbers`, `find_verb_inflation`, `find_unsupported_terms` against the texts of its remaining sources **plus the typed company and role**. *(2026-12-17)* A skills line added by L3a is given to `find_unsupported_terms` only; numbers and verbs are checked against the model's cited sources plus company and role. Item texts come from the final resume content; a fact contributes its **answer** only. Requirement text is never a source (CL-9) | Flags added |
| L5 | Format checks per paragraph (§5) | Flags added |
| L6 | A paragraph with no sources left is still checked: with no source text, any number, any verb above level 1 and any term is flagged, while a plain closing with no claims passes | — |
| L7 | Word count is **not** enforced; the screen shows it (D-2) | — |

The claim checks are Unit 3's three functions, unchanged. `verify_suggestion` itself is not
called: it turns an empty or unknown source list into `invalid_source_ids`, which decision 4
replaces with removal, and which would flag every closing paragraph (F2).

## 3. Commit (after the call returns, nothing awaited — P6)

1. Retire the old letter's paragraph IDs (if any).
2. Store the new letter with fresh `para` IDs, `edited = False`, the stripped company and role.
3. `mark_generated("cover_letter")` (clears its stale flag).
4. Log `cover_letter_generated` with counts only: paragraphs, words, flagged paragraphs, removed
   source IDs (NFR-103).

Regenerating replaces the whole letter, including edits. The **screen** asks first when any
paragraph is `edited` (decision 6); the server does not need to know.

## 4. Edit a paragraph — `PATCH /api/sessions/{sid}/cover-letter/paragraphs/{paragraph_id}`

| Rule | Check | On failure |
|---|---|---|
| E1 | A letter exists and the ID names one of its paragraphs | 422 "That paragraph no longer exists. Please reload." |
| E2 | The letter is current | 409 "Your letter is out of date. Please regenerate it first." (D-6; Foundation's generic message would show the raw flag name `cover_letter`) |
| E3 | `text` non-empty after stripping; at most 1,000 characters (body model and box) | 422 "Please type your version of this paragraph." |
| E4 | If the paragraph has flags, the new text is not `same_text` as the old (whitespace collapsed, case ignored — Unit 3's function) | 422 "Please change the flagged part, or regenerate the letter." |
| E5 | On success: text replaced (stripped), `flags = []`, `edited = True`, `source_ids` kept. **Nothing is marked stale** (CL-7) | — |

An unflagged paragraph may be saved with the same text; it then becomes `edited`.

## 5. Format flags (FR-705, FR-707, D-3)

The model is told not to write these. If it does, the paragraph is flagged rather than silently
changed, so nothing is altered behind the user's back.

| Flag | Rule (case-insensitive) |
|---|---|
| `placeholder:<text>` | Text in square, curly or angle brackets, 1–40 characters, e.g. `[Company Name]` |
| `greeting` | The paragraph starts with "Dear", "To whom it may concern", "Hello", "Hi" or "Greetings" |
| `sign_off` | The paragraph ends with "Sincerely", "Best regards", "Kind regards", "Regards", "Best wishes", "Warm regards", "Yours sincerely", "Yours truly", "Yours faithfully" or "Respectfully", optionally followed by a comma |

## 6. Remove the letter — `DELETE /api/sessions/{sid}/cover-letter` (D-5)

Retires every paragraph ID, sets `cover_letter = None`, `discard_generated("cover_letter")` (so it
is neither generated nor stale), logs `cover_letter_discarded`. Removing when there is no letter
succeeds and changes nothing. Allowed even when the letter is out of date: that is when a user who
does not want a letter needs it most.

## 7. Continue and export (decision 7, FR-708, CL-11)

- **Continue on step 8** (browser, `STEP_GATES[8]`): no letter, or the letter is current and no
  paragraph has flags.
- **Export** (server, `export_block_reasons()`): the existing "Cover letter is out of date." plus
  the new "Your cover letter has warnings to resolve." when any paragraph has flags (D-4).
- Changing a suggestion decision or adding a confirmed fact marks the letter out of date (FR-903.1,
  existing); re-matching or regenerating suggestions does too (existing).

## 8. Flag texts on screen (Unit 3's `flagText`, extended)

| Flag | Text |
|---|---|
| `unsupported_number:40%` | Number not in your sources: 40% |
| `verb_inflation:led` | Stronger verb than your sources: led |
| `unsupported_term:AWS` | Not in your sources: AWS |
| `placeholder:[Company]` | Placeholder to replace: [Company] |
| `greeting` | Remove the greeting. We add "Dear Hiring Manager," for you. |
| `sign_off` | Remove the sign-off. We add "Sincerely," and your name for you. |
