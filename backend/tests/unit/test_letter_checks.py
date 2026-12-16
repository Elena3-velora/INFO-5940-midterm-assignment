"""Unit 4 Step 1: paragraph checks (business-rules.md sections 2 and 5, FR-707)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.verification import check_paragraph, find_format_flags

NO_TERMS: frozenset[str] = frozenset()

# --- Format flags (D-3) -----------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "flags"),
    [
        ("I am excited to apply to [Company Name].", ["placeholder:[Company Name]"]),
        ("Your {role} sounds ideal.", ["placeholder:{role}"]),
        ("I admire <Company>.", ["placeholder:<Company>"]),
        ("[X] and [X] again.", ["placeholder:[X]"]),
        ("Dear Hiring Manager, I am applying.", ["greeting"]),
        ("To whom it may concern: I apply.", ["greeting"]),
        ("Hi there, I apply.", ["greeting"]),
        ("I look forward to hearing from you.\nSincerely,", ["sign_off"]),
        ("Thank you for reading. Best regards", ["sign_off"]),
        ("Thank you for your time.", []),
        ("Highly motivated to join your team.", []),
        ("I acted respectfully.", []),
        ("Greetings aside, I apply.", ["greeting"]),
        ("A plain paragraph with no problems.", []),
    ],
)
def test_format_flags(text: str, flags: list[str]) -> None:
    assert find_format_flags(text) == flags


# --- Claim checks reuse Unit 3's finders --------------------------------------------


def test_a_number_from_no_cited_source_is_flagged() -> None:
    sources = ["Wrote a SQL dashboard used weekly by 12 clinic managers"]
    assert check_paragraph("My dashboard served 40 managers.", sources, NO_TERMS) == [
        "unsupported_number:40"
    ]


def test_company_and_role_count_as_sources() -> None:
    """Decision 4: 'Data Analyst' typed by the user supports the paragraph."""
    text = "I am applying for the Data Analyst role at Lakeside Mutual."
    jd_terms = frozenset({"Lakeside", "Mutual"})
    assert check_paragraph(text, ["Lakeside Mutual", "Data Analyst"], jd_terms) == []
    assert check_paragraph(text, [], jd_terms) == [
        "unsupported_term:Lakeside",
        "unsupported_term:Mutual",
    ]


def test_a_closing_with_no_sources_and_no_claims_passes() -> None:
    """L6: no invalid_source_ids short-circuit."""
    text = "I would welcome the chance to talk about how I could help your team."
    assert check_paragraph(text, [], NO_TERMS) == []


def test_with_no_sources_a_claim_is_still_flagged() -> None:
    assert check_paragraph("I led 3 projects in Python.", [], NO_TERMS) == [
        "unsupported_number:3",
        "verb_inflation:led",
        "unsupported_term:Python",
    ]


def test_a_claim_only_a_requirement_states_is_flagged() -> None:
    """CL-9: requirement text is never passed as a source."""
    requirement = "Exposure to AWS, particularly S3 and Redshift"
    sources = ["Used Python a little bit to clean up some of the sales files"]
    flags = check_paragraph("I have used AWS and Python.", sources, frozenset({"AWS"}))
    assert flags == ["unsupported_term:AWS"]
    assert "AWS" in requirement  # the claim's only home


def test_format_and_claim_flags_together_claims_first() -> None:
    assert check_paragraph("Dear team, I built 5 tools.", ["Helped"], NO_TERMS) == [
        "unsupported_number:5",
        "verb_inflation:built",
        "greeting",
    ]


# --- Properties -----------------------------------------------------------------------

source_line = st.sampled_from(
    [
        "Wrote a SQL dashboard used weekly by 12 clinic managers",
        "Built a Python pipeline that reconciled 18 months of records",
        "Presented findings to a committee of 9 staff",
        "Collected 40,000 bus arrival records over four months",
        "Python, SQL, R, Tableau, pandas, scikit-learn, Git",
    ]
)


@given(sources=st.lists(source_line, min_size=1, max_size=4))
def test_copied_source_text_has_no_claim_flags(sources: list[str]) -> None:
    """CL-10."""
    text = " ".join(f"{s}." for s in sources)
    assert check_paragraph(text, sources, frozenset({"SQL", "Python"})) == []


@given(
    text=st.sampled_from(["I led 12 analysts using AWS.", "I built 40 dashboards in Docker."]),
    sources=st.lists(source_line, max_size=3),
    extra=source_line,
)
def test_adding_a_source_never_adds_a_flag(text: str, sources: list[str], extra: str) -> None:
    before = set(check_paragraph(text, sources, frozenset({"AWS"})))
    after = set(check_paragraph(text, [*sources, extra], frozenset({"AWS"})))
    assert after <= before
