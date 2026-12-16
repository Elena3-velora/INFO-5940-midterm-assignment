"""Unit 5 model invariants (domain-entities.md RP-1 to RP-7)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models import (
    ContactUpdate,
    EntryRef,
    ParsedGrouping,
    ProposedItem,
    ResumeItemEdit,
    ResumeUpload,
)

# --- The absent text field (Q1 = A) -----------------------------------------


def test_the_llm_schema_has_no_text_field_anywhere() -> None:
    """The enforcement mechanism for "item text is copied from the resume".

    Asserted by introspection rather than trusted to review: if a later edit adds
    a text field to either model, the model could paraphrase and this test is the
    only thing standing in the way. Same shape of control as wrap_untrusted()
    having no tag for ContactInfo (NFR-106).
    """
    for model in (ProposedItem, ParsedGrouping):
        for name, field in model.model_fields.items():
            assert "text" not in name.lower(), f"{model.__name__}.{name} reintroduces text"
            assert field.annotation is not str, f"{model.__name__}.{name} is a bare str"


def test_proposed_item_carries_no_entry_id() -> None:
    """Entries are derived by code, so the model cannot invent one (section 2.2)."""
    assert "entry_id" not in ProposedItem.model_fields


def test_proposed_item_requires_at_least_one_line() -> None:
    with pytest.raises(ValidationError):
        ProposedItem(lines=[], section="experience", kind="bullet")


def test_proposed_item_section_is_the_closed_enum() -> None:
    """Q5 = A: the enum is the schema, so there is no mapping layer to drift."""
    with pytest.raises(ValidationError):
        ProposedItem(lines=[1], section="hobbies", kind="bullet")  # type: ignore[arg-type]


def test_grouping_defaults_to_empty() -> None:
    grouping = ParsedGrouping()
    assert grouping.items == []
    assert grouping.section_title_lines == []


# --- EntryRef ----------------------------------------------------------------


def test_entry_ref_carries_what_the_move_list_needs() -> None:
    ref = EntryRef(id="exp1.h", heading_text="Acme Corp", section="experience")
    assert (ref.id, ref.heading_text, ref.section) == ("exp1.h", "Acme Corp", "experience")


# --- RP-1: ResumeUpload ------------------------------------------------------


def test_resume_upload_holds_only_pasted_text() -> None:
    """FR-115: an uploaded file must never be representable here.

    It arrives as a multipart UploadFile and stays a BytesIO. A bytes field on
    this model would materialise the file into a second place the privacy rule
    then has to cover.
    """
    assert set(ResumeUpload.model_fields) == {"text"}
    for field in ResumeUpload.model_fields.values():
        assert field.annotation is not bytes


# --- RP-4, RP-5: ResumeItemEdit ----------------------------------------------


def test_move_requires_a_destination() -> None:
    with pytest.raises(ValidationError, match="to_entry_id"):
        ResumeItemEdit(operation="move", item_ids=["exp1.b1"])


def test_a_destination_is_rejected_on_any_other_operation() -> None:
    """RP-4 is an if-and-only-if, so a stray to_entry_id cannot ride along."""
    with pytest.raises(ValidationError, match="to_entry_id"):
        ResumeItemEdit(operation="delete", item_ids=["exp1.b1"], to_entry_id="exp2")


def test_merge_needs_two_items() -> None:
    with pytest.raises(ValidationError, match="at least two"):
        ResumeItemEdit(operation="merge", item_ids=["exp1.b1"])


@pytest.mark.parametrize("operation", ["edit", "section", "split", "delete", "move"])
def test_every_other_operation_takes_exactly_one_item(operation: str) -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        ResumeItemEdit(
            operation=operation,  # type: ignore[arg-type]
            item_ids=["a", "b"],
            text="x",
            texts=["x", "y"],
            section="skills",
            to_entry_id="exp2" if operation == "move" else None,
        )


def test_edit_needs_text_and_split_needs_fragments() -> None:
    with pytest.raises(ValidationError, match="edit needs text"):
        ResumeItemEdit(operation="edit", item_ids=["exp1.b1"])
    with pytest.raises(ValidationError, match="split needs texts"):
        ResumeItemEdit(operation="split", item_ids=["exp1.b1"])


def test_section_change_needs_a_section() -> None:
    with pytest.raises(ValidationError, match="section needs a section"):
        ResumeItemEdit(operation="section", item_ids=["skl1"])


def test_a_well_formed_move_validates() -> None:
    edit = ResumeItemEdit(operation="move", item_ids=["exp1.b1"], to_entry_id="exp2")
    assert edit.to_entry_id == "exp2"


# --- ContactUpdate (FR-133) ---------------------------------------------------


def test_every_contact_field_is_optional() -> None:
    """The panel saves partial edits, and `name` may be empty mid-typing."""
    update = ContactUpdate()
    assert update.name is None and update.links is None


def test_contact_update_accepts_an_empty_name() -> None:
    """Export gating reads contact.has_name live, so an empty name needs no flag."""
    assert ContactUpdate(name="").name == ""
