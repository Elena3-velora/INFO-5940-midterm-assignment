"""Section titles and entry construction (business-logic-model.md §2.1-§2.2)."""

from __future__ import annotations

from collections import defaultdict

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.models.resume import ResumeItem, Section
from app.services.grouping import (
    QUALIFIERS,
    SECTION_PREFIX,
    SECTION_WORDS,
    AssembledItem,
    assemble_text,
    build_entries,
    is_section_title,
    strip_bullet_mark,
)

SECTIONS: list[Section] = ["education", "experience", "project", "skills", "other"]


class Ids:
    """SessionState's two allocation methods, nothing else (P-ID-2: no reuse)."""

    def __init__(self) -> None:
        self._counters: dict[str, int] = defaultdict(int)
        self.issued: list[str] = []

    def next_id(self, prefix: str) -> str:
        self._counters[prefix] += 1
        issued = f"{prefix}{self._counters[prefix]}"
        self.issued.append(issued)
        return issued

    def next_bullet_id(self, entry_id: str) -> str:
        key = f"{entry_id}.b"
        self._counters[key] += 1
        issued = f"{entry_id}.b{self._counters[key]}"
        self.issued.append(issued)
        return issued


def heading(text: str, section: Section = "experience", **kw: object) -> AssembledItem:
    return AssembledItem(text=text, section=section, kind="heading", **kw)  # type: ignore[arg-type]


def bullet(text: str, section: Section = "experience", **kw: object) -> AssembledItem:
    return AssembledItem(text=text, section=section, kind="bullet", **kw)  # type: ignore[arg-type]


# --- C4: what counts as a section title (§2.1) -------------------------------


def test_python_sql_is_not_a_section_title() -> None:
    """REQUIRED TEST, business-rules.md §2 (team-reported 2026-12-16).

    Two words, no digit, so the first version of C4 accepted it -- and a line
    wrongly called a section title is removed from the resume. This test exists
    because accepting it would delete the user's skills line.
    """
    assert is_section_title("Python, SQL") is False


def test_analyst_intern_example_co_is_not_a_section_title() -> None:
    """REQUIRED TEST, business-rules.md §2 (team-reported 2026-12-16).

    Four words, no digit; the old test accepted it and would have deleted a job
    heading.
    """
    assert is_section_title("Analyst Intern, Example Co") is False


@pytest.mark.parametrize(
    "line",
    [
        "EDUCATION",
        "Relevant Coursework",
        "Awards and Honors",
        "TECHNICAL SKILLS",
        "Professional Experience",
        "Education:",
        "  Skills  ",
        "Awards & Honors",
        "Work History",
    ],
)
def test_real_section_titles_are_accepted(line: str) -> None:
    assert is_section_title(line) is True


@pytest.mark.parametrize(
    "line",
    [
        "Relevant Additional",  # two qualifiers, names no section
        "and",
        "Core Key Other",
        "",
        "   ",
        "2021 - 2025",
        "Cornell University",
        "Built a Python pipeline for survey data",
        "My Toolkit",  # the documented cost of a closed vocabulary
        "Education and Volunteering at Cornell",  # "at", "cornell" outside the vocabulary
    ],
)
def test_non_titles_are_rejected(line: str) -> None:
    assert is_section_title(line) is False


def test_case_and_trailing_punctuation_are_ignored() -> None:
    assert is_section_title("Education:")
    assert is_section_title("EDUCATION")
    assert is_section_title("education")


def test_a_title_needs_at_least_one_section_word() -> None:
    assert all(not is_section_title(q.title()) for q in QUALIFIERS)


@given(st.sampled_from(sorted(SECTION_WORDS)))
def test_every_section_word_alone_is_a_title(word: str) -> None:
    assert is_section_title(word)
    assert is_section_title(word.upper())


# --- Text assembly (§2.1) ----------------------------------------------------


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("• Cleaned 12 datasets", "Cleaned 12 datasets"),
        ("- Cleaned 12 datasets", "Cleaned 12 datasets"),
        ("— Cleaned 12 datasets", "Cleaned 12 datasets"),
        ("1. Cleaned 12 datasets", "Cleaned 12 datasets"),
        ("2) Cleaned 12 datasets", "Cleaned 12 datasets"),
        ("  ▪  Cleaned 12 datasets", "Cleaned 12 datasets"),
        ("Cleaned 12 datasets", "Cleaned 12 datasets"),
    ],
)
def test_bullet_marks_are_stripped(line: str, expected: str) -> None:
    assert strip_bullet_mark(line) == expected


def test_a_dash_inside_the_text_survives() -> None:
    """Only a LEADING mark goes. "co-authored" and "2021-2025" are content."""
    assert strip_bullet_mark("co-authored a 2021-2025 review") == "co-authored a 2021-2025 review"
    assert strip_bullet_mark("• co-authored a 2021-2025 review") == "co-authored a 2021-2025 review"


def test_wrapped_lines_join_with_one_space() -> None:
    assert (
        assemble_text(["• Cleaned and merged 12 survey datasets", "   covering 3,400 responses"])
        == "Cleaned and merged 12 survey datasets covering 3,400 responses"
    )


def test_only_the_first_line_loses_its_mark() -> None:
    """A dash opening line two is the user's own punctuation, not a bullet."""
    assert assemble_text(["• Led a team", "- and shipped it"]) == "Led a team - and shipped it"


# --- §2.2: how entries are built ---------------------------------------------


def test_a_bullet_belongs_to_the_nearest_heading_above_it() -> None:
    items = build_entries(
        [
            heading("Research Assistant, Campus Policy Lab"),
            bullet("Cleaned 12 datasets"),
            heading("Teaching Assistant, INFO 1200"),
            bullet("Graded 60 problem sets"),
        ],
        ids=Ids(),
    )
    assert [(i.id, i.entry_id) for i in items] == [
        ("exp1.h", "exp1"),
        ("exp1.b1", "exp1"),
        ("exp2.h", "exp2"),
        ("exp2.b1", "exp2"),
    ]


def test_an_entry_ends_at_a_section_title() -> None:
    items = build_entries(
        [
            heading("Research Assistant"),
            bullet("Cleaned 12 datasets"),
            bullet("Python, SQL, Stata", section="skills", after_section_title=True),
        ],
        ids=Ids(),
    )
    assert items[-1].entry_id is None
    assert items[-1].id == "skl1"


def test_an_entry_ends_at_a_change_of_section() -> None:
    """RI-4: the entry cannot absorb a bullet from another section."""
    items = build_entries(
        [
            heading("Research Assistant", section="experience"),
            bullet("Cleaned 12 datasets", section="experience"),
            bullet("Built a budgeting app", section="project"),
        ],
        ids=Ids(),
    )
    assert items[1].entry_id == "exp1"
    assert items[2].entry_id is None
    assert items[2].id == "prj1"


def test_a_bullet_with_no_heading_above_it_is_entry_less() -> None:
    items = build_entries([bullet("Python, SQL, Stata", section="skills")], ids=Ids())
    assert items == [
        ResumeItem(
            id="skl1", entry_id=None, kind="bullet", section="skills", text="Python, SQL, Stata"
        )
    ]


def test_the_fallback_shape_produces_only_entry_less_items() -> None:
    """Q2's fallback emits no headings, so §2.2 makes every item entry-less."""
    items = build_entries([bullet(f"line {n}", section="other") for n in range(5)], ids=Ids())
    assert all(i.entry_id is None for i in items)
    assert [i.id for i in items] == ["oth1", "oth2", "oth3", "oth4", "oth5"]


def test_bullet_numbers_never_reset_within_an_entry() -> None:
    items = build_entries(
        [heading("Research Assistant"), *[bullet(f"did thing {n}") for n in range(3)]],
        ids=Ids(),
    )
    assert [i.id for i in items[1:]] == ["exp1.b1", "exp1.b2", "exp1.b3"]


def test_a_heading_and_an_entry_less_item_share_the_prefix_counter() -> None:
    """They must: domain-entities.md §7 gives both the <prefix><n> form, so a
    shared counter is what stops exp2 naming an entry and an item at once."""
    items = build_entries(
        [bullet("a loose line", section="experience"), heading("Research Assistant")],
        ids=Ids(),
    )
    assert [i.id for i in items] == ["exp1", "exp2.h"]


# --- Properties (PBT-03) ------------------------------------------------------

_items = st.builds(
    AssembledItem,
    text=st.text(min_size=1).filter(lambda t: t.strip()),
    section=st.sampled_from(SECTIONS),
    kind=st.sampled_from(["heading", "bullet"]),
    after_section_title=st.booleans(),
)


@given(st.lists(_items, max_size=25))
def test_p_rp_10_every_entry_id_has_exactly_one_heading(items: list[AssembledItem]) -> None:
    """P-RP-10 / RI-2: exactly one heading per entry_id, and (RI-1) every
    heading has one."""
    built = build_entries(items, ids=Ids())
    headings: dict[str, int] = defaultdict(int)
    for item in built:
        if item.kind == "heading":
            assert item.entry_id is not None
            headings[item.entry_id] += 1
    assert all(count == 1 for count in headings.values())
    for item in built:
        if item.entry_id is not None:
            assert headings[item.entry_id] == 1


@given(st.lists(_items, max_size=25))
def test_p_rp_9_all_items_in_an_entry_share_a_section(items: list[AssembledItem]) -> None:
    """P-RP-9 / RI-4, enforced by the "change of section" rule in §2.2."""
    built = build_entries(items, ids=Ids())
    sections: dict[str, set[Section]] = defaultdict(set)
    for item in built:
        if item.entry_id is not None:
            sections[item.entry_id].add(item.section)
    assert all(len(s) == 1 for s in sections.values())


@given(st.lists(_items, max_size=25))
def test_no_item_is_added_or_dropped_and_order_is_kept(items: list[AssembledItem]) -> None:
    """build_entries assigns IDs; it is not allowed to edit, drop or reorder."""
    built = build_entries(items, ids=Ids())
    assert [(i.text, i.kind) for i in built] == [(i.text, i.kind) for i in items]


@given(st.lists(_items, max_size=25))
def test_p_id_2_every_id_is_unique(items: list[AssembledItem]) -> None:
    built = build_entries(items, ids=Ids())
    ids = [i.id for i in built]
    assert len(ids) == len(set(ids))


@given(st.lists(_items, max_size=25))
def test_an_id_prefix_matches_the_section_it_was_born_in(items: list[AssembledItem]) -> None:
    built = build_entries(items, ids=Ids())
    for item in built:
        if item.entry_id is None:
            assert item.id.startswith(SECTION_PREFIX[item.section])
