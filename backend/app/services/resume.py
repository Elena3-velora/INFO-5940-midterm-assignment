"""Resume intake, parsing, and correction (Unit 5 — Resume Pipeline).

Pipeline order is load-bearing for privacy:

    validate_upload -> extract_text -> extract_contact_block -> parse_resume

The first three are deterministic and all precede the single LLM call, so no
contact detail can reach a prompt (NFR-106) -- not because a prompt builder
remembers to exclude it, but because it has already been removed from the text
the prompt is built from.
"""

from __future__ import annotations

import io
import re
from collections.abc import Iterator
from contextlib import contextmanager

from app.errors import InvalidInputError, LLMError
from app.llm.client import SupportsStructured
from app.llm.prompts.resume import PARSE_SYSTEM, numbered_lines, parse_prompt
from app.log import LogEvent, log_event
from app.models.api import ResumeItemEdit
from app.models.parsing import ParsedGrouping
from app.models.resume import ContactInfo, ContactUpdate, ResumeItem
from app.services.grouping import (
    SECTION_PREFIX,
    AssembledItem,
    apply_checks,
    assemble_text,
    build_entries,
)
from app.store import SessionState

#: FR-112. Bytes, not megabytes, so the comparison needs no conversion.
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 4
#: FR-113.
MAX_PASTED_CHARS = 20_000
#: FR-114. Below this there is nothing to parse, whichever route it arrived by.
MIN_TEXT_CHARS = 200

_PDF_SIGNATURE = b"%PDF"
#: DOCX is a ZIP. "PK\x03\x04" is a plain archive; the other two are the empty
#: and spanned forms, which a real .docx will not be but which identify the
#: format rather than something else entirely.
_ZIP_SIGNATURES = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")

Source = str  # "pdf" | "docx" | "text"


def _extension(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def validate_upload(filename: str, content: bytes) -> Source:
    """Validate an uploaded file and return its source kind (FR-111 to FR-113).

    First failure wins, so the user gets one clear reason rather than a list of
    everything wrong at once. Every message is user-facing and is rendered
    verbatim by the browser (NFR-804).

    Does NOT check the 200-character floor: that needs the extracted text, so it
    lives in `extract_text`.
    """
    extension = _extension(filename)
    if extension not in ("pdf", "docx"):
        # V1
        raise InvalidInputError("Please upload a PDF or DOCX file, or paste your resume text.")

    # V2 -- FR-111 requires BOTH extension and signature. An extension alone is
    # a claim by whoever named the file; the signature is the file's own account
    # of itself, and a mismatch is the case worth catching.
    if extension == "pdf" and not content.startswith(_PDF_SIGNATURE):
        raise InvalidInputError("That file isn't a valid PDF. Please re-save it and try again.")
    if extension == "docx" and not content.startswith(_ZIP_SIGNATURES):
        raise InvalidInputError("That file isn't a valid DOCX. Please re-save it and try again.")

    # V3
    if len(content) > MAX_UPLOAD_BYTES:
        raise InvalidInputError("That file is over 5 MB. Please upload a smaller file.")

    # V4
    if extension == "pdf":
        pages = _count_pdf_pages(content)
        if pages > MAX_PDF_PAGES:
            raise InvalidInputError(
                f"That PDF is {pages} pages. Please upload a resume of 4 pages or fewer."
            )

    return extension


def validate_pasted(text: str) -> None:
    """Validate pasted resume text (FR-113, FR-114)."""
    # V5
    if len(text) > MAX_PASTED_CHARS:
        raise InvalidInputError(
            f"That's {len(text)} characters, over the 20,000 limit. Please shorten it."
        )
    # V6b -- the paste route's own message. Telling someone who has just pasted
    # 40 characters to "paste your resume text instead" is advice they have
    # already taken (FR-114, amended 2026-12-16).
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise InvalidInputError(
            "That's too short to be a resume. Please paste your full resume text."
        )


def _count_pdf_pages(content: bytes) -> int:
    import pdfplumber

    # BytesIO throughout: nothing is written to disk or a temp file (FR-115).
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return len(pdf.pages)


def extract_text(content: bytes, source: Source) -> str:
    """Deterministic text extraction. No LLM (FR-120, Q1 = A).

    Raises on the V6a scanned-PDF case: a PDF that yields almost no text is
    almost always an image, and the user cannot tell that from the file.
    """
    if source == "pdf":
        text = _extract_pdf(content)
    elif source == "docx":
        text = _extract_docx(content)
    else:  # pragma: no cover - pasted text does not reach this function
        raise InvalidInputError("Please upload a PDF or DOCX file, or paste your resume text.")

    # V6a
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise InvalidInputError(
            "We couldn't read any text from that file — it may be a scanned image. "
            "Please paste your resume text instead."
        )
    # No log_event here. The ROUTE logs resume_extracted, with the session id;
    # logging it again from this function emitted a second, SESSIONLESS copy on
    # the two file paths only -- useless for tracing and misleading in a count.
    # Found by reading the real server's log during the Step 13.5 walkthrough.
    return text


def _extract_pdf(content: bytes) -> str:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _extract_docx(content: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(content))
    lines = [p.text for p in document.paragraphs]
    # Tables hold real resume content often enough that skipping them would lose
    # whole sections of a two-column layout.
    for table in document.tables:
        for row in table.rows:
            lines.extend(cell.text for cell in row.cells)
    return "\n".join(lines)


def normalise_newlines(text: str) -> str:
    """Collapse Windows and old-Mac line endings so line numbering is stable."""
    return re.sub(r"\r\n?", "\n", text)


async def parse_resume(
    session: SessionState, text: str, *, llm: SupportsStructured
) -> tuple[list[ResumeItem], bool]:
    """Group the resume's lines into entries (FR-120). ONE LLM call.

    Returns (items, grouping_failed). `grouping_failed` drives the review
    screen's extra notice (§3); it is NOT an error, and the caller commits the
    items either way -- the user is never stuck on the upload screen.

    Runs on the text REMAINING after extract_contact_block() (FR-132), so no
    contact detail can reach the prompt (NFR-106, P-RP-7). That ordering, not a
    filter, is the enforcement mechanism.

    No application-level retry on failure (Q2 = A, team's decision 2026-12-16):
    `structured()` already retries transient failures once (NFR-307), so a retry
    here would be a second LLM call for one flow, against NFR-405.
    """
    lines = numbered_lines(text)
    if not lines:
        return [], False

    try:
        grouping = await llm.structured(
            system=PARSE_SYSTEM,
            user=parse_prompt(text),
            schema=ParsedGrouping,
            effort="medium",  # NFR-306: extraction, not rewriting.
        )
    except LLMError:
        return _fallback_items(session, lines), True

    checked = apply_checks(grouping, lines)
    if checked.from_model == 0:
        # §3: "no items at all, or every item dropped by C1-C3". Lines the model
        # merely MISSED are not this case -- C5 turned those into `other` items
        # and the user sees them, which is a usable parse.
        return _fallback_items(session, lines), True

    log_event(
        LogEvent.resume_parsed,
        session_id=session.session_id,
        count=len(checked.items),
    )
    return build_entries(checked.items, ids=session), False


def _fallback_items(session: SessionState, lines: list[str]) -> list[ResumeItem]:
    """P-RP-5: one item per non-empty line, all `other`, in document order.

    Every item is entry-less, the fallback having produced no headings at all --
    which §2.2's "a bullet with no heading above it" rule already covers, so this
    needs no special case in build_entries.
    """
    log_event(LogEvent.grouping_fallback, session_id=session.session_id, count=len(lines))
    return build_entries(
        [
            AssembledItem(text=assemble_text([line]), section="other", kind="bullet")
            for line in lines
        ],
        ids=session,
    )


# Foundation business-rules.md §4, verbatim. Defined once here so a message can
# never drift between two call sites.
_GONE = "That item no longer exists. Refresh the page to see your current resume."
_CROSS_ENTRY_MERGE = (
    "These bullets belong to different entries. A merged bullet has to sit under one "
    "heading — edit them separately, or move one first."
)
_HEADING_MERGE = "A heading can't be merged with a bullet."
_HEADING_DELETE = "Delete the bullets under this heading first, or delete the whole entry."
_EMPTY_EDIT = "An item can't be empty. Delete it instead."
_MOVE_HEADING = "A heading can't be moved on its own."
_DEAD_ENTRY = "That heading no longer exists."
_BULLET_SECTION = "A bullet takes its section from its heading. Change the heading instead."
_SAME_ITEM_MERGE = "Select two different bullets to merge."
_HEADING_SPLIT = "A heading can't be split. An entry has exactly one heading — edit it instead."


def apply_corrections(session: SessionState, edits: list[ResumeItemEdit]) -> None:
    """Apply FR-130 and FR-134 corrections in order. All or nothing (P6).

    Each edit is validated against the list as it stands when that edit runs, so
    a sequence that deletes an item and then edits it fails on the second edit
    with _GONE rather than silently succeeding against a stale snapshot. That
    rules out validating the whole batch up front -- edit 2's legality can
    depend on edit 1 -- so the batch is applied and rolled back on rejection
    instead.

    Rollback restores the items, the ID counters and the retired set, because a
    rejected batch must not consume IDs: a user who merges and gets a 422 would
    otherwise see their next successful merge mint `exp1.b7` with b3 through b6
    retired against nothing.
    """
    with _all_or_nothing(session):
        for edit in edits:
            _apply_one(session, edit)

    session.mark_dependents_stale(changed="resume")
    log_event(
        LogEvent.items_corrected,
        session_id=session.session_id,
        count=len(edits),
    )


@contextmanager
def _all_or_nothing(session: SessionState) -> Iterator[None]:
    """Restore every piece of state a correction can touch, on any failure.

    Reaches into `_counters` and `_retired` deliberately. They are private to
    stop callers minting IDs by hand, not to stop this module restoring them;
    the alternative -- a public rollback API on SessionState -- would be a
    Foundation change for one caller.
    """
    items = list(session.resume_items)
    counters = dict(session._counters)
    retired = set(session._retired)
    try:
        yield
    except Exception:
        session.resume_items = items
        session._counters = counters
        session._retired = retired
        raise


def _apply_one(session: SessionState, edit: ResumeItemEdit) -> None:
    items = session.resume_items
    match edit.operation:
        case "edit":
            index = _index_of(items, edit.item_ids[0])
            assert edit.text is not None  # the model validator guarantees it
            if not edit.text.strip():
                raise InvalidInputError(_EMPTY_EDIT)
            # The ID, entry_id, kind and section all survive an edit.
            items[index] = items[index].model_copy(update={"text": edit.text})

        case "section":
            _change_section(session, edit)

        case "merge":
            _merge(session, edit)

        case "split":
            _split(session, edit)

        case "delete":
            index = _index_of(items, edit.item_ids[0])
            item = items[index]
            if item.kind == "heading" and any(
                other.entry_id == item.entry_id and other.id != item.id for other in items
            ):
                raise InvalidInputError(_HEADING_DELETE)
            session.retire_ids(item.id)
            del items[index]

        case "move":
            _move(session, edit)


def _index_of(items: list[ResumeItem], item_id: str) -> int:
    """Position of a LIVE item, or 422. Covers retired and unknown IDs alike."""
    for index, item in enumerate(items):
        if item.id == item_id:
            return index
    raise InvalidInputError(_GONE)


def _change_section(session: SessionState, edit: ResumeItemEdit) -> None:
    """RI-4 decides who may change a section (business-rules.md §3)."""
    items = session.resume_items
    index = _index_of(items, edit.item_ids[0])
    item = items[index]
    assert edit.section is not None  # the model validator guarantees it

    if item.kind == "heading":
        # The whole entry moves: RI-4 admits no other outcome.
        for position, other in enumerate(items):
            if other.entry_id == item.entry_id:
                items[position] = other.model_copy(update={"section": edit.section})
        return

    if item.entry_id is not None:
        # A bullet cannot differ from its heading. The frontend does not offer
        # the control; the server rejects it anyway (Cross-Unit Constraint 2).
        raise InvalidInputError(_BULLET_SECTION)

    items[index] = item.model_copy(update={"section": edit.section})


def _merge(session: SessionState, edit: ResumeItemEdit) -> None:
    items = session.resume_items
    # NEW RULE (Unit 5, 2026-12-16): Foundation's §4 table says nothing about an
    # item named twice, and the first implementation crashed with an IndexError
    # on ["skl1", "skl1"] -- a 500 from a request the schema accepts. Found by
    # property test_ri_1_every_heading_still_has_an_entry_id.
    if len(set(edit.item_ids)) != len(edit.item_ids):
        raise InvalidInputError(_SAME_ITEM_MERGE)

    indexes = [_index_of(items, item_id) for item_id in edit.item_ids]
    targets = [items[i] for i in indexes]

    if any(item.kind == "heading" for item in targets):
        raise InvalidInputError(_HEADING_MERGE)
    if len({item.entry_id for item in targets}) != 1:
        # No well-defined entry_id for the one new ID a merge mints.
        raise InvalidInputError(_CROSS_ENTRY_MERGE)

    first, entry_id = targets[0], targets[0].entry_id
    merged_text = " ".join(item.text for item in targets)
    session.retire_ids(*(item.id for item in targets))
    new_id = (
        session.next_bullet_id(entry_id)
        if entry_id is not None
        else session.next_id(SECTION_PREFIX[first.section])
    )

    # The merged item takes the FIRST input's position, so document order is the
    # user's own ordering rather than wherever the new ID happens to sort.
    position = min(indexes)
    for index in sorted(indexes, reverse=True):
        del items[index]
    items.insert(
        position,
        first.model_copy(update={"id": new_id, "text": merged_text}),
    )


def _split(session: SessionState, edit: ResumeItemEdit) -> None:
    items = session.resume_items
    index = _index_of(items, edit.item_ids[0])
    item = items[index]
    assert edit.texts is not None  # the model validator guarantees it

    # RI-2: exactly one heading per entry_id. A split keeps `kind` and
    # `entry_id` on every fragment, so splitting a heading would put two
    # headings in one entry and break the invariant on commit.
    #
    # ADDED 2026-12-16 (team review of Unit 5). Not caught by the property
    # tests, which covered RI-1 and RI-4 but never RI-2 -- and the `_edits`
    # strategy was already generating exactly this call.
    if item.kind == "heading":
        raise InvalidInputError(_HEADING_SPLIT)

    fragments = [text for text in edit.texts if text.strip()]
    if not fragments:
        raise InvalidInputError(_EMPTY_EDIT)

    session.retire_ids(item.id)
    del items[index]
    for offset, text in enumerate(fragments):
        new_id = (
            session.next_bullet_id(item.entry_id)
            if item.entry_id is not None
            else session.next_id(SECTION_PREFIX[item.section])
        )
        items.insert(index + offset, item.model_copy(update={"id": new_id, "text": text}))


def _move(session: SessionState, edit: ResumeItemEdit) -> None:
    """FR-134. A re-parenting: the destination owns the section (RI-4)."""
    items = session.resume_items
    index = _index_of(items, edit.item_ids[0])
    item = items[index]
    assert edit.to_entry_id is not None  # the model validator guarantees it

    if item.kind == "heading":
        raise InvalidInputError(_MOVE_HEADING)

    destination = next(
        (
            other
            for other in items
            if other.entry_id == edit.to_entry_id and other.kind == "heading"
        ),
        None,
    )
    if destination is None:
        raise InvalidInputError(_DEAD_ENTRY)

    session.retire_ids(item.id)
    moved = item.model_copy(
        update={
            "id": session.next_bullet_id(edit.to_entry_id),
            "entry_id": edit.to_entry_id,
            # RI-4: keeping the bullet's own section would fail the model-list
            # validator and P-ID-5 the moment this committed. A move relocates;
            # in this model the parent owns the section.
            "section": destination.section,
        }
    )
    del items[index]

    # Placed after the destination entry's last item, so the bullet appears
    # under the heading the user chose rather than where it used to sit.
    last = max(
        (position for position, other in enumerate(items) if other.entry_id == edit.to_entry_id),
        default=index,
    )
    items.insert(last + 1, moved)


def replace_resume(
    session: SessionState,
    items: list[ResumeItem],
    contact: ContactInfo,
    *,
    grouping_failed: bool = False,
) -> None:
    """A submission REPLACES the resume; it never appends (§5).

    Retiring the old IDs first is what keeps RI-3 true: a match or suggestion
    from Units 2 or 3 that still cites `exp1.b2` then fails FR-423 loudly rather
    than silently resolving to a bullet from a different resume. That is the
    whole purpose of the retired set.
    """
    session.retire_ids(*(item.id for item in session.resume_items))
    session.resume_items = list(items)
    session.contact = contact
    session.grouping_failed = grouping_failed
    session.mark_dependents_stale(changed="resume")
    log_event(
        LogEvent.resume_replaced,
        session_id=session.session_id,
        count=len(items),
    )


def save_contact(session: SessionState, update: ContactUpdate) -> None:
    """Save the contact panel (FR-133). Marks NOTHING stale (P-RP-12).

    `ContactInfo` never reaches the LLM (NFR-106), so no generated result
    depends on it -- the same reasoning as set_current_step() (FR-905). Routing
    this through staleness would invalidate the cover letter every time the user
    fixed a typo in their phone number.

    Export gating is unaffected: export_block_reasons() reads contact.has_name
    live, so clearing the name blocks export immediately with no flag to keep in
    sync (NFR-210).
    """
    # exclude_unset: a field the panel did not send is a field the user did not
    # touch. Without it, saving an edited phone number would blank the name.
    changes = update.model_dump(exclude_unset=True)
    session.contact = session.contact.model_copy(update=changes)
    log_event(
        LogEvent.contact_saved,
        session_id=session.session_id,
        count=len(changes),
    )
