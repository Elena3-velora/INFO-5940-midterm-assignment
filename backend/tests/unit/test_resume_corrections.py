"""Corrections: edit, section, merge, split, delete, move (FR-130, FR-134)."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.errors import InvalidInputError
from app.models.api import ResumeItemEdit
from app.models.resume import ResumeItem, Section
from app.services.resume import apply_corrections
from app.store import SessionState, SessionStore


def seeded() -> SessionState:
    """Two entries and one entry-less item, with the ID counters advanced to
    match -- otherwise the first minted ID would collide with a seeded one."""
    session = SessionStore().create()
    session.resume_items = [
        ResumeItem(
            id="exp1.h",
            entry_id="exp1",
            kind="heading",
            section="experience",
            text="Research Assistant, Campus Policy Lab",
        ),
        ResumeItem(
            id="exp1.b1",
            entry_id="exp1",
            kind="bullet",
            section="experience",
            text="Cleaned 12 survey datasets",
        ),
        ResumeItem(
            id="exp1.b2",
            entry_id="exp1",
            kind="bullet",
            section="experience",
            text="Wrote a weekly summary",
        ),
        ResumeItem(
            id="exp2.h",
            entry_id="exp2",
            kind="heading",
            section="experience",
            text="Teaching Assistant, INFO 1200",
        ),
        ResumeItem(
            id="exp2.b1",
            entry_id="exp2",
            kind="bullet",
            section="experience",
            text="Graded 60 problem sets",
        ),
        ResumeItem(
            id="skl1", entry_id=None, kind="bullet", section="skills", text="Python, SQL, Stata"
        ),
    ]
    session._counters.update({"exp": 2, "skl": 1, "exp1.b": 2, "exp2.b": 1})
    session.mark_generated("matches")
    session.clear_stale("matches")
    return session


def ids(session: SessionState) -> list[str]:
    return [i.id for i in session.resume_items]


def by_id(session: SessionState, item_id: str) -> ResumeItem:
    return next(i for i in session.resume_items if i.id == item_id)


# --- edit ---------------------------------------------------------------------


def test_edit_keeps_the_id_and_everything_but_text() -> None:
    session = seeded()
    apply_corrections(
        session,
        [ResumeItemEdit(operation="edit", item_ids=["exp1.b1"], text="Cleaned 40 datasets")],
    )
    item = by_id(session, "exp1.b1")
    assert item.text == "Cleaned 40 datasets"
    assert (item.entry_id, item.kind, item.section) == ("exp1", "bullet", "experience")
    assert "exp1.b1" not in session.retired_ids


def test_edit_to_whitespace_is_rejected() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="can't be empty"):
        apply_corrections(
            session, [ResumeItemEdit(operation="edit", item_ids=["exp1.b1"], text="   ")]
        )


def test_an_unknown_or_retired_id_is_rejected() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="no longer exists"):
        apply_corrections(
            session, [ResumeItemEdit(operation="edit", item_ids=["exp9.b4"], text="x")]
        )


def test_an_edit_after_a_delete_in_the_same_batch_is_rejected() -> None:
    """Each edit is validated against the list as it stands when IT runs."""
    session = seeded()
    with pytest.raises(InvalidInputError, match="no longer exists"):
        apply_corrections(
            session,
            [
                ResumeItemEdit(operation="delete", item_ids=["exp1.b1"]),
                ResumeItemEdit(operation="edit", item_ids=["exp1.b1"], text="x"),
            ],
        )


# --- merge ---------------------------------------------------------------------


def test_merge_retires_both_and_mints_one() -> None:
    session = seeded()
    apply_corrections(session, [ResumeItemEdit(operation="merge", item_ids=["exp1.b1", "exp1.b2"])])
    assert session.retired_ids >= {"exp1.b1", "exp1.b2"}
    assert "exp1.b3" in ids(session)
    assert by_id(session, "exp1.b3").text == "Cleaned 12 survey datasets Wrote a weekly summary"


def test_the_merged_item_takes_the_first_inputs_position() -> None:
    session = seeded()
    apply_corrections(session, [ResumeItemEdit(operation="merge", item_ids=["exp1.b1", "exp1.b2"])])
    assert ids(session) == ["exp1.h", "exp1.b3", "exp2.h", "exp2.b1", "skl1"]


def test_merging_an_item_with_itself_is_rejected() -> None:
    """Regression, found by a property. Foundation's §4 table says nothing
    about an item named twice, and the first implementation crashed with an
    IndexError -- a 500 from a request the schema accepts."""
    session = seeded()
    with pytest.raises(InvalidInputError, match="two different bullets"):
        apply_corrections(session, [ResumeItemEdit(operation="merge", item_ids=["skl1", "skl1"])])


def test_a_cross_entry_merge_is_rejected_with_foundations_message() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="belong to different entries"):
        apply_corrections(
            session, [ResumeItemEdit(operation="merge", item_ids=["exp1.b1", "exp2.b1"])]
        )


def test_merging_a_heading_with_a_bullet_is_rejected() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="can't be merged with a bullet"):
        apply_corrections(
            session, [ResumeItemEdit(operation="merge", item_ids=["exp1.h", "exp1.b1"])]
        )


# --- split ----------------------------------------------------------------------


def test_split_retires_one_and_mints_per_fragment_in_order() -> None:
    session = seeded()
    apply_corrections(
        session,
        [
            ResumeItemEdit(
                operation="split",
                item_ids=["exp1.b1"],
                texts=["Cleaned 12 datasets", "Merged 3 sources"],
            )
        ],
    )
    assert "exp1.b1" in session.retired_ids
    assert ids(session) == ["exp1.h", "exp1.b3", "exp1.b4", "exp1.b2", "exp2.h", "exp2.b1", "skl1"]
    assert by_id(session, "exp1.b3").text == "Cleaned 12 datasets"
    assert by_id(session, "exp1.b4").text == "Merged 3 sources"


def test_split_of_an_entry_less_item_mints_prefix_ids() -> None:
    session = seeded()
    apply_corrections(
        session, [ResumeItemEdit(operation="split", item_ids=["skl1"], texts=["Python", "SQL"])]
    )
    assert ids(session)[-2:] == ["skl2", "skl3"]
    assert all(by_id(session, i).entry_id is None for i in ["skl2", "skl3"])


def test_split_into_nothing_but_whitespace_is_rejected() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="can't be empty"):
        apply_corrections(
            session, [ResumeItemEdit(operation="split", item_ids=["exp1.b1"], texts=["  ", ""])]
        )


# --- delete ----------------------------------------------------------------------


def test_delete_retires_the_id_permanently() -> None:
    session = seeded()
    apply_corrections(session, [ResumeItemEdit(operation="delete", item_ids=["exp1.b1"])])
    assert "exp1.b1" not in ids(session)
    assert "exp1.b1" in session.retired_ids


def test_deleting_a_heading_with_live_bullets_is_rejected() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="Delete the bullets under this heading first"):
        apply_corrections(session, [ResumeItemEdit(operation="delete", item_ids=["exp1.h"])])


def test_a_heading_can_be_deleted_once_its_entry_is_empty() -> None:
    session = seeded()
    apply_corrections(
        session,
        [
            ResumeItemEdit(operation="delete", item_ids=["exp2.b1"]),
            ResumeItemEdit(operation="delete", item_ids=["exp2.h"]),
        ],
    )
    assert "exp2.h" not in ids(session)


# --- section (RI-4, business-rules.md §3) ------------------------------------------


def test_a_section_change_on_a_heading_applies_to_the_whole_entry() -> None:
    session = seeded()
    apply_corrections(
        session, [ResumeItemEdit(operation="section", item_ids=["exp1.h"], section="project")]
    )
    entry = [i for i in session.resume_items if i.entry_id == "exp1"]
    assert len(entry) == 3
    assert all(i.section == "project" for i in entry)
    # The other entry is untouched.
    assert by_id(session, "exp2.b1").section == "experience"


def test_a_section_change_on_a_bullet_inside_an_entry_is_rejected() -> None:
    """RI-4. The frontend does not offer the control; the server rejects it
    anyway (Cross-Unit Constraint 2)."""
    session = seeded()
    with pytest.raises(InvalidInputError, match="takes its section from its heading"):
        apply_corrections(
            session, [ResumeItemEdit(operation="section", item_ids=["exp1.b1"], section="project")]
        )


def test_a_section_change_on_an_entry_less_item_succeeds() -> None:
    session = seeded()
    apply_corrections(
        session, [ResumeItemEdit(operation="section", item_ids=["skl1"], section="other")]
    )
    assert by_id(session, "skl1").section == "other"


def test_an_id_prefix_is_not_rewritten_by_a_section_change() -> None:
    """IDs are immutable: the prefix records where an item was BORN, not where
    it is now (business-rules.md §3). Anyone debugging Units 3 or 6 from an ID
    needs this to be true."""
    session = seeded()
    apply_corrections(
        session, [ResumeItemEdit(operation="section", item_ids=["exp1.h"], section="project")]
    )
    assert by_id(session, "exp1.h").id == "exp1.h"


# --- move (FR-134) -------------------------------------------------------------------


def test_move_retires_one_id_mints_one_and_keeps_the_text() -> None:
    """P-RP-6."""
    session = seeded()
    before = by_id(session, "exp1.b1").text
    apply_corrections(
        session, [ResumeItemEdit(operation="move", item_ids=["exp1.b1"], to_entry_id="exp2")]
    )

    assert "exp1.b1" in session.retired_ids
    assert "exp2.b2" in ids(session)
    moved = by_id(session, "exp2.b2")
    assert moved.text == before
    assert moved.entry_id == "exp2"


def test_a_moved_bullet_takes_the_destination_entrys_section() -> None:
    """Team correction 2, 2026-12-16. Keeping the bullet's own section breaks
    RI-4 and would fail the model-list validator the moment the move committed."""
    session = seeded()
    apply_corrections(
        session, [ResumeItemEdit(operation="section", item_ids=["exp2.h"], section="project")]
    )
    apply_corrections(
        session, [ResumeItemEdit(operation="move", item_ids=["exp1.b1"], to_entry_id="exp2")]
    )

    moved = by_id(session, "exp2.b2")
    assert moved.section == "project"
    assert {i.section for i in session.resume_items if i.entry_id == "exp2"} == {"project"}


def test_a_moved_bullet_lands_under_its_new_heading() -> None:
    session = seeded()
    apply_corrections(
        session, [ResumeItemEdit(operation="move", item_ids=["exp1.b1"], to_entry_id="exp2")]
    )
    assert ids(session) == ["exp1.h", "exp1.b2", "exp2.h", "exp2.b1", "exp2.b2", "skl1"]


def test_moving_a_heading_is_rejected() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="can't be moved on its own"):
        apply_corrections(
            session, [ResumeItemEdit(operation="move", item_ids=["exp1.h"], to_entry_id="exp2")]
        )


def test_moving_to_a_dead_entry_is_rejected() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError, match="That heading no longer exists"):
        apply_corrections(
            session, [ResumeItemEdit(operation="move", item_ids=["exp1.b1"], to_entry_id="exp7")]
        )


def test_moving_to_an_entry_whose_heading_was_deleted_is_rejected() -> None:
    """The destination list is server-computed from live headings, but a stale
    browser tab can still ask."""
    session = seeded()
    apply_corrections(
        session,
        [
            ResumeItemEdit(operation="delete", item_ids=["exp2.b1"]),
            ResumeItemEdit(operation="delete", item_ids=["exp2.h"]),
        ],
    )
    with pytest.raises(InvalidInputError, match="That heading no longer exists"):
        apply_corrections(
            session, [ResumeItemEdit(operation="move", item_ids=["exp1.b1"], to_entry_id="exp2")]
        )


def test_an_entry_less_bullet_can_be_moved_into_an_entry() -> None:
    session = seeded()
    apply_corrections(
        session, [ResumeItemEdit(operation="move", item_ids=["skl1"], to_entry_id="exp1")]
    )
    moved = by_id(session, "exp1.b3")
    assert moved.entry_id == "exp1"
    assert moved.section == "experience"
    assert moved.text == "Python, SQL, Stata"


# --- staleness -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "edit",
    [
        ResumeItemEdit(operation="edit", item_ids=["exp1.b1"], text="new text"),
        ResumeItemEdit(operation="delete", item_ids=["exp1.b1"]),
        ResumeItemEdit(operation="merge", item_ids=["exp1.b1", "exp1.b2"]),
        ResumeItemEdit(operation="split", item_ids=["exp1.b1"], texts=["a", "b"]),
        ResumeItemEdit(operation="move", item_ids=["exp1.b1"], to_entry_id="exp2"),
        ResumeItemEdit(operation="section", item_ids=["skl1"], section="other"),
    ],
)
def test_every_correction_marks_dependents_stale(edit: ResumeItemEdit) -> None:
    """FR-903."""
    session = seeded()
    assert not session.is_stale("matches")
    apply_corrections(session, [edit])
    assert session.is_stale("matches")


# --- Properties ---------------------------------------------------------------------------

_OPERATIONS = ["edit", "section", "merge", "split", "delete", "move"]


@st.composite
def _edits(draw: st.DrawFn) -> ResumeItemEdit:
    """Arbitrary corrections over the seeded fixture's live and dead IDs."""
    known = ["exp1.h", "exp1.b1", "exp1.b2", "exp2.h", "exp2.b1", "skl1", "exp9.b9"]
    operation = draw(st.sampled_from(_OPERATIONS))
    item_ids = draw(
        st.lists(
            st.sampled_from(known),
            min_size=2 if operation == "merge" else 1,
            max_size=2 if operation == "merge" else 1,
        )
    )
    return ResumeItemEdit(
        operation=operation,  # type: ignore[arg-type]
        item_ids=item_ids,
        text="replacement text" if operation == "edit" else None,
        texts=["one", "two"] if operation == "split" else None,
        section=draw(st.sampled_from(["education", "experience", "project", "skills", "other"]))
        if operation == "section"
        else None,
        to_entry_id=draw(st.sampled_from(["exp1", "exp2", "exp9"]))
        if operation == "move"
        else None,
    )


@settings(max_examples=250)
@given(st.lists(_edits(), max_size=6))
def test_p_rp_9_ri_4_holds_after_any_sequence_of_corrections(edits: list[ResumeItemEdit]) -> None:
    """P-RP-9 / RI-4: every item sharing an entry_id shares a section, whatever
    the user did to get there."""
    session = seeded()
    for edit in edits:
        try:
            apply_corrections(session, [edit])
        except InvalidInputError:
            continue
    sections: dict[str, set[Section]] = {}
    for item in session.resume_items:
        if item.entry_id is not None:
            sections.setdefault(item.entry_id, set()).add(item.section)
    assert all(len(s) == 1 for s in sections.values())


@settings(max_examples=250)
@given(st.lists(_edits(), max_size=6))
def test_ri_3_live_ids_are_unique_and_never_retired(edits: list[ResumeItemEdit]) -> None:
    """RI-3 and P-ID-2: a retired ID is never reissued, and no two live items
    share an ID. This is what makes a stale citation from Units 2 or 3 fail
    loudly at FR-423 instead of resolving to different text."""
    session = seeded()
    for edit in edits:
        try:
            apply_corrections(session, [edit])
        except InvalidInputError:
            continue
    live = ids(session)
    assert len(live) == len(set(live))
    assert not (set(live) & session.retired_ids)


@settings(max_examples=250)
@given(st.lists(_edits(), max_size=6))
def test_ri_1_every_heading_still_has_an_entry_id(edits: list[ResumeItemEdit]) -> None:
    session = seeded()
    for edit in edits:
        try:
            apply_corrections(session, [edit])
        except InvalidInputError:
            continue
    assert all(i.entry_id is not None for i in session.resume_items if i.kind == "heading")


# --- P6: all or nothing -------------------------------------------------------------------


def test_a_rejected_batch_leaves_the_items_untouched() -> None:
    """P6. Edit 2's legality can depend on edit 1, so the batch cannot be
    validated up front -- it is applied and rolled back instead."""
    session = seeded()
    before = [(i.id, i.text) for i in session.resume_items]

    with pytest.raises(InvalidInputError):
        apply_corrections(
            session,
            [
                ResumeItemEdit(
                    operation="edit", item_ids=["exp1.b1"], text="this should not stick"
                ),
                ResumeItemEdit(operation="merge", item_ids=["exp1.b1", "exp2.b1"]),
            ],
        )

    assert [(i.id, i.text) for i in session.resume_items] == before


def test_a_rejected_batch_consumes_no_ids() -> None:
    """A user who merges and gets a 422 must not find their next successful
    merge minting exp1.b7, with b3 through b6 retired against nothing."""
    session = seeded()

    with pytest.raises(InvalidInputError):
        apply_corrections(
            session,
            [
                ResumeItemEdit(operation="split", item_ids=["exp1.b1"], texts=["a", "b"]),
                ResumeItemEdit(operation="move", item_ids=["exp1.b2"], to_entry_id="exp404"),
            ],
        )

    assert session.retired_ids == frozenset()
    apply_corrections(session, [ResumeItemEdit(operation="merge", item_ids=["exp1.b1", "exp1.b2"])])
    assert "exp1.b3" in ids(session)


def test_a_rejected_batch_marks_nothing_stale() -> None:
    session = seeded()
    with pytest.raises(InvalidInputError):
        apply_corrections(
            session, [ResumeItemEdit(operation="move", item_ids=["exp1.h"], to_entry_id="exp2")]
        )
    assert not session.is_stale("matches")


# --- RI-2: exactly one heading per entry (team review 2026-12-16) -------------


def test_splitting_a_heading_is_rejected() -> None:
    """RI-2. A split keeps `kind` and `entry_id` on every fragment, so two
    fragments would put two headings in one entry."""
    session = seeded()
    with pytest.raises(InvalidInputError, match="A heading can't be split"):
        apply_corrections(
            session,
            [
                ResumeItemEdit(
                    operation="split", item_ids=["exp1.h"], texts=["Research", "Assistant"]
                )
            ],
        )


def test_splitting_a_heading_changes_nothing() -> None:
    session = seeded()
    before = [(i.id, i.kind, i.entry_id) for i in session.resume_items]
    with pytest.raises(InvalidInputError):
        apply_corrections(
            session, [ResumeItemEdit(operation="split", item_ids=["exp1.h"], texts=["a", "b"])]
        )
    assert [(i.id, i.kind, i.entry_id) for i in session.resume_items] == before
    assert session.retired_ids == frozenset()


def test_a_one_fragment_split_of_a_heading_is_still_rejected() -> None:
    """One fragment would not break RI-2 by itself, but accepting it would make
    the rule depend on how many lines the user happened to type -- and a split
    that produces one item is an edit with a retired ID for no reason."""
    session = seeded()
    with pytest.raises(InvalidInputError, match="A heading can't be split"):
        apply_corrections(
            session, [ResumeItemEdit(operation="split", item_ids=["exp1.h"], texts=["Research"])]
        )


@settings(max_examples=250)
@given(st.lists(_edits(), max_size=6))
def test_p_id_4_every_entry_has_exactly_one_heading(edits: list[ResumeItemEdit]) -> None:
    """P-ID-4 / RI-2, for ANY sequence of corrections.

    THIS PROPERTY WAS MISSING. The suite covered RI-1 and RI-4 but never RI-2,
    and the `_edits` strategy was already generating `split` on `exp1.h` -- so
    this test would have failed on its first run and the team would not have had
    to find the bug by reading the code.
    """
    session = seeded()
    for edit in edits:
        try:
            apply_corrections(session, [edit])
        except InvalidInputError:
            continue
    headings: dict[str, int] = {}
    for item in session.resume_items:
        if item.kind == "heading":
            assert item.entry_id is not None
            headings[item.entry_id] = headings.get(item.entry_id, 0) + 1
    assert all(count == 1 for count in headings.values()), headings
