# Business Rules — Unit 3: Suggestions & Verification

Only what is new to this unit. Messages are shown to the user as written (NFR-804).

---

## 1. Generation

| # | Rule | Result |
|---|---|---|
| G1 | Matching must have run | 409 "Please check your requirements first." |
| G2 | Matching must be current | 409 (Foundation `require_fresh` message) |
| G3 | No bullets | No LLM call; empty batch, marked generated |
| G4 | LLM failure | 502 uniform message; previous suggestions and decisions kept |
| G5 | Pipeline S1–S7 | As in `business-logic-model.md` §2.3 |

**A fact's source text is its answer only, never its question.** A confirm-created fact's
question contains the proposed text itself (§3), so including the question would let a
suggestion support its own claim.

**An evidence bullet may get no suggestion** (FR-410 as amended). No placeholder appears; the
bullet keeps its original text (FR-412).

---

## 2. Decisions (`PATCH …/suggestions/{id}`, body `{decision, text?}`)

| # | Rule | Message |
|---|---|---|
| E1 | ID must name a current suggestion | 422 "That suggestion no longer exists. Please reload." |
| E2 | Suggestions must be current | 409 (Foundation `require_fresh` message) |
| A1 | `accept` needs no flags (FR-431) | 422 "Please edit this suggestion before accepting it." |
| R1 | `reject` is always allowed | — |
| E3 | `edit` needs `text`, stripped, 1–1,000 characters | 422 "Please type your version of this line." / "Please keep this line under 1,000 characters." |
| E4 | `edit` of a **flagged** suggestion may not be `same_text` as its current text (FR-441) | 422 "Please change the flagged part, or reject this suggestion." |

**After a successful edit**: `proposed_text = text`, `flags = []`, `status = "edited"`. The
user's words are confirmed by authorship (FR-441), so they are not re-verified. The model's text
is not kept (D-8); the original line always is.

**Changing a decision later** is allowed in every direction (FR-440). Accepting an edited
suggestion keeps the user's text. A decision that changes neither status nor text marks nothing
stale (D-7); any other marks only the cover letter (FR-903.1).

`text` is ignored for `accept` and `reject`.

---

## 3. Confirm (`POST /facts`, body `{suggestion_id, answer}`)

| # | Rule | Message |
|---|---|---|
| C0 | E1 and E2 apply | As above |
| C1 | The suggestion must have flags (FR-330: "on a flagged suggestion") | 422 "This suggestion has no warning to confirm." |
| C2 | `answer` stripped, 1–1,000 characters (A6) | 422 "Please tell us what makes this true." / "Please keep your answer under 1,000 characters." |

The question is written by code: `Is this true? <proposed_text>`, cut to 500 characters. The
answer is stored byte-identically. Status is unchanged; flags are replaced by the re-check, so
some may remain. The user may confirm again (each fact is one more source), edit, or reject.

---

## 4. Term detection (FR-424)

Algorithm in `business-logic-model.md` §5. Rules a test must pin:

| # | Case | Expected |
|---|---|---|
| T-a | JD: "Experience with AWS." Proposal adds "AWS"; sources do not mention it | Flagged `unsupported_term:AWS` |
| T-b | Same, but a cited source says "aws" | Not flagged |
| T-c | JD: "Strong SQL skills." Proposal: "Strong analysis of sales data" | `Strong` is not a term |
| T-d | JD title "Required Qualifications", body "qualifications include…" | `Qualifications` is not a term |
| T-e | JD: "tools such as Docker and Tableau" | `Docker`, `Tableau` are terms |
| T-f | JD: "CI/CD pipelines" | `CI`, `CD` are terms |
| T-g | Term `Go` from the JD; proposal says "go live" | Not flagged (exact-case trigger) |
| T-h | Proposal identical to a cited source | No `unsupported_term` flag |
| T-i | JD: "We use pandas" (lowercase only) | Not a term — known limitation |

**Known limitations**, each with a test pinning current behaviour:
- A name written only in lowercase (`pandas`, `scikit-learn`) is never a term.
- A name that appears only at a sentence or line start in the JD (`- Python, SQL`) misses T4;
  `SQL` is still caught by T1.
- A hyphenated token is one term: `Spark-based` does not match `Spark`.
- The check guards suggestions only. Unit 4 may reuse `extract_jd_terms()` for the cover letter;
  NFR-504's cover-letter half is Unit 4's.

---

## 5. Step gate and continue (FR-444)

Continue from step 7 when `suggestions_generated` and not `stale.suggestions` (D-2). Pending
suggestions never block (FR-808); they export with their original text (FR-412).

---

## 6. Required tests (by name)

1. **The original bullet is always a source**: the model omits it; the suggestion still has it.
2. **No suggestion for an evidence bullet is allowed**: the model returns nothing for it; no
   suggestion, no error, bullet unchanged in final content.
3. **A heading ID from the model is dropped** and not counted as withheld.
4. **Two rewrites for one bullet keep the first.**
5. **An unknown cited source is withheld and counted** (FR-430).
6. **Group is set by code**: an evidence bullet is `jd` even when the model's reason says
   otherwise; a non-evidence bullet is `wording`.
7. **Saving flagged text unchanged is rejected** — including a whitespace-only or case-only
   change — and the suggestion is unchanged afterwards.
8. **Confirm re-checks one suggestion only**: two flagged suggestions, confirm one, the other's
   flags and status are byte-identical.
9. **Confirm with a supporting fact clears `unsupported_term`** and the suggestion becomes
   acceptable without an edit (FR-432).
10. **Regenerate resets decisions and retires IDs**; a PATCH to an old ID returns 422.
11. **A failed generation keeps the old suggestions and decisions.**
12. **T-a to T-i** above.
13. **A fact's question is not a source**: a confirm-created fact whose answer does not support
    the claim leaves the flag in place.
