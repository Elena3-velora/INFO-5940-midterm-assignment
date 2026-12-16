"""verify_suggestion() and the matching invariants (FR-420 to FR-423, PBT-03)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.models import RequirementMatch
from app.verification import (
    INVALID_SOURCE_IDS,
    drop_unsupported_matches,
    evidence_invariant_holds,
    find_invalid_evidence,
    verify_suggestion,
)

KNOWN = {
    "exp1.h": "Senior Data Analyst, Acme Corp, 2023-2024",
    "exp1.b1": "Helped migrate 12 dashboards to the new platform",
    "fact1": "I was the only person working on the migration",
}


# --- The two headline PBT-03 invariants ------------------------------------


def test_a_number_copied_from_a_source_is_never_flagged() -> None:
    assert verify_suggestion("Migrated 12 dashboards", ["exp1.b1"], KNOWN) == []


def test_a_suggestion_identical_to_its_source_has_no_flags() -> None:
    assert verify_suggestion(KNOWN["exp1.b1"], ["exp1.b1"], KNOWN) == []


@given(st.sampled_from(sorted(KNOWN)))
def test_identity_is_always_unflagged(source_id: str) -> None:
    assert verify_suggestion(KNOWN[source_id], [source_id], KNOWN) == []


# --- FR-423: the short-circuit ---------------------------------------------


def test_empty_source_ids_short_circuits() -> None:
    assert verify_suggestion("Anything at all", [], KNOWN) == [INVALID_SOURCE_IDS]


def test_unknown_source_id_short_circuits() -> None:
    assert verify_suggestion("Migrated 12 dashboards", ["exp9.b9"], KNOWN) == [INVALID_SOURCE_IDS]


def test_one_bad_id_among_good_ones_short_circuits() -> None:
    assert verify_suggestion("x", ["exp1.b1", "nope"], KNOWN) == [INVALID_SOURCE_IDS]


def test_short_circuit_returns_only_that_flag() -> None:
    """With no resolvable source there is nothing to check numbers or verbs
    against, so a longer flag list would be misleading."""
    flags = verify_suggestion("Led 99% of 400 projects", [], KNOWN)
    assert flags == [INVALID_SOURCE_IDS]


def test_a_retired_id_is_treated_as_unknown() -> None:
    """P-ID-2 from the verification side: a retired ID resolves to nothing."""
    assert verify_suggestion("text", ["exp1.b2"], KNOWN) == [INVALID_SOURCE_IDS]


# --- Combined flags ---------------------------------------------------------


def test_number_and_verb_flags_combine() -> None:
    flags = verify_suggestion("Led 40 dashboards", ["exp1.b1"], KNOWN)
    assert any(f.startswith("unsupported_number:") for f in flags)
    assert any(f.startswith("verb_inflation:") for f in flags)


def test_headings_are_citable_as_evidence() -> None:
    """FR-410 as amended: a job title is often the only source of a seniority claim."""
    assert verify_suggestion("Senior Data Analyst at Acme", ["exp1.h"], KNOWN) == []


def test_a_confirmed_fact_can_support_a_claim() -> None:
    """FR-432: a confirmed fact clears a flag the resume alone could not."""
    assert verify_suggestion("Was the only person on the migration", ["fact1"], KNOWN) == []


def test_flags_are_prefixed_exactly_once() -> None:
    """business-rules.md's snippet would double the prefix; the output must not."""
    for flag in verify_suggestion("Led 40 dashboards", ["exp1.b1"], KNOWN):
        assert flag.count("unsupported_number:") <= 1
        assert flag.count("verb_inflation:") <= 1


@given(st.text(max_size=100))
def test_verify_never_raises(proposed: str) -> None:
    verify_suggestion(proposed, ["exp1.b1"], KNOWN)


# --- RequirementMatch invariants (FR-222, FR-223) ---------------------------


def test_evidence_invariant_holds_for_valid_matches() -> None:
    assert evidence_invariant_holds(
        RequirementMatch(requirement="SQL", status="found", evidence_ids=["exp1.b1"])
    )
    assert evidence_invariant_holds(RequirementMatch(requirement="Go", status="not_found"))


def test_find_invalid_evidence_reports_unresolvable_ids() -> None:
    matches = [
        RequirementMatch(requirement="SQL", status="found", evidence_ids=["exp1.b1", "ghost1"]),
    ]
    assert find_invalid_evidence(matches, set(KNOWN)) == ["ghost1"]


def test_find_invalid_evidence_is_empty_when_all_resolve() -> None:
    matches = [RequirementMatch(requirement="SQL", status="found", evidence_ids=["exp1.b1"])]
    assert find_invalid_evidence(matches, set(KNOWN)) == []


# --- Failing closed (NFR-304) ----------------------------------------------


def test_a_match_with_no_resolvable_evidence_becomes_not_found() -> None:
    matches = [RequirementMatch(requirement="SQL", status="found", evidence_ids=["ghost1"])]
    cleaned = drop_unsupported_matches(matches, set(KNOWN))
    assert cleaned[0].status == "not_found"
    assert cleaned[0].evidence_ids == []


def test_a_partially_resolvable_match_is_downgraded_not_dropped() -> None:
    matches = [
        RequirementMatch(requirement="SQL", status="found", evidence_ids=["exp1.b1", "ghost1"])
    ]
    cleaned = drop_unsupported_matches(matches, set(KNOWN))
    assert cleaned[0].status == "needs_confirmation"
    assert cleaned[0].evidence_ids == ["exp1.b1"]


def test_a_fully_resolvable_match_is_untouched() -> None:
    matches = [RequirementMatch(requirement="SQL", status="found", evidence_ids=["exp1.b1"])]
    assert drop_unsupported_matches(matches, set(KNOWN)) == matches


@given(
    status=st.sampled_from(["found", "needs_confirmation", "not_found"]),
    evidence=st.lists(st.sampled_from([*KNOWN, "ghost1", "ghost2"]), max_size=4),
)
def test_cleaned_matches_always_satisfy_the_invariant(status: str, evidence: list[str]) -> None:
    """PBT-03: whatever comes back from the model, what leaves is valid."""
    if status == "found" and not evidence:
        return
    if status == "not_found" and evidence:
        return
    match = RequirementMatch(
        requirement="SQL",
        status=status,  # type: ignore[arg-type]
        evidence_ids=evidence,
    )
    for cleaned in drop_unsupported_matches([match], set(KNOWN)):
        assert evidence_invariant_holds(cleaned)
        assert all(e in KNOWN for e in cleaned.evidence_ids)


@pytest.mark.parametrize("status", ["found", "needs_confirmation"])
def test_cleaning_never_invents_evidence(status: str) -> None:
    match = RequirementMatch(
        requirement="SQL",
        status=status,  # type: ignore[arg-type]
        evidence_ids=["exp1.b1"],
    )
    for cleaned in drop_unsupported_matches([match], set(KNOWN)):
        assert set(cleaned.evidence_ids) <= set(match.evidence_ids)
