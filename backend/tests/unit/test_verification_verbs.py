"""Verb inflation tests (business-rules.md section 3, FR-422)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.verification.verbs import VERB_LEVEL, find_verb_inflation, max_level

# --- The team's named case --------------------------------------------------


def test_flags_helped_to_founded() -> None:
    """The test the team asked for by name."""
    assert find_verb_inflation("Founded the analytics team", ["Helped the analytics team"]) == [
        "verb_inflation:founded"
    ]


# --- The 2026-12-16 extension ----------------------------------------------


def test_coordinated_is_level_2() -> None:
    assert VERB_LEVEL["coordinated"] == 2


@pytest.mark.parametrize("form", ["write", "writes", "writing", "wrote", "written"])
def test_write_is_level_2_in_every_common_form(form: str) -> None:
    """Unit 3 approval, change 2."""
    assert VERB_LEVEL[form] == 2


def test_wrote_to_built_is_not_flagged() -> None:
    """The live walkthrough's false flag: "Wrote" -> "Built" is not inflation."""
    assert (
        find_verb_inflation(
            "Built a SQL dashboard used weekly by 12 clinic managers",
            ["Wrote a SQL dashboard used weekly by 12 clinic managers"],
        )
        == []
    )


def test_wrote_to_led_is_still_flagged() -> None:
    assert find_verb_inflation("Led the SQL dashboard work", ["Wrote a SQL dashboard"]) == [
        "verb_inflation:led"
    ]


@pytest.mark.parametrize(
    "verb", ["founded", "headed", "oversaw", "orchestrated", "established", "drove"]
)
def test_added_verbs_are_level_3(verb: str) -> None:
    assert VERB_LEVEL[verb] == 3


@pytest.mark.parametrize(
    "lemma,forms",
    [
        ("head", ["head", "heads", "heading", "headed"]),
        ("oversee", ["oversee", "oversees", "overseeing", "oversaw", "overseen"]),
        ("drive", ["drive", "drives", "driving", "drove", "driven"]),
        ("establish", ["establish", "establishes", "establishing", "established"]),
        ("orchestrate", ["orchestrate", "orchestrates", "orchestrating", "orchestrated"]),
    ],
)
def test_inflected_forms_are_all_present(lemma: str, forms: list[str]) -> None:
    for form in forms:
        assert VERB_LEVEL[form] == 3, form


# --- The one exclusion, team-confirmed --------------------------------------


def test_bare_found_is_excluded() -> None:
    """'Found and fixed' means 'find' far more often than 'found a company'."""
    assert "found" not in VERB_LEVEL
    assert find_verb_inflation("Found and fixed 12 data errors", ["Helped with data quality"]) == []


def test_other_found_forms_are_still_level_3() -> None:
    for form in ("founds", "founding", "founded"):
        assert VERB_LEVEL[form] == 3, form


# --- managed is level 3, not 2 ---------------------------------------------


def test_managed_is_level_3_per_tech_env_section_9() -> None:
    """The plan's option A wrongly placed it at 2; the design pinned it to section 9."""
    for form in ("manage", "manages", "managing", "managed"):
        assert VERB_LEVEL[form] == 3, form


def test_managed_flags_against_a_level_2_source() -> None:
    assert find_verb_inflation("Managed the rollout", ["Developed the rollout"]) == [
        "verb_inflation:managed"
    ]


# --- The floor of 1 ---------------------------------------------------------


def test_floor_makes_took_part_in_to_led_flag() -> None:
    """A source with no listed verb is level 0; the floor raises the threshold to 1."""
    assert max_level("Took part in the migration") == 0
    assert find_verb_inflation("Led the migration", ["Took part in the migration"]) == [
        "verb_inflation:led"
    ]


def test_level_1_verb_is_never_flagged() -> None:
    assert find_verb_inflation("Helped the team", ["Took part in the team"]) == []


def test_equal_level_is_not_inflation() -> None:
    """Tier comparison, not literal presence: a synonym swap at the same level passes."""
    assert find_verb_inflation("Coordinated the launch", ["Designed the launch"]) == []
    assert find_verb_inflation("Owned delivery", ["Led delivery"]) == []


def test_downgrade_is_never_flagged() -> None:
    assert find_verb_inflation("Supported the rollout", ["Led the rollout"]) == []


# --- Properties -------------------------------------------------------------


ALL_FORMS = sorted(VERB_LEVEL)


@given(verb=st.sampled_from(ALL_FORMS))
def test_a_verb_is_never_flagged_against_itself(verb: str) -> None:
    """P-VERB-1: a verb copied from a source is never inflation."""
    assert find_verb_inflation(f"I {verb} the project", [f"I {verb} the project"]) == []


@given(proposed=st.sampled_from(ALL_FORMS), source=st.sampled_from(ALL_FORMS))
def test_flagged_implies_strictly_higher_level(proposed: str, source: str) -> None:
    """P-VERB-2: the invariant - flags only ever mean 'higher than the source'."""
    flags = find_verb_inflation(proposed, [source])
    threshold = max(VERB_LEVEL[source], 1)
    if flags:
        assert VERB_LEVEL[proposed] > threshold
    else:
        assert VERB_LEVEL[proposed] <= threshold


@given(st.text(max_size=120))
def test_never_raises(text: str) -> None:
    find_verb_inflation(text, [text])
    max_level(text)


def test_case_is_ignored() -> None:
    assert find_verb_inflation("LED the team", ["helped the team"]) == ["verb_inflation:led"]


def test_a_repeated_verb_is_flagged_once() -> None:
    flags = find_verb_inflation("Led and led again", ["Helped"])
    assert flags == ["verb_inflation:led"]


def test_substring_matches_are_not_verbs() -> None:
    """'money' contains 'one'; 'leading' is a real form but 'misleading' is not."""
    assert max_level("money") == 0
    assert max_level("overseeing") == 3
