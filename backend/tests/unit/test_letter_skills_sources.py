"""L3a: skills-line sources for tools (Unit 4 approval change 2, 2026-12-17).

If a paragraph names a tool it does not cite, and an entry-less skills line
contains it, code adds that line as a source before the check. Tools only: the
line never supports a number or a verb, which could belong to a different job.

Fixture resume (tests/unit/suggestion_fixtures.py): `sk1` is the entry-less
skills line "Python, SQL, Tableau". The JD makes Docker and AWS terms.
"""

from __future__ import annotations

from app.models import ProposedLetter, ResumeItem
from app.services.cover_letter import draft_cover_letter
from app.store import SessionState
from app.verification import (
    check_paragraph,
    find_unsupported_numbers,
    find_unsupported_terms,
    find_verb_inflation,
)
from tests.unit.letter_fixtures import CLOSING, EVIDENCE, OPENING, llm_returning, para, session
from tests.unit.suggestion_fixtures import item


async def _paragraph(s: SessionState, text: str, *sources: str) -> tuple[list[str], list[str]]:
    """Draft a letter whose third paragraph is `text`; return its (source_ids, flags)."""
    letter = ProposedLetter(
        paragraphs=[para(OPENING), para(EVIDENCE, "exp1.b1", "exp1.b2"), para(text, *sources),
                    para(CLOSING)]
    )  # fmt: skip
    result = await draft_cover_letter(llm_returning(letter), s, None, None)
    third = result.paragraphs[2]
    return third.source_ids, third.flags


def _with(*extra: ResumeItem) -> SessionState:
    s = session()
    s.resume_items = [*s.resume_items, *extra]
    return s


# --- the rule --------------------------------------------------------------------------


async def test_an_uncited_tool_on_the_skills_line_adds_that_line_and_passes() -> None:
    sources, flags = await _paragraph(session(), "I hope to grow my SQL and Python skills here.")
    assert sources == ["sk1"]
    assert flags == []


async def test_the_added_line_follows_the_cited_sources() -> None:
    sources, flags = await _paragraph(
        session(), "I helped clean survey data, using Tableau.", "exp1.b2"
    )
    assert sources == ["exp1.b2", "sk1"]
    assert flags == []


async def test_a_tool_on_no_skills_line_is_still_flagged_and_adds_nothing() -> None:
    sources, flags = await _paragraph(session(), "I would like to learn Docker.")
    assert sources == []
    assert flags == ["unsupported_term:Docker"]


async def test_a_tool_already_cited_adds_nothing() -> None:
    sources, flags = await _paragraph(session(), "I work in Python, SQL and Tableau.", "sk1")
    assert sources == ["sk1"]
    assert flags == []


async def test_a_paragraph_naming_no_tool_adds_nothing() -> None:
    sources, _ = await _paragraph(session(), CLOSING)
    assert sources == []


# --- tools only: never numbers or verbs ----------------------------------------------


async def test_the_skills_line_never_supports_a_number_or_a_verb() -> None:
    """The line says 3 and "led"; the paragraph's 3 and "led" stay flagged."""
    s = session()
    line = item("sk1", None, "bullet", "skills", "Python (3 years), led SQL club")
    s.resume_items = [line if i.id == "sk1" else i for i in s.resume_items]
    text = "I led a team for 3 years using Python."
    sources, flags = await _paragraph(s, text)

    assert sources == ["sk1"]  # added for Python
    numbers_and_verbs = find_unsupported_numbers(text, []) + find_verb_inflation(text, [])
    assert numbers_and_verbs, "fixture must contain a number and a strong verb"
    assert flags == numbers_and_verbs  # the term flag is gone, nothing else is


def test_check_paragraph_gives_tool_sources_to_the_term_check_only() -> None:
    text = "I led a team of 3 in Python."
    line = ["Python (3 years), led SQL club"]
    jd_terms = frozenset({"Python"})
    assert find_unsupported_terms(text, [], jd_terms) == ["unsupported_term:Python"]

    flags = check_paragraph(text, [], jd_terms, tool_sources=line)

    assert flags == find_unsupported_numbers(text, []) + find_verb_inflation(text, [])
    assert check_paragraph(text, [], jd_terms) == flags + ["unsupported_term:Python"]


# --- which lines count ---------------------------------------------------------------


async def test_a_skills_line_inside_an_entry_is_not_used() -> None:
    s = _with(item("sk2", "proj1", "bullet", "skills", "Docker"))
    sources, flags = await _paragraph(s, "I would like to learn Docker.")
    assert sources == []
    assert flags == ["unsupported_term:Docker"]


async def test_an_entry_less_line_outside_skills_is_not_used() -> None:
    s = _with(item("oth9", None, "bullet", "other", "Docker"))
    sources, flags = await _paragraph(s, "I would like to learn Docker.")
    assert sources == []
    assert flags == ["unsupported_term:Docker"]


async def test_one_line_per_tool_in_document_order() -> None:
    s = _with(item("sk2", None, "bullet", "skills", "SQL, Docker"))
    sources, flags = await _paragraph(s, "I use SQL every week.")
    assert sources == ["sk1"]  # the first line already supports SQL
    assert flags == []


async def test_a_second_line_is_added_only_for_a_tool_the_first_lacks() -> None:
    s = _with(item("sk2", None, "bullet", "skills", "SQL, Docker"))
    sources, flags = await _paragraph(s, "I use SQL and Docker every week.")
    assert sources == ["sk1", "sk2"]
    assert flags == []
