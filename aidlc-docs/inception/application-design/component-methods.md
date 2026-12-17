# Component Methods: Storywell

**Stage**: INCEPTION — Application Design
**Date**: 2026-11-22

Method signatures and high-level purpose only. Detailed business rules (exact prompt content,
schemas, round-ordering algorithm, etc.) are deferred to Functional Design, per unit, in
Construction.

> **Amended 2026-12-16** by Unit 1's Functional Design. Six signatures changed; each is marked
> inline. Two were corrections of defects the team found during review — `match_requirements()`
> silently discarded the user's FR-211 requirement edits, and `generate_suggestions()`
> contradicted its own docstring on the return type. See
> `aidlc-docs/construction/plans/foundation-functional-design-plan.md` → Step 4.

---

## Foundation Unit

### `app/store.py`

```python
class SessionState:
    # CHANGED 2026-12-16 (Foundation FD Q6): two new `changed` values.
    def mark_dependents_stale(
        self,
        *,
        changed: Literal[
            "resume", "requirements", "suggestion_decision", "confirmed_fact"
        ],
    ) -> None:
        """Set the stale flags for whichever downstream results depend on what changed
        (FR-903). "resume"/"requirements" set all three; "suggestion_decision"/
        "confirmed_fact" set cover_letter only (FR-903.1). A flag is set only if that
        result has actually been generated (FR-903.2)."""

    def clear_stale(self, flag: Literal["matches", "suggestions", "cover_letter"]) -> None:
        """Called by a slice's own regeneration function once it has produced a fresh result.
        A plain setter: the ordering guard lives in require_fresh()."""

    # NEW 2026-12-16 (Foundation FD Q7).
    def require_fresh(
        self, *flags: Literal["matches", "suggestions", "cover_letter"]
    ) -> None:
        """Raises StaleResultError -> 409 if any named flag is stale. Suggestions require
        fresh matches; the cover letter requires fresh matches AND suggestions.

        WIDENED 2026-12-16 (code review): "cover_letter" admitted. No caller in the planned
        flow passes it -- export is gated by export_block_reasons(), not by require_fresh --
        but excluding one member of StaleFlag from a guard that takes StaleFlags meant two
        nearly identical Literals, and the narrower one bought nothing."""

    # NEW 2026-12-16 (Foundation FD Q1): retired-ID tracking.
    def retire_ids(self, *ids: str) -> None:
        """Records IDs removed by an FR-130 edit/merge/split/delete. Retired IDs are never
        reused, so a stale evidence_id or source_id fails FR-423 loudly."""

class SessionStore:
    def create(self) -> SessionState: ...
    def get(self, session_id: str) -> SessionState:   # RENAMED from `sid` 2026-12-16
        """Raises SessionNotFound -> API layer returns 404 (NFR-203). CHANGED 2026-12-16
        (Foundation FD Q8): checks the injected clock for FR-103 lapse, and refreshes
        last_touched on every successful return."""
    def expire_inactive(self) -> None: ...
```

### `app/llm/client.py`

```python
class LLMClient:
    Effort = Literal["low", "medium", "high", "xhigh", "max"]

    async def structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T], effort: Effort = "medium"
    ) -> T:
        """Raises LLMError on refusal/max_tokens/no parsed output (NFR-303).

        WIDENED 2026-12-16 (code review): `effort` is the SDK's own Literal, not the two
        values this project happens to use. Narrowing it here would have made every call
        site a type error against the installed SDK stub. The project still uses only
        `medium` (extraction, matching) and `high` (rewriting, cover letters) per NFR-306;
        that is a usage convention, not a type constraint. Defaults to `medium`."""

class FakeLLMClient(LLMClient):
    """Returns pre-registered fixed Pydantic objects; used by all unit/API tests (NFR-501).

    CHANGED 2026-12-16 (Foundation FD Q10): registration is by schema type, and a registered
    LLMError is raised rather than returned so every unit can test the NFR-303 failure path.
    """

    def register(self, schema: type[BaseModel], result: BaseModel | LLMError) -> None: ...
    def calls(self) -> list[FakeCall]: ...   # (system, user, schema, effort) per call

# NEW 2026-12-16 (Foundation FD Q11): Foundation-owned, the only sanctioned way to embed
# untrusted text in a prompt (NFR-206). Lives in app/llm/prompts/__init__.py.
def wrap_untrusted(tag: Literal["resume", "job_description", "writing_sample"], text: str) -> str: ...
```

### `app/verification/` — **4 modules, not 2** (CORRECTED 2026-12-16)

This section listed all three suggestion checks under `suggestions.py`, and the cut note below
then said the package ships 2 modules. The approved Code Generation plan split them into their
own files (Steps 5, 6 and 25) because the number tokenizer alone is ~200 lines with the heaviest
test file in the project. `suggestions.py` is the composition layer over the two checkers.

```python
# app/verification/numbers.py
def find_number_tokens(text: str) -> list[NumberToken]: ...
def find_unsupported_numbers(proposed: str, sources: list[str]) -> list[str]: ...

# app/verification/verbs.py
def max_level(text: str) -> int: ...
def find_verb_inflation(proposed: str, sources: list[str]) -> list[str]: ...

# NEW 2026-12-16 (Unit 3 FD decision 4, FR-424). In the shared package so Unit 4 can reuse it.
# app/verification/terms.py
def extract_jd_terms(jd_text: str, requirements: list[str]) -> frozenset[str]: ...
def find_unsupported_terms(
    proposed: str, sources: list[str], jd_terms: frozenset[str]
) -> list[str]: ...

# app/verification/suggestions.py
# CHANGED 2026-12-16 (Unit 3 FD): `jd_terms` added, keyword-only and REQUIRED. A default of
# frozenset() would let a caller forget it and the term check would silently never run.
def verify_suggestion(
    proposed: str, source_ids: list[str], known: dict[str, str], *, jd_terms: frozenset[str]
) -> list[str]:
    """Returns flags; empty list means the suggestion passed (FR-420-424)."""
```

Everything is re-exported from `app.verification`, so a caller writes
`from app.verification import find_unsupported_numbers` and need not know which file it is in.

### ~~`app/verification/reordering.py`~~ — **CUT 2026-12-16**

Was `verify_reorder(proposed_order, existing_ids) -> bool` (FR-503–504). Cut with FR-501 to
FR-505; the module is not created. (The "2 modules, not 3" count this note originally carried
was wrong in the other direction once numbers/verbs were split out -- see the section above.)

### `app/verification/matching.py`

```python
def verify_match_evidence(status: str, evidence_ids: list[str]) -> bool:
    """True iff the found<->non-empty and not_found<->empty invariants both hold (FR-222-223).

    Takes the fields, not the model, so it can be applied to an LLM response BEFORE a
    RequirementMatch is constructed -- which is when Unit 2 needs it, since the model's own
    validator refuses to build an invalid combination at all."""

def evidence_invariant_holds(match: RequirementMatch) -> bool: ...   # convenience wrapper
def find_invalid_evidence(matches: list[RequirementMatch], known_ids: set[str]) -> list[str]: ...
# DELETED 2026-12-16T21:00:30Z (team's decision, Unit 2 Functional Design approval). Conflicted
# with team decision 2: it mapped a match whose evidence all failed to resolve to `not_found`,
# where decision 2 makes a `found` without evidence `needs_confirmation`. Unit 2 composes
# find_invalid_evidence() + its own M3/M4 instead, and no other unit needed it. The function and
# its five tests are removed from the codebase.
# def drop_unsupported_matches(...) -> list[RequirementMatch]
    # NFR-304, fails closed: unresolvable -> not_found, partially resolvable -> needs_confirmation
```

The last three were added by Foundation's Functional Design and were never listed here.

### `app/services/shared.py`

```python
# CHANGED 2026-12-16 (Unit 2 Functional Design approval, decision 4): `requirement` added.
# Optional, because FR-330 creates a fact from a flagged suggestion where there is no
# requirement at all. Unit 2's checklist and already_confirmed() both read it as an exact
# text snapshot.
def create_confirmed_fact(
    session: SessionState, *, question: str, answer: str, requirement: str | None = None
) -> ConfirmedFact:
    """Used by follow-up answers (FR-320) and suggestion-screen confirmation (FR-330).

    Allocates the fact id, stores `answer` VERBATIM, appends it to session.facts, and calls
    session.mark_dependents_stale(changed="confirmed_fact") (FR-903.1). The append and the
    staleness call are part of the contract, not the caller's job: a fact that exists without
    its dependents marked is exactly the state FR-903.1 exists to prevent.

    CORRECTED 2026-12-16 (code review): was declared `async def` here while
    business-logic-model.md section 5 declared it synchronous. Nothing in the body awaits -- it
    appends to a list and sets flags -- so the synchronous form is the contract and this
    signature was the one that was wrong. An async declaration would have forced every caller
    in Units 2 and 3 into an await for no I/O.
    """

def build_final_resume_content(session: SessionState) -> list[ResumeItem]:
    """Assembles the 'final resume content' defined term (requirements.md §5):
    accepted/edited suggestion text, original text for rejected/pending/unsuggested lines,
    in their original parsed order. Used by Cover Letter (FR-701) and Export (FR-805).

    CORRECTED 2026-12-16: this docstring still said "in accepted bullet order", a straggler
    the reordering-cut sweep missed. There is no accepted bullet order after the cut.

    The parameter is the SESSION, not a list of items: the function has to see
    session.suggestions to know which text to emit for each item. A version taking
    list[ResumeItem] cannot implement FR-412 at all -- it has no access to the decisions.
    Per-item rule: heading -> unchanged; latest suggestion accepted or edited ->
    proposed_text; rejected, pending, or no suggestion -> the item's original text.
    """

# NEW 2026-12-16 (Foundation FD CQ2): deterministic, runs BEFORE any resume text reaches the
# LLM, so NFR-106 holds by construction. Returns the contact record and the remaining text.
def extract_contact_block(raw_text: str) -> tuple[ContactInfo, str]:
    """FR-132."""

# REMOVED 2026-12-16: get_style_context() -- writing style cut with FR-601 to FR-604.
```

---

## Resume Pipeline Slice

### `app/services/resume.py`

```python
def validate_upload(filename: str, content: bytes) -> Source:
    """V1-V4. Raises InvalidInputError on bad extension, wrong magic bytes, over 5 MB, or
    over 4 pages; returns the confirmed source ("pdf" | "docx") (FR-110-112).

    UPDATED 2026-12-16 (Unit 5 Step 2): was `-> None`. Returning the source removes the
    caller's need to re-derive it from the extension -- which is the claim validate_upload
    just finished checking against the file's own signature.

    The likely-scanned-PDF floor (V6a) is NOT here: it needs the extracted text, so it
    lives in extract_text().

def validate_pasted(text: str) -> None:
    """V5, V6b. Raises InvalidInputError if pasted text is over 20,000 characters or under
    200 (FR-113, FR-114).

    ADDED 2026-12-16 (Unit 5 Step 2). The Resume Pipeline code plan had one
    `validate_upload(filename, content, text)` taking two mutually exclusive inputs. Split
    because correction 6 of the Unit 5 Functional Design approval requires the pasted-text
    route to give its own message: telling someone who has just pasted 40 characters to
    "paste your resume text instead" is advice they have already taken.

def extract_text(content: bytes, source: Source) -> str:
    """Deterministic text extraction via pdfplumber or python-docx. No LLM. Enforces V6a:
    under 200 characters means a scanned image (FR-114). Its output is what
    extract_contact_block() then runs on.

    BytesIO only -- nothing is written to disk or to a temp file (FR-115, NFR-102), which
    test_extraction_never_touches_the_filesystem asserts by patching open/Path.write_*.

def normalise_newlines(text: str) -> str:
    """CRLF and CR to LF, so line numbers are stable across platforms before the LLM is
    given a numbered listing (FR-120)."""

async def parse_resume(
    session: SessionState, text: str, *, llm: SupportsStructured
) -> list[ResumeItem]:
    """FR-120. Group the resume's lines into entries and bullets.

    RESOLVED 2026-12-16 (team's decision, Unit 1 code review): **the LLM groups, code
    verifies.** `execution-plan.md` was right that this is an LLM call; this signature was
    the stale side, and now carries `llm`.

    Runs on the text REMAINING after Foundation's extract_contact_block() (FR-132), so no
    contact detail can reach the prompt (NFR-106). Items carry entry_id and kind
    (requirements.md §7.3).

    Three deterministic checks on the model's output, per the team's decision, in the spirit
    of PR-1 ("the LLM proposes, deterministic code verifies"):

    1. Every item's `text` is copied VERBATIM from a line of the input. Anything the model
       paraphrased, merged, or invented is rejected -- a parsed bullet is later cited as a
       verification source, so a reworded one would corrupt every check downstream.
    2. NO LINE IS LOST. Every non-empty input line appears in exactly one item.
    3. Lines the model could not place are kept under section "other" rather than dropped.

    Check 2 is the one that makes the feature safe to ship: a grouping model that quietly
    omits a bullet produces a resume the user never notices is short. The OPEN ITEM this
    docstring used to carry is closed.

    Historical note, kept so the resolution has its question attached: the open item read
    "execution-plan.md describes this parsing as an LLM call, but this signature has no `llm`
    parameter. One of the two is wrong. Not blocking for Foundation -- contact extraction is
    deterministic and precedes the call either way."
    """

def apply_corrections(
    session: SessionState, edits: list[ResumeItemEdit]
) -> list[ResumeItem]:
    """Edit/section/merge/split/delete/MOVE (FR-130, FR-134). Calls
    session.mark_dependents_stale(changed="resume") if matching has already run.

    `move` added 2026-12-16 (Resume Pipeline FD Q4 = A, FR-134): re-parents a bullet to an
    existing entry, retiring its old ID and minting one under the destination. Creating a new
    heading by hand is out of MVP scope (requirements.md section 10)."""
```

---

## JD & Matching Slice

### `app/services/matching.py`

```python
def validate_jd_text(text: str) -> None:
    """Raises if over 15,000 characters (FR-113)."""

async def extract_requirements(llm: LLMClient, jd_text: str) -> list[str]:
    """FR-210."""

def apply_requirement_edits(
    session: SessionState, edits: list[RequirementEdit]
) -> list[str]:
    """FR-211. Calls session.mark_dependents_stale(changed="requirements") if matching has
    already run (FR-212)."""

# CHANGED 2026-12-16 (Foundation FD gap 2): `requirements` added. The old signature took only
# jd_text, so matching would have re-derived the requirement list from the JD and silently
# discarded the user's FR-211 edits — a conflict with FR-211 and FR-212.
# CHANGED 2026-12-16 (Unit 2 Code Generation, Step 5): the return type is now
# `tuple[list[RequirementMatch], int]`. The int is M3's dropped-evidence count. M3 drops an
# evidence ID the model invented, and how many it dropped is a signal about the model's output
# that NFR-103 lets us log as a count. Discarding it inside the function would mean the only
# record of a bad run is the absence of evidence on a match, which is indistinguishable from a
# resume that genuinely has none. No other unit calls this function.
async def match_requirements(
    llm: LLMClient, items: list[ResumeItem], facts: list[ConfirmedFact],
    requirements: list[str], jd_text: str
) -> tuple[list[RequirementMatch], int]:
    """FR-220-224. `requirements` is the user-edited list (FR-211) and is AUTHORITATIVE; it
    must not be re-extracted from jd_text, which is retained only as context for emphasis
    ordering (FR-310). Headings are eligible evidence (requirements.md §7.3). Calls
    verification/matching.py's verify_match_evidence() on every result internally before
    returning (Q4) — a found status with no evidence never reaches the caller."""
```

### `app/services/follow_up.py`

```python
# CHANGED 2026-12-16 (Unit 2 Functional Design approval, decision 3 and correction 2). Takes
# the SESSION, not a match list, for two reasons the old signature could not serve:
#   - decision 3 stores the questions on the session so a reload keeps them, so the function
#     must write there rather than hand a list back to a caller that would have to do it;
#   - correction 2 says not to re-ask a requirement that already has a confirmed fact, which
#     needs `session.facts` as well as `session.matches`.
# It also makes NO LLM CALL when there is no gap to ask about (correction 3), which is why the
# llm parameter is keyword-only: the call is conditional, not the point of the function.
async def generate_follow_up_questions(
    session: SessionState, *, llm: LLMClient
) -> list[FollowUpQuestion]:
    """FR-301. Caller orders into rounds of 3 by JD emphasis (FR-310)."""

# CHANGED 2026-12-16 (Unit 2, decision 4 and Code Generation Step 7). Three differences:
#   - `question_id: str`, not a FollowUpQuestion. The question lives on the session, and
#     accepting a caller's copy would let a stale browser tab submit against an object that no
#     longer matches stored state. MI-9 (a retired ID is never accepted) needs the lookup.
#   - `answer: AnswerInput`, not `str | None`. Decision 4 has THREE outcomes, not two: a real
#     answer, "no", and "skipped". `None` cannot distinguish the last two, and they are
#     recorded differently on the question.
#   - SYNCHRONOUS. Nothing here awaits; Foundation took the same deviation for
#     create_confirmed_fact().
def record_answer(
    session: SessionState, question_id: str, answer: AnswerInput
) -> ConfirmedFact | None:
    """FR-320-321. Only a real answer creates a fact, linked to its requirement (decision 4).
    "no" and "skipped" are recorded on the question and return None. The match status is never
    changed (decision 5). Delegates to services/shared.py's create_confirmed_fact()."""
```

---

## Suggestions & Verification Slice

### `app/services/suggestions.py`

```python
# CHANGED 2026-12-16 (Foundation FD gap 3): `facts` added and the return type corrected.
# Without `facts`, no FR-320 follow-up answer could ever be cited as a source, even though
# FR-330 adds fact IDs to source_ids. The old `list[Suggestion]` return also contradicted this
# function's own docstring, which already promised the withheld count (FR-430).
# CHANGED AGAIN 2026-12-16 (Unit 3 FD): takes the session. It needs items, matches, facts,
# jd_text and requirements (FR-424 terms) and must allocate and retire IDs (FR-440), so five
# parameters became one -- the same change Unit 2 made to generate_follow_up_questions().
# `style` and `writing_sample` removed with FR-601 to FR-604.
async def generate_suggestions(llm: LLMClient, session: SessionState) -> SuggestionBatch:
    """FR-401, FR-410-411. Targets kind="bullet" items ONLY — headings are never rewritten
    (FR-410 as amended), though a heading may be cited as a source. Calls
    verification/suggestions.py's verify_suggestion() on every candidate internally (Q4);
    drops invalid_source_ids candidates (FR-430). Returns
    SuggestionBatch(suggestions, withheld_count) and commits it to the session after the
    await (P6). Caller must have called session.require_fresh("matches") first (Q7)."""

def decide_suggestion(
    session: SessionState, suggestion_id: str, decision: Literal["accept", "reject", "edit"],
    edited_text: str | None
) -> Suggestion:
    """FR-440-441, FR-412."""

# CHANGED 2026-12-16 (Unit 3 FD): `llm` removed and now synchronous. Re-verification is
# deterministic (FR-331, FR-332); nothing here calls the model.
def confirm_flagged_suggestion_fact(
    session: SessionState, suggestion_id: str, supporting_detail: str
) -> Suggestion:
    """FR-330-333. Calls services/shared.py's create_confirmed_fact(), adds the new fact's id
    to the suggestion's source_ids, then re-runs verify_suggestion() on only that suggestion
    (FR-331-332, FR-432)."""
```

### ~~`app/services/reordering.py`~~ — **CUT 2026-12-16**

Was `generate_reorder_suggestions()` and `decide_reorder()` (FR-501–504). Cut with FR-501 to
FR-505; neither the module nor `app/api/reordering.py` is created.

---

## Cover Letter Slice

### `app/services/cover_letter.py`

```python
# CHANGED 2026-12-16 (Unit 4 FD, F6): returns CoverLetter (paragraphs with source IDs and flags),
# not str. Name and parameters unchanged. Requires generated and current matches AND suggestions
# (G1-G3). Unknown source IDs are removed; each paragraph is checked by
# verification/letter.py's check_paragraph() against its sources plus company and role_title.
# The greeting and closing are constants on CoverLetter; the name is read from ContactInfo at
# display and export time.
async def draft_cover_letter(
    llm: LLMClient, session: SessionState, company: str | None, role_title: str | None,
    *, today: Callable[[], date] = date.today,  # ADDED 2026-12-17 (FR-709): local date, replaceable in tests
) -> CoverLetter:
    """FR-701-706. Calls services/shared.py's build_final_resume_content() (get_style_context()
    was removed with FR-601 to FR-604, 2026-12-16); never infers company/role_title if not supplied (FR-703); generic
    opening fallback if absent (FR-704).

    CHANGED 2026-12-16 (Foundation FD CQ2): returns the letter BODY only. ContactInfo is never
    put in the prompt (NFR-106), so the sign-off name and the contact block are added by
    deterministic code in the export renderers (FR-705, FR-804).

    CHANGED 2026-12-16 (Unit 4 Code Generation Step 11): the function runs
    session.require_fresh("matches", "suggestions") itself (Unit 4 business-rules G3), after
    G1 and G2; the caller need not call it first (Q7).
    """

# NEW 2026-12-16 (Unit 4 FD). Synchronous; no model call.
def edit_letter_paragraph(
    session: SessionState, paragraph_id: str, text: str
) -> CoverLetterParagraph:
    """FR-706. E1-E5: the edit is the user's own words and clears flags; a flagged paragraph
    saved unchanged is rejected. Marks nothing stale."""

# NEW 2026-12-16 (Unit 4 FD, design choice D-5).
def discard_cover_letter(session: SessionState) -> None:
    """FR-708. Retires paragraph IDs; the letter is neither generated nor stale afterwards."""
```

### `app/verification/letter.py` (NEW 2026-12-16, Unit 4 FD)

```python
def find_format_flags(text: str) -> list[str]:
    """placeholder:<text>, greeting, sign_off (FR-705, FR-707)."""

# CHANGED 2026-12-17 (Unit 4 approval change 2): keyword-only `tool_sources` -- texts given to
# the term check only (L3a skills lines), never to the number or verb checks.
def check_paragraph(
    text: str, source_texts: list[str], jd_terms: frozenset[str], *, tool_sources: Sequence[str] = ()
) -> list[str]:
    """FR-707. Unit 3's number, verb and term finders against source_texts, plus format flags.
    No invalid_source_ids short-circuit: unknown IDs are removed by the caller, and a paragraph
    with no sources is still checked."""
```

---

## Export Slice

### `app/services/export.py`

```python
# REWRITTEN 2026-12-17 (Unit 6 Functional Design). The four signatures below replaced the
# original slice: the original raised 422 for an empty name (decision 6 makes it 409 with the
# reasons, F1) and render_docx(content) could not produce two documents for "both" (F9).
# Layout lives in services/export_layout.py, rendering in services/export_render.py.
#
# services/export_layout.py
# def contact_line(contact: ContactInfo) -> str | None
# def resume_lines(contact: ContactInfo, items: list[ResumeItem]) -> list[DocLine]
# def letter_lines(contact: ContactInfo, letter: CoverLetter) -> list[DocLine]
# def export_preview(contact, items, letter: CoverLetter | None) -> ExportPreview  # Step 2
# services/export_render.py
# def unshowable_characters(lines: list[DocLine], fmt: ExportFormat) -> list[str]
# def character_message(lines, fmt) -> str | None        # the C1/C2 text (Step 3)
# def check_characters(lines, fmt) -> None                # raises InvalidInputError 422
# def render_docx(lines: list[DocLine], title: str) -> bytes  # runs the C2 check itself
# def render_pdf(lines: list[DocLine], title: str) -> bytes   # runs the C1 check itself
# services/export.py
# def assemble_export_content(session, contents: ExportContents) -> ExportContent
#     B2 -> InvalidInputError 422; B3/B4 -> ExportBlockedError 409 (EXPORT_BLOCKED)
# def file_stem(name: str) -> str
# def file_name(stem: str, label: str, extension: str) -> str   # F3/F4 (Step 6)
# def package_zip(files: dict[str, bytes]) -> bytes
# def export_files(session, contents: ExportContents, fmt: ExportFormat) -> ExportFile
# All of the above asserted by tests/unit/test_design_contract.py (Step 12, 2026-12-17).
#
# The original declarations are kept below for history.

def assemble_export_content(session: SessionState) -> ExportContent:
    """FR-805, FR-808. Calls services/shared.py's build_final_resume_content(); includes the
    cover letter draft if selected; reports the pending-suggestion count (FR-808).

    CHANGED 2026-12-16: carries session.contact (FR-132) so the renderers can print the
    contact block and the cover-letter sign-off (FR-705, FR-803, FR-804). Raises
    InvalidInputError -> 422 if contact.name is empty (FR-133).
    """

def render_docx(content: ExportContent) -> bytes:
    """FR-803, FR-806 — python-docx, fixed single-column ATS template."""

def render_pdf(content: ExportContent) -> bytes:
    """FR-803, FR-806 — fpdf2, same template as render_docx()."""

def package_zip(files: dict[str, bytes]) -> bytes:
    """FR-802 — when both resume and cover letter are selected."""
```
