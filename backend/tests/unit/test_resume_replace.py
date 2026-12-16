"""Re-submission and contact saving (FR-133, FR-903, BLM §5)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from app.models.api import StaleFlags
from app.models.resume import ContactInfo, ContactUpdate, ResumeItem
from app.services.resume import replace_resume, save_contact
from app.store import SessionState, SessionStore

FIRST = [
    ResumeItem(
        id="exp1.h",
        entry_id="exp1",
        kind="heading",
        section="experience",
        text="Research Assistant",
    ),
    ResumeItem(
        id="exp1.b1",
        entry_id="exp1",
        kind="bullet",
        section="experience",
        text="Cleaned 12 datasets",
    ),
]
SECOND = [
    ResumeItem(
        id="edu1.h", entry_id="edu1", kind="heading", section="education", text="Cornell University"
    ),
]

ALEX = ContactInfo(name="Alex Chen", email="alex@example.com", phone="(607) 555-0199")


def generated() -> SessionState:
    """A session that has already produced every downstream result, so the
    staleness assertions have something to invalidate."""
    session = SessionStore().create()
    for flag in ["matches", "suggestions", "cover_letter"]:
        session.mark_generated(flag)  # type: ignore[arg-type]
        session.clear_stale(flag)  # type: ignore[arg-type]
    return session


# --- Re-submission -------------------------------------------------------------


def test_a_second_submission_replaces_rather_than_appends() -> None:
    session = generated()
    replace_resume(session, FIRST, ALEX)
    replace_resume(session, SECOND, ALEX)
    assert [i.id for i in session.resume_items] == ["edu1.h"]


def test_every_old_id_is_retired() -> None:
    """P-RP-11 / RI-3. This is what makes a stale citation from Units 2 or 3
    fail FR-423 loudly instead of resolving to different text."""
    session = generated()
    replace_resume(session, FIRST, ALEX)
    replace_resume(session, SECOND, ALEX)

    assert session.retired_ids >= {"exp1.h", "exp1.b1"}
    assert not (set(i.id for i in session.resume_items) & session.retired_ids)


def test_replacement_marks_dependents_stale() -> None:
    session = generated()
    replace_resume(session, FIRST, ALEX)
    assert session.is_stale("matches")
    assert session.is_stale("suggestions")
    assert session.is_stale("cover_letter")


def test_only_generated_results_are_marked_stale() -> None:
    """FR-903.2. A result never generated is not 'out of date'."""
    session = SessionStore().create()
    session.mark_generated("matches")
    session.clear_stale("matches")

    replace_resume(session, FIRST, ALEX)

    assert session.is_stale("matches")
    assert not session.is_stale("suggestions")
    assert not session.is_stale("cover_letter")


def test_the_contact_block_is_replaced_too() -> None:
    session = generated()
    replace_resume(session, FIRST, ALEX)
    replace_resume(session, SECOND, ContactInfo(name="Alex Chen-Smith"))
    assert session.contact.name == "Alex Chen-Smith"
    assert session.contact.email is None


def test_grouping_failed_is_recorded_and_cleared_by_the_next_submission() -> None:
    session = generated()
    replace_resume(session, FIRST, ALEX, grouping_failed=True)
    assert session.grouping_failed is True
    replace_resume(session, SECOND, ALEX)
    assert session.grouping_failed is False


def test_the_first_submission_retires_nothing() -> None:
    session = generated()
    replace_resume(session, FIRST, ALEX)
    assert session.retired_ids == frozenset()


# --- Contact saving -------------------------------------------------------------


def test_saving_contact_changes_no_staleness_flag() -> None:
    """P-RP-12. ContactInfo never reaches the LLM (NFR-106), so no generated
    result depends on it. Routing this through staleness would invalidate the
    cover letter every time the user fixed a typo in their phone number."""
    session = generated()
    replace_resume(session, FIRST, ALEX)
    for flag in ["matches", "suggestions", "cover_letter"]:
        session.clear_stale(flag)  # type: ignore[arg-type]

    save_contact(session, ContactUpdate(phone="(607) 555-0200"))

    assert not session.is_stale("matches")
    assert not session.is_stale("suggestions")
    assert not session.is_stale("cover_letter")


def test_a_partial_update_leaves_unset_fields_alone() -> None:
    """A field the panel did not send is a field the user did not touch."""
    session = generated()
    replace_resume(session, FIRST, ALEX)

    save_contact(session, ContactUpdate(phone="(607) 555-0200"))

    assert session.contact.phone == "(607) 555-0200"
    assert session.contact.name == "Alex Chen"
    assert session.contact.email == "alex@example.com"


def test_an_explicit_none_does_clear_a_field() -> None:
    """Unset and explicitly-null are different: the user clearing the email box
    must be able to clear it."""
    session = generated()
    replace_resume(session, FIRST, ALEX)

    save_contact(session, ContactUpdate(email=None))

    assert session.contact.email is None
    assert session.contact.name == "Alex Chen"


def test_clearing_the_name_blocks_export_immediately_with_no_flag() -> None:
    """NFR-210: export_block_reasons() reads contact.has_name live."""
    session = generated()
    replace_resume(session, FIRST, ALEX)
    assert not any("name" in reason.lower() for reason in session.export_block_reasons())

    save_contact(session, ContactUpdate(name="   "))

    assert session.export_blocked
    assert any("name" in reason.lower() for reason in session.export_block_reasons())


def test_links_are_replaced_not_merged() -> None:
    session = generated()
    replace_resume(
        session, FIRST, ContactInfo(name="Alex Chen", links=["linkedin.com/in/alexchen"])
    )
    save_contact(session, ContactUpdate(links=["github.com/alexchen"]))
    assert session.contact.links == ["github.com/alexchen"]


@given(
    st.lists(
        st.sampled_from(["name", "email", "phone", "location"]),
        min_size=1,
        max_size=4,
        unique=True,
    )
)
def test_p_rp_12_no_combination_of_contact_fields_marks_anything_stale(fields: list[str]) -> None:
    session = generated()
    replace_resume(session, FIRST, ALEX)
    for flag in ["matches", "suggestions", "cover_letter"]:
        session.clear_stale(flag)  # type: ignore[arg-type]

    save_contact(session, ContactUpdate(**{f: "changed" for f in fields}))

    assert session.stale_flags == StaleFlags()
