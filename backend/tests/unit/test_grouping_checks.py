"""C1-C5, the deterministic checks on the model's grouping.

business-logic-model.md §2. PR-1 in one file: the LLM proposes, this verifies.
"""

from __future__ import annotations

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.parsing import ParsedGrouping, ProposedItem
from app.models.resume import Section
from app.services.grouping import (
    HEADING_SEPARATOR,
    apply_checks,
    assemble_heading_text,
    assemble_item_text,
    assemble_text,
    is_section_title,
)

LINES = [
    "EDUCATION",
    "Cornell University, Ithaca NY",
    "BA in Economics, expected May 2027",
    "EXPERIENCE",
    "Research Assistant, Campus Policy Lab",
    "• Cleaned and merged 12 survey datasets",
    "  covering 3,400 responses",
    "SKILLS",
    "Python, SQL, Stata, Excel",
]

SECTIONS: list[Section] = ["education", "experience", "project", "skills", "other"]


def item(*lines: int, section: Section = "experience", kind: str = "bullet") -> ProposedItem:
    return ProposedItem(lines=list(lines), section=section, kind=kind)  # type: ignore[arg-type]


def grouping(*items: ProposedItem, titles: list[int] | None = None) -> ParsedGrouping:
    return ParsedGrouping(items=list(items), section_title_lines=titles or [])


def texts(result: object) -> list[str]:
    return [i.text for i in result.items]  # type: ignore[attr-defined]


# --- C1: line numbers in range ------------------------------------------------


def test_c1_an_out_of_range_line_drops_the_item_and_keeps_the_line() -> None:
    result = apply_checks(grouping(item(5, 99)), LINES)
    assert result.from_model == 0
    # The item is gone, but line 5 is not: C5 kept it as an `other` item.
    assert "Research Assistant, Campus Policy Lab" in texts(result)
    assert all(i.section == "other" for i in result.items)


def test_c1_zero_and_negative_line_numbers_are_out_of_range() -> None:
    """Line numbers are 1-based; a 0 means the model indexed from the wrong end."""
    result = apply_checks(grouping(item(0, 1), item(-3)), LINES)
    assert result.from_model == 0
    assert len(result.items) == len(LINES)


# --- C2: each line used at most once -----------------------------------------


def test_c2_the_line_stays_with_its_first_item() -> None:
    result = apply_checks(grouping(item(6, 7), item(7, 9)), LINES)
    assembled = texts(result)
    assert "Cleaned and merged 12 survey datasets covering 3,400 responses" in assembled
    # Line 7's later claim is dropped; the second item keeps only line 9.
    assert "Python, SQL, Stata, Excel" in assembled
    assert sum(1 for t in assembled if "covering 3,400" in t) == 1


def test_c2_an_item_whose_every_line_was_already_claimed_disappears() -> None:
    result = apply_checks(grouping(item(5), item(5), item(5)), LINES)
    assert result.from_model == 1
    assert sum(1 for t in texts(result) if "Research Assistant" in t) == 1


def test_c2_a_line_repeated_within_one_item_is_counted_once() -> None:
    result = apply_checks(grouping(item(5, 5, 5)), LINES)
    assert texts(result).count("Research Assistant, Campus Policy Lab") == 1


# --- C3: an item's lines are consecutive --------------------------------------


def test_c3_an_item_is_split_at_each_gap() -> None:
    result = apply_checks(grouping(item(2, 3, 6, 7)), LINES)
    assembled = texts(result)
    assert "Cornell University, Ithaca NY BA in Economics, expected May 2027" in assembled
    assert "Cleaned and merged 12 survey datasets covering 3,400 responses" in assembled
    assert result.from_model == 2


def test_c3_the_fragments_keep_the_items_section_and_kind() -> None:
    result = apply_checks(grouping(item(2, 6, section="education", kind="heading")), LINES)
    fragments = [i for i in result.items if i.kind == "heading"]
    assert len(fragments) == 2
    assert all(f.section == "education" for f in fragments)


def test_c3_out_of_order_line_numbers_are_sorted_not_rejected() -> None:
    """A model listing [7, 6] means the same bullet as [6, 7]. Order is the
    resume's, not the model's."""
    result = apply_checks(grouping(item(7, 6)), LINES)
    assert "Cleaned and merged 12 survey datasets covering 3,400 responses" in texts(result)


# --- C4: a claimed title must be in the §2.1 vocabulary -----------------------


def test_c4_a_real_title_is_consumed_and_is_not_an_item() -> None:
    result = apply_checks(grouping(item(2), titles=[1]), LINES)
    assert "EDUCATION" not in texts(result)
    assert 1 in result.titles


def test_c4_a_wrongly_claimed_title_becomes_an_other_item_and_never_disappears() -> None:
    """The whole point of C4: a bad title guess costs a mis-sectioned item,
    never lost content. Line 9 is "Python, SQL, Stata, Excel"."""
    result = apply_checks(grouping(titles=[9]), LINES)
    assert "Python, SQL, Stata, Excel" in texts(result)
    assert 9 not in result.titles


def test_c4_an_out_of_range_title_is_ignored() -> None:
    result = apply_checks(grouping(titles=[99]), LINES)
    assert result.titles == frozenset()


def test_c4_a_title_is_settled_before_items_are_read() -> None:
    """A line claimed as both a title and part of an item must not be in two
    places, or C5's "exactly one" stops meaning anything."""
    result = apply_checks(grouping(item(1, 2), titles=[1]), LINES)
    assert "EDUCATION" not in texts(result)
    assert texts(result).count("Cornell University, Ithaca NY") == 1


def test_c4_marks_the_item_that_follows_a_title() -> None:
    result = apply_checks(grouping(item(2), item(5), titles=[1, 4]), LINES)
    marked = [i for i in result.items if i.after_section_title]
    assert len(marked) == 2
    assert {i.text for i in marked} == {
        "Cornell University, Ithaca NY",
        "Research Assistant, Campus Policy Lab",
    }


# --- C5: no line is lost ------------------------------------------------------


def test_c5_every_leftover_line_becomes_its_own_other_item() -> None:
    result = apply_checks(grouping(item(5)), LINES)
    assert len(result.items) == len(LINES)
    assert result.from_leftover == len(LINES) - 1


def test_c5_an_empty_grouping_still_returns_every_line() -> None:
    result = apply_checks(grouping(), LINES)
    assert texts(result) == [assemble_text([line]) for line in LINES]
    assert result.from_model == 0


def test_c5_items_come_back_in_document_order() -> None:
    result = apply_checks(grouping(item(9), item(5), item(2)), LINES)
    assert texts(result) == [
        "EDUCATION",
        "Cornell University, Ithaca NY",
        "BA in Economics, expected May 2027",
        "EXPERIENCE",
        "Research Assistant, Campus Policy Lab",
        "Cleaned and merged 12 survey datasets",
        "covering 3,400 responses",
        "SKILLS",
        "Python, SQL, Stata, Excel",
    ]


def test_c5_no_input_means_no_items() -> None:
    result = apply_checks(grouping(item(1)), [])
    assert result.items == []


# --- Properties (PBT-02, PBT-03) ----------------------------------------------

_BULLET_MARKS = ["• ", "- ", "— ", "1. ", "2) ", "▪  ", "*"]

# Bullet-only lines are drawn explicitly: free text generates "• " about never,
# and that exact shape is what broke assemble_text (see the regression test
# below). A property is only as good as the inputs it actually reaches.
_line = st.one_of(
    st.text(min_size=1, max_size=40).filter(lambda t: t.strip() and "\n" not in t),
    st.sampled_from(_BULLET_MARKS),
    st.builds(lambda mark, body: mark + body, st.sampled_from(_BULLET_MARKS), st.text(max_size=20)),
).filter(lambda t: t.strip() and "\n" not in t)
_lines = st.lists(_line, min_size=1, max_size=12)


@st.composite
def _groupings(draw: st.DrawFn, line_count: int) -> ParsedGrouping:
    """Arbitrary model output, including numbers the model had no right to send."""
    numbers = st.integers(min_value=-2, max_value=line_count + 3)
    items = draw(
        st.lists(
            st.builds(
                ProposedItem,
                lines=st.lists(numbers, min_size=1, max_size=5),
                section=st.sampled_from(SECTIONS),
                kind=st.sampled_from(["heading", "bullet"]),
            ),
            max_size=8,
        )
    )
    return ParsedGrouping(
        items=items,
        section_title_lines=draw(st.lists(numbers, max_size=4)),
    )


@settings(max_examples=300)
@given(_lines, st.data())
def test_p_rp_1_no_line_is_ever_lost(lines: list[str], data: st.DataObject) -> None:
    """P-RP-1 — the property that makes this feature safe to ship.

    For ANY input text and ANY model output, every non-empty input line appears
    in exactly one item. A grouping model that quietly omits a bullet produces a
    resume the user never notices is short, and no amount of prompt wording
    prevents that; this does.
    """
    result = apply_checks(data.draw(_groupings(len(lines))), lines)
    accounted = [
        assemble_text([lines[n - 1]]) for n in range(1, len(lines) + 1) if n not in result.titles
    ]
    joined = " ".join(i.text for i in result.items)
    for fragment in accounted:
        assert fragment in joined, f"line lost: {fragment!r}"


@settings(max_examples=300)
@given(_lines, st.data())
def test_p_rp_2_text_is_derivable_from_its_source_lines(
    lines: list[str], data: st.DataObject
) -> None:
    """P-RP-2 (PBT-02 round-trip): an item's text differs from the resume's own
    words by bullet-strip and whitespace-collapse alone -- no other character.

    Every accepted item's text must be reachable by taking some run of input
    lines and assembling it as its kind is assembled: one space for a bullet,
    " | " for a heading (P-RP-15, 2026-12-17). Since the model never returns text
    at all, a failure here would mean OUR assembly introduced characters.
    """
    result = apply_checks(data.draw(_groupings(len(lines))), lines)
    for i in result.items:
        reachable = {
            assemble_item_text(lines[start:stop], i.kind)
            for start in range(len(lines))
            for stop in range(start + 1, len(lines) + 1)
        }
        assert i.text in reachable


@settings(max_examples=300)
@given(_lines, st.data())
def test_p_rp_3_and_4_lines_are_used_once_and_consecutively(
    lines: list[str], data: st.DataObject
) -> None:
    """P-RP-3 (C2) and P-RP-4 (C3), asserted through the text: no input line's
    content appears in two items."""
    result = apply_checks(data.draw(_groupings(len(lines))), lines)
    seen: list[str] = []
    for i in result.items:
        # Discount the " | " a heading's join adds (P-RP-15); the bound is about
        # the resume's own characters.
        seen.append(i.text.replace(HEADING_SEPARATOR, " ") if i.kind == "heading" else i.text)
    # Total assembled length never exceeds the input's -- a line used twice
    # would make it longer.
    assert sum(len(_squash(t)) for t in seen) <= sum(len(_squash(line)) for line in lines)


@settings(max_examples=300)
@given(_lines, st.data())
def test_p_rp_8_a_line_is_a_title_only_if_the_vocabulary_accepts_it(
    lines: list[str], data: st.DataObject
) -> None:
    """P-RP-8. The model's claim is never enough on its own."""
    result = apply_checks(data.draw(_groupings(len(lines))), lines)
    for n in result.titles:
        assert 1 <= n <= len(lines)
        assert is_section_title(lines[n - 1])


@settings(max_examples=300)
@given(_lines, st.data())
def test_item_text_is_never_empty(lines: list[str], data: st.DataObject) -> None:
    """RI-5. An empty item would fail ResumeItem's own validator at commit."""
    result = apply_checks(data.draw(_groupings(len(lines))), lines)
    assert all(i.text.strip() for i in result.items)


@pytest.mark.parametrize("line", ["• ", "-  ", "1. ", "— ", "2) "])
def test_a_line_that_is_only_a_bullet_mark_keeps_its_text(line: str) -> None:
    """Regression, found by a direct check after the properties passed.

    Stripping the mark left empty text, which fails ResumeItem's RI-5 validator
    -- a 500 on a real resume containing a stray bullet line. 300 Hypothesis
    examples did not generate this shape; the strategy now draws it explicitly.
    """
    assert assemble_text([line]).strip()
    result = apply_checks(grouping(), [line])
    assert len(result.items) == 1
    assert result.items[0].text.strip()


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


# --- P-RP-15: a heading's lines are joined with " | " (2026-12-17) -----------


def test_a_two_line_heading_from_the_model_joins_with_a_bar() -> None:
    """Required test (business-rules.md §2a, 2026-12-17). The model itself may
    return a heading as two lines; it is joined the same way the merge joins."""
    lines = ["Finger Lakes Health Collective", "June 2026 - August 2026", "Built a dashboard"]
    grouping = ParsedGrouping(
        items=[
            ProposedItem(lines=[1, 2], section="experience", kind="heading"),
            ProposedItem(lines=[3], section="experience", kind="bullet"),
        ],
        section_title_lines=[],
    )
    result = apply_checks(grouping, lines)
    assert [i.text for i in result.items] == [
        "Finger Lakes Health Collective | June 2026 - August 2026",
        "Built a dashboard",
    ]


def test_a_two_line_bullet_still_joins_with_one_space() -> None:
    """Required test. A wrapped bullet is one sentence; no bar inside it."""
    lines = ["• Cleaned and merged 12 survey datasets", "   covering 3,400 responses"]
    grouping = ParsedGrouping(
        items=[ProposedItem(lines=[1, 2], section="experience", kind="bullet")],
        section_title_lines=[],
    )
    result = apply_checks(grouping, lines)
    assert [i.text for i in result.items] == [
        "Cleaned and merged 12 survey datasets covering 3,400 responses"
    ]


def test_only_the_first_heading_line_loses_a_bullet_mark() -> None:
    assert assemble_heading_text(["- Acme", "- remote"]) == "Acme | - remote"


def test_blank_heading_lines_add_no_empty_segment() -> None:
    assert assemble_heading_text(["Acme", "   ", "2026"]) == "Acme | 2026"


@settings(max_examples=300)
@given(_lines)
def test_p_rp_15_the_bar_join_has_the_space_join_words_in_order(lines: list[str]) -> None:
    """P-RP-15. Dropping the separators gives back the space join's words, in
    order -- the heading join adds a separator and nothing else."""

    def words(text: str) -> list[str]:
        return [w for w in text.split() if w != "|"]

    assert words(assemble_heading_text(lines)) == words(assemble_text(lines))
