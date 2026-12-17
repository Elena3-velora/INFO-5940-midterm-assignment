"""§2.3 heading continuation: a date or location line rejoins its heading.

business-logic-model.md §2.3, business-rules.md §2a. Three of these tests are
named as required by the design; the rest guard the two detectors and the two
properties P-RP-13 and P-RP-14.

The bug this closes was found by running the real model five times, not by a
test: it made each date line its own heading, so one job became two entries and
the line carrying the actual job title headed nothing.
"""

from __future__ import annotations

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.parsing import ParsedGrouping, ProposedItem
from app.models.resume import Section
from app.services.grouping import (
    apply_checks,
    build_entries,
    is_date_only,
    is_location_only,
)

from .test_grouping import Ids


def _heads(*lines: str, section: Section = "experience") -> ParsedGrouping:
    """One heading per line, all in one section -- the shape the model produced."""
    return ParsedGrouping(
        items=[
            ProposedItem(lines=[n], section=section, kind="heading")
            for n in range(1, len(lines) + 1)
        ],
        section_title_lines=[],
    )


# --- the three tests business-rules.md §2a requires by name -------------------


def test_a_date_line_merges_into_the_heading_above_it() -> None:
    """Required test 1. The real model split these on 4 of 5 calls."""
    lines = ["Data Analyst Intern, Acme", "June 2026 - August 2026"]
    result = apply_checks(_heads(*lines), lines)

    assert len(result.items) == 1
    assert result.items[0].kind == "heading"
    assert result.items[0].text == "Data Analyst Intern, Acme | June 2026 - August 2026"


def test_a_location_line_merges_into_the_heading_above_it() -> None:
    """Required test 2. Same shape, location instead of dates."""
    lines = ["Cornell University, Ithaca, NY", "Ithaca, NY"]
    result = apply_checks(_heads(*lines, section="education"), lines)

    assert len(result.items) == 1
    assert result.items[0].text == "Cornell University, Ithaca, NY | Ithaca, NY"


def test_two_degrees_without_bullets_stay_two_entries() -> None:
    """Required test 3, and the reason the rule tests only the FOLLOWING line.

    Merging these would be worse than the bug it fixes: one degree would vanish
    into the other's heading and the user would have to split it back apart.
    """
    lines = ["BS in Information Science, 2027", "MS in Statistics, 2029"]
    result = apply_checks(_heads(*lines, section="education"), lines)

    assert [i.text for i in result.items] == lines

    # The point of keeping them apart is that they are two entries.
    items = build_entries(result.items, ids=Ids())
    assert [i.id for i in items] == ["edu1.h", "edu2.h"]
    assert len({i.entry_id for i in items}) == 2


# --- what the rule must leave alone -------------------------------------------


def test_a_date_line_does_not_merge_across_a_section_title() -> None:
    """§2.2 ends an entry at a section title, and §2.3 may not reach past one."""
    lines = ["Data Analyst Intern, Acme", "EDUCATION", "June 2026 - August 2026"]
    grouping = ParsedGrouping(
        items=[
            ProposedItem(lines=[1], section="experience", kind="heading"),
            ProposedItem(lines=[3], section="education", kind="heading"),
        ],
        section_title_lines=[2],
    )
    result = apply_checks(grouping, lines)

    assert [i.text for i in result.items] == [lines[0], lines[2]]


def test_a_date_line_does_not_merge_into_a_bullet() -> None:
    """Only a heading absorbs a continuation. A bullet's dates are its own."""
    lines = ["Cleaned 12 survey datasets", "June 2026 - August 2026"]
    grouping = ParsedGrouping(
        items=[
            ProposedItem(lines=[1], section="experience", kind="bullet"),
            ProposedItem(lines=[2], section="experience", kind="heading"),
        ],
        section_title_lines=[],
    )
    result = apply_checks(grouping, lines)

    assert [i.text for i in result.items] == lines


def test_a_date_line_does_not_merge_across_a_change_of_section() -> None:
    """RI-4 would be broken by a merge that moved a line between sections."""
    lines = ["Cornell University", "June 2026 - August 2026"]
    grouping = ParsedGrouping(
        items=[
            ProposedItem(lines=[1], section="education", kind="heading"),
            ProposedItem(lines=[2], section="experience", kind="heading"),
        ],
        section_title_lines=[],
    )
    result = apply_checks(grouping, lines)

    assert [i.text for i in result.items] == lines


def test_a_dates_line_then_a_location_line_both_join_one_heading() -> None:
    """A heading spans as many continuation lines as the resume gives it."""
    lines = ["Research Assistant, Lakeside Policy Group", "Ithaca, NY", "March 2025 - August 2025"]
    result = apply_checks(_heads(*lines), lines)

    assert len(result.items) == 1
    assert result.items[0].text == " | ".join(lines)


def test_a_leading_date_only_heading_has_nothing_to_merge_into() -> None:
    """The first item in a section is never a continuation of anything."""
    lines = ["June 2026 - August 2026", "Cleaned 12 survey datasets"]
    grouping = ParsedGrouping(
        items=[
            ProposedItem(lines=[1], section="experience", kind="heading"),
            ProposedItem(lines=[2], section="experience", kind="bullet"),
        ],
        section_title_lines=[],
    )
    result = apply_checks(grouping, lines)

    assert [i.text for i in result.items] == lines


def test_the_merged_heading_still_heads_exactly_one_entry() -> None:
    """RI-2 after the merge: one heading, one entry, and the bullets follow it."""
    lines = [
        "Data Analyst Intern, Finger Lakes Health Collective",
        "June 2026 - August 2026",
        "Built a dashboard tracking 1,200 patient referrals",
    ]
    grouping = ParsedGrouping(
        items=[
            ProposedItem(lines=[1], section="experience", kind="heading"),
            ProposedItem(lines=[2], section="experience", kind="heading"),
            ProposedItem(lines=[3], section="experience", kind="bullet"),
        ],
        section_title_lines=[],
    )
    result = apply_checks(grouping, lines)
    items = build_entries(result.items, ids=Ids())

    headings = [i for i in items if i.kind == "heading"]
    assert len(headings) == 1
    assert headings[0].text == f"{lines[0]} | {lines[1]}"
    # The bullet that the split had orphaned now sits under the real job title.
    assert [i.entry_id for i in items] == ["exp1", "exp1"]


# --- the detectors ------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "June 2026 - August 2026",
        "2021 - 2025",
        "May 2027",
        "Summer 2026",
        "January 2026 - Present",
        "Sept. 2024 - Dec. 2024",
        "(2023)",
        "June 2026 to August 2026",
    ],
)
def test_is_date_only_accepts_a_bare_date(text: str) -> None:
    assert is_date_only(text)


@pytest.mark.parametrize(
    "text",
    [
        "Promoted June 2026",
        "Data Analyst Intern, Acme",
        "BS in Information Science, 2027",
        "Python, SQL",
    ],
)
def test_is_date_only_rejects_a_line_carrying_other_text(text: str) -> None:
    """A date inside a title is not a date line. This is what protects §2a row 3."""
    assert not is_date_only(text)


@pytest.mark.parametrize(
    "text", ["Ithaca, NY", "Ithaca, New York", "New York, NY 14850", "Remote", "Hybrid"]
)
def test_is_location_only_accepts_a_bare_location(text: str) -> None:
    assert is_location_only(text)


@pytest.mark.parametrize(
    "text",
    [
        "Analyst Intern, Example Co",
        "Cornell University, Ithaca, NY",
        "Python, SQL",
        "Remote work on dashboards",
    ],
)
def test_is_location_only_rejects_a_line_carrying_other_text(text: str) -> None:
    """The closed set of states and countries is what separates these.

    "Analyst Intern, Example Co" has the same shape as "Ithaca, NY" -- two
    comma-separated parts, the second short -- and is not a location.
    """
    assert not is_location_only(text)


# --- properties ---------------------------------------------------------------

_SUBSTANTIVE = st.sampled_from(
    [
        "Data Analyst Intern, Acme",
        "BS in Information Science, 2027",
        "MS in Statistics, 2029",
        "Cornell University",
        "Research Assistant",
    ]
)
_CONTINUATION = st.sampled_from(
    ["June 2026 - August 2026", "2021 - 2025", "Ithaca, NY", "Remote", "May 2027"]
)
_HEADING_TEXT = st.one_of(_SUBSTANTIVE, _CONTINUATION)


@settings(max_examples=300)
@given(st.lists(_HEADING_TEXT, min_size=1, max_size=6))
def test_p_rp_13_the_merge_never_changes_the_text_only_the_item_count(
    lines: list[str],
) -> None:
    """P-RP-13. §2.3 may only ever join; it may not invent, drop or alter text.

    This is what keeps C5 true after the merge runs: if the concatenation is
    unchanged, no line was lost.
    """
    result = apply_checks(_heads(*lines), lines)

    # The merge adds only the " | " separator (P-RP-15), so with every bar removed
    # from both sides the concatenation is unchanged.
    def bare(text: str) -> str:
        return _squash(text).replace("|", "")

    assert bare("".join(i.text for i in result.items)) == bare("".join(lines))
    assert len(result.items) <= len(lines)


@settings(max_examples=300)
@given(_HEADING_TEXT, _HEADING_TEXT)
def test_p_rp_14_two_substantive_headings_are_never_merged(first: str, second: str) -> None:
    """P-RP-14. The rule tests the FOLLOWING heading and nothing else.

    One item iff the second line is a bare date or a bare location -- so two
    degrees, two jobs, or a job and a degree always stay apart.
    """
    lines = [first, second]
    result = apply_checks(_heads(*lines), lines)

    continues = is_date_only(second) or is_location_only(second)
    assert len(result.items) == (1 if continues else 2)


@settings(max_examples=300)
@given(st.lists(_HEADING_TEXT, min_size=1, max_size=6))
def test_every_item_after_the_merge_is_still_non_empty(lines: list[str]) -> None:
    """RI-5 survives the merge -- an empty item 500s at commit."""
    result = apply_checks(_heads(*lines), lines)
    assert all(i.text.strip() for i in result.items)


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text)
