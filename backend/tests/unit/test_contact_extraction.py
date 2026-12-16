"""Regression tests for extract_contact_block (FR-132, invariant EC-1).

Every test in the first two sections is a failure the team found by running the
code on a real resume header. They are kept as named cases, not folded into a
table, because the point of each one is a different way the old line-level scan
deleted resume content.

The governing rule under test is EC-1: nothing is removed that was not
identified as a contact field. A missed field is acceptable (FR-133 gives the
user an editable box); an eaten line is not.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.services.shared import extract_contact_block

# The two headers the team reported, verbatim.
HEADER_A = """Alex Chen
Ithaca, NY | alex@example.com | (607) 555-0123 | linkedin.com/in/alexchen

EDUCATION
Cornell University
2021 - 2025
Analyst Intern, Example Co
Built 3 dashboards
"""

HEADER_B = """Alex Chen | alex@example.com | (607) 555-0123

EDUCATION
Cornell University
Analyst Intern, Example Co
"""


# --- Reported failure A: a year range read as a phone number ----------------


def test_header_a_finds_the_real_phone_not_a_year_range() -> None:
    """The phone lives on a line that also holds a URL.

    The old scan skipped the phone test on any line containing a URL, never saw
    (607) 555-0123, and then matched "2021 - 2025" further down the resume.
    """
    contact, _ = extract_contact_block(HEADER_A)
    assert contact.phone is not None
    assert "555-0123" in contact.phone
    assert "2021" not in contact.phone


def test_header_a_does_not_delete_the_date_line() -> None:
    _, remaining = extract_contact_block(HEADER_A)
    assert "2021 - 2025" in remaining


def test_header_a_does_not_read_a_job_title_as_a_location() -> None:
    """ "Analyst Intern, Example Co" matched ^Town, ST$ once the header line failed to."""
    contact, remaining = extract_contact_block(HEADER_A)
    assert contact.location == "Ithaca, NY"
    assert "Analyst Intern, Example Co" in remaining


def test_header_a_extracts_every_field_from_the_one_header_line() -> None:
    contact, _ = extract_contact_block(HEADER_A)
    assert contact.name == "Alex Chen"
    assert contact.email == "alex@example.com"
    assert contact.location == "Ithaca, NY"
    assert contact.phone is not None
    assert any("linkedin.com/in/alexchen" in link for link in contact.links)


def test_header_a_removes_the_header_and_nothing_else() -> None:
    contact, remaining = extract_contact_block(HEADER_A)
    assert contact.email is not None and contact.email not in remaining
    assert "Ithaca, NY" not in remaining
    assert "linkedin.com" not in remaining
    for survivor in (
        "EDUCATION",
        "Cornell University",
        "2021 - 2025",
        "Analyst Intern, Example Co",
        "Built 3 dashboards",
    ):
        assert survivor in remaining


# --- Reported failure B: a section heading read as the name -----------------


def test_header_b_takes_the_name_from_the_shared_header_line() -> None:
    """The old rule wanted a line with no contact field and no digits.

    The header line had both, so it was skipped and the first "clean" line left
    was the section heading - which then became the name and was deleted.
    """
    contact, _ = extract_contact_block(HEADER_B)
    assert contact.name == "Alex Chen"


def test_header_b_does_not_delete_the_section_heading() -> None:
    _, remaining = extract_contact_block(HEADER_B)
    assert "EDUCATION" in remaining


def test_header_b_never_names_a_section_heading() -> None:
    contact, _ = extract_contact_block(HEADER_B)
    assert contact.name != "EDUCATION"


# --- Invariant EC-1 ---------------------------------------------------------


def test_a_partially_matched_line_keeps_its_leftover_text() -> None:
    """The core of EC-1: removal is per segment, not per line."""
    text = "Alex Chen\nPresident, Finance Club | alex@example.com\n\nEXPERIENCE\nDid things"
    contact, remaining = extract_contact_block(text)
    assert contact.email == "alex@example.com"
    assert "President, Finance Club" in remaining
    assert "alex@example.com" not in remaining


def test_bullet_separators_are_split_too() -> None:
    text = "Alex Chen\nIthaca, NY • alex@example.com • (607) 555-0123\n\nEXPERIENCE\nDid things"
    contact, remaining = extract_contact_block(text)
    assert contact.location == "Ithaca, NY"
    assert contact.email == "alex@example.com"
    assert contact.phone is not None
    assert "Ithaca" not in remaining


def test_the_window_stops_at_the_first_section_heading() -> None:
    """An email below a heading is body text, not a contact field."""
    text = "Alex Chen\n\nEXPERIENCE\nEmailed alex@example.com about it"
    contact, remaining = extract_contact_block(text)
    assert contact.email is None
    assert "alex@example.com" in remaining


def test_a_name_in_capitals_is_not_treated_as_a_heading() -> None:
    contact, _ = extract_contact_block("ALEX CHEN\nalex@example.com\n\nEXPERIENCE\nDid things")
    assert contact.name == "ALEX CHEN"


@pytest.mark.parametrize(
    "written",
    [
        "(607) 555-0199",
        "+1 (607) 555-0199",
        "607-555-0199",
        "607.555.0199",
        "555-0123",
        "+44 20 7946 0958",
    ],
)
def test_a_phone_is_captured_exactly_as_written(written: str) -> None:
    """Reported 2026-12-16: "(607) 555-0199" came back as "607) 555-0199".

    The pattern began `\\+?\\d`, so it could not start on a bracket and matched
    from the area code instead -- leaving a stray bracket in a field the user
    would then have had to retype. The earlier tests all asserted a SUBSTRING of
    the phone, so none of them caught it.
    """
    contact, _ = extract_contact_block(f"Alex Chen\n{written}\n\nEXPERIENCE\nDid things")
    assert contact.phone == written


def test_the_whole_phone_line_is_removed() -> None:
    """A partial match would leave the unmatched bracket behind in the resume."""
    _, remaining = extract_contact_block("Alex Chen\n(607) 555-0199\n\nEXPERIENCE\nDid things")
    assert "607" not in remaining
    assert "(" not in remaining


def test_a_real_phone_containing_a_year_is_still_a_phone() -> None:
    """The year-range rule is anchored to the whole segment for this reason."""
    contact, _ = extract_contact_block("Alex Chen\n607-555-2021\n\nEXPERIENCE\nDid things")
    assert contact.phone is not None
    assert "2021" in contact.phone


def test_a_bare_year_is_not_a_phone() -> None:
    contact, remaining = extract_contact_block("Alex Chen\n2025\n\nEXPERIENCE\nDid things")
    assert contact.phone is None
    assert "2025" in remaining


def test_a_spelled_out_state_is_a_location() -> None:
    contact, _ = extract_contact_block("Alex Chen\nIthaca, New York\n\nEXPERIENCE\nDid things")
    assert contact.location == "Ithaca, New York"


def test_an_unknown_region_is_not_a_location() -> None:
    text = "Alex Chen\nalex@example.com\nResearch Assistant, Some Lab\n\nEXPERIENCE\nDid things"
    contact, remaining = extract_contact_block(text)
    assert contact.location is None
    assert "Research Assistant, Some Lab" in remaining


@given(text=st.text(max_size=400))
def test_nothing_survives_that_was_not_matched(text: str) -> None:
    """P-SH-2 strengthened: every removed line must have held a field.

    Weaker than EC-1 proper (which is per segment) but cheap and catches a whole
    class of regression: a line that disappears while contributing nothing.
    """
    contact, remaining = extract_contact_block(text)
    found = [
        value for value in (contact.name, contact.email, contact.phone, contact.location) if value
    ] + list(contact.links)
    removed = set(text.splitlines()) - set(remaining.splitlines())
    for line in removed:
        if not line.strip():
            continue
        assert any(value in line for value in found), f"deleted without a match: {line!r}"
