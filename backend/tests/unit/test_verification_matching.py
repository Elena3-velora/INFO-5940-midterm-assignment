"""verify_suggestion() and the matching invariants (FR-420 to FR-423, PBT-03)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from app.models import RequirementMatch
from app.verification import (
    INVALID_SOURCE_IDS,
    evidence_invariant_holds,
    find_invalid_evidence,
    verify_match_evidence,
    verify_suggestion,
)

KNOWN = {
    "exp1.h": "Senior Data Analyst, Acme Corp, 2023-2024",
    "exp1.b1": "Helped migrate 12 dashboards to the new platform",
    "fact1": "I was the only person working on the migration",
}


# --- The two headline PBT-03 invariants ------------------------------------


def test_a_number_copied_from_a_source_is_never_flagged() -> None:
    assert (
        verify_suggestion("Migrated 12 dashboards", ["exp1.b1"], KNOWN, jd_terms=frozenset()) == []
    )


def test_a_suggestion_identical_to_its_source_has_no_flags() -> None:
    assert verify_suggestion(KNOWN["exp1.b1"], ["exp1.b1"], KNOWN, jd_terms=frozenset()) == []


@given(st.sampled_from(sorted(KNOWN)))
def test_identity_is_always_unflagged(source_id: str) -> None:
    assert verify_suggestion(KNOWN[source_id], [source_id], KNOWN, jd_terms=frozenset()) == []


# --- FR-423: the short-circuit ---------------------------------------------


def test_empty_source_ids_short_circuits() -> None:
    assert verify_suggestion("Anything at all", [], KNOWN, jd_terms=frozenset()) == [
        INVALID_SOURCE_IDS
    ]


def test_unknown_source_id_short_circuits() -> None:
    assert verify_suggestion(
        "Migrated 12 dashboards", ["exp9.b9"], KNOWN, jd_terms=frozenset()
    ) == [INVALID_SOURCE_IDS]


def test_one_bad_id_among_good_ones_short_circuits() -> None:
    assert verify_suggestion("x", ["exp1.b1", "nope"], KNOWN, jd_terms=frozenset()) == [
        INVALID_SOURCE_IDS
    ]


def test_short_circuit_returns_only_that_flag() -> None:
    """With no resolvable source there is nothing to check numbers or verbs
    against, so a longer flag list would be misleading."""
    flags = verify_suggestion("Led 99% of 400 projects", [], KNOWN, jd_terms=frozenset())
    assert flags == [INVALID_SOURCE_IDS]


def test_a_retired_id_is_treated_as_unknown() -> None:
    """P-ID-2 from the verification side: a retired ID resolves to nothing."""
    assert verify_suggestion("text", ["exp1.b2"], KNOWN, jd_terms=frozenset()) == [
        INVALID_SOURCE_IDS
    ]


# --- Combined flags ---------------------------------------------------------


def test_number_and_verb_flags_combine() -> None:
    flags = verify_suggestion("Led 40 dashboards", ["exp1.b1"], KNOWN, jd_terms=frozenset())
    assert any(f.startswith("unsupported_number:") for f in flags)
    assert any(f.startswith("verb_inflation:") for f in flags)


def test_headings_are_citable_as_evidence() -> None:
    """FR-410 as amended: a job title is often the only source of a seniority claim."""
    assert (
        verify_suggestion("Senior Data Analyst at Acme", ["exp1.h"], KNOWN, jd_terms=frozenset())
        == []
    )


def test_a_confirmed_fact_can_support_a_claim() -> None:
    """FR-432: a confirmed fact clears a flag the resume alone could not."""
    assert (
        verify_suggestion(
            "Was the only person on the migration", ["fact1"], KNOWN, jd_terms=frozenset()
        )
        == []
    )


def test_flags_are_prefixed_exactly_once() -> None:
    """business-rules.md's snippet would double the prefix; the output must not."""
    for flag in verify_suggestion("Led 40 dashboards", ["exp1.b1"], KNOWN, jd_terms=frozenset()):
        assert flag.count("unsupported_number:") <= 1
        assert flag.count("verb_inflation:") <= 1


@given(st.text(max_size=100))
def test_verify_never_raises(proposed: str) -> None:
    verify_suggestion(proposed, ["exp1.b1"], KNOWN, jd_terms=frozenset())


# --- RequirementMatch invariants (FR-222, FR-223) ---------------------------


def test_verify_match_evidence_is_the_declared_contract() -> None:
    """RESTORED 2026-12-16: component-methods.md and the Foundation FD plan both
    declare verify_match_evidence(status, evidence_ids). Only the convenience
    wrapper shipped, so a caller following the design would hit an ImportError."""
    assert verify_match_evidence("found", ["exp1.b1"]) is True
    assert verify_match_evidence("found", []) is False
    assert verify_match_evidence("not_found", []) is True
    assert verify_match_evidence("not_found", ["exp1.b1"]) is False


def test_needs_confirmation_is_unconstrained_either_way() -> None:
    """FR-222/223 constrain found and not_found only."""
    assert verify_match_evidence("needs_confirmation", []) is True
    assert verify_match_evidence("needs_confirmation", ["exp1.b1"]) is True


def test_verify_match_evidence_works_before_a_model_exists() -> None:
    """Why it takes the fields, not the model: an invalid combination must be
    rejectable before it is ever constructed."""
    assert verify_match_evidence("found", []) is False


@given(
    status=st.sampled_from(["found", "not_found", "needs_confirmation"]),
    ids=st.lists(st.text(min_size=1, max_size=8), min_size=1, max_size=4),
)
def test_the_wrapper_agrees_with_the_contract(status: str, ids: list[str]) -> None:
    """P-VM-1: the two entry points can never disagree.

    Only constructible matches are generated, because RequirementMatch's own
    validator rejects the invalid combinations -- which is precisely why
    verify_match_evidence() takes the fields instead of the model. The useful
    half of the property is the corollary: every match that EXISTS satisfies the
    invariant, so Unit 2 cannot hold a found-with-no-evidence instance at all.
    """
    evidence = [] if status == "not_found" else ids
    match = RequirementMatch(
        requirement="r",
        status=status,  # type: ignore[arg-type]
        evidence_ids=evidence,
    )
    assert evidence_invariant_holds(match) == verify_match_evidence(
        match.status, match.evidence_ids
    )
    assert evidence_invariant_holds(match) is True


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
