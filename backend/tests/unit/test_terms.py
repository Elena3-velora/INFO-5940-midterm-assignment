"""The unsupported-term check (FR-424, team correction 2; business-rules.md section 4).

The T-a to T-l rows are the design's own table; each asserts the exact flag
list, so a check that flags too much fails as surely as one that flags too
little.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.verification import (
    COMMON_TOOLS,
    INVALID_SOURCE_IDS,
    extract_jd_terms,
    find_unsupported_terms,
    verify_suggestion,
)


def _flags(
    jd: str, proposed: str, sources: list[str], requirements: list[str] | None = None
) -> list[str]:
    return find_unsupported_terms(proposed, sources, extract_jd_terms(jd, requirements or []))


# --- The design's table, T-a to T-l ---------------------------------------------


def test_t_a_aws_added_without_a_source_is_flagged() -> None:
    assert _flags("Experience with AWS.", "Built dashboards on AWS", ["Built dashboards"]) == [
        "unsupported_term:AWS"
    ]


def test_t_b_a_lowercase_source_supports_the_term() -> None:
    assert _flags("Experience with AWS.", "Built dashboards on AWS", ["ran jobs on aws"]) == []


def test_t_c_a_word_capitalised_only_at_a_sentence_start_is_not_a_term() -> None:
    terms = extract_jd_terms("Strong SQL skills. Strong communication.", [])
    assert "Strong" not in terms
    assert "SQL" in terms
    assert (
        _flags("Strong SQL skills.", "Strong analysis of sales data", ["Analysed sales data"]) == []
    )


def test_t_d_a_headline_word_also_used_in_lowercase_is_not_a_term() -> None:
    jd = "Required Qualifications\nOur qualifications include a degree."
    assert "Qualifications" not in extract_jd_terms(jd, [])


def test_t_e_capitalised_mid_sentence_words_are_terms() -> None:
    terms = extract_jd_terms("You will use tools such as Docker and Tableau daily.", [])
    assert {"Docker", "Tableau"} <= terms


def test_t_f_a_slash_splits_two_terms() -> None:
    assert {"CI", "CD"} <= extract_jd_terms("Maintain CI/CD pipelines.", [])


def test_t_g_jd_terms_trigger_by_exact_case_only() -> None:
    jd = "Services are written in Go and deployed weekly."
    assert "Go" in extract_jd_terms(jd, [])
    assert _flags(jd, "Helped the launch go live on time", ["Helped the launch"]) == []
    assert _flags(jd, "Wrote services in Go", ["Wrote services"]) == ["unsupported_term:Go"]


def test_t_h_a_proposal_identical_to_its_source_has_no_term_flag() -> None:
    source = "Deployed Docker images to AWS using Kubernetes"
    assert _flags("We use AWS, Docker and Kubernetes.", source, [source]) == []


def test_t_i_lowercase_pandas_is_flagged_through_the_tool_list() -> None:
    """Team's test 3: lowercase 'pandas', in a JD that writes it in lowercase only."""
    jd = "We use pandas for analysis."
    assert "pandas" not in extract_jd_terms(jd, [])  # T1-T4 alone would miss it
    assert _flags(jd, "Cleaned data with pandas", ["Cleaned data"]) == ["unsupported_term:pandas"]


def test_t_j_docker_at_the_start_of_a_jd_line_is_flagged() -> None:
    """Team's test 2: '- Docker' at a line start, which T4 deliberately skips."""
    jd = "Requirements:\n- Docker\n- Experience with dashboards"
    assert "Docker" not in extract_jd_terms(jd, [])  # line start: not a T4 term
    assert _flags(jd, "Packaged the app with Docker", ["Packaged the app"]) == [
        "unsupported_term:Docker"
    ]


def test_t_k_kubernetes_the_jd_never_mentions_is_flagged() -> None:
    """Team's test 4: flagged whether or not the JD mentions the tool."""
    assert _flags("Analyst role. Excel skills.", "Ran jobs on Kubernetes", ["Ran jobs"]) == [
        "unsupported_term:Kubernetes"
    ]


def test_t_l_go_is_not_in_the_tool_list() -> None:
    assert _flags("Analyst role.", "Helped the launch go live", ["Helped the launch"]) == []


# --- The list itself ---------------------------------------------------------------


def test_the_tool_list_is_the_documented_79() -> None:
    assert len(COMMON_TOOLS) == 79
    assert len({t.lower() for t in COMMON_TOOLS}) == 79


@pytest.mark.parametrize(
    "everyday",
    ["Go", "R", "C", "Excel", "React", "Flask", "Swift", "Rust", "Ruby", "Spring", "Snowflake",
     "Oracle", "Selenium", "Postman", "Julia", "Hive"],
)  # fmt: skip
def test_everyday_words_are_left_out(everyday: str) -> None:
    assert everyday.lower() not in {t.lower() for t in COMMON_TOOLS}


def test_spark_matches_only_the_bare_word() -> None:
    assert _flags("Analyst role.", "Sparked interest in the dashboard", ["Built a dashboard"]) == []
    assert _flags("Analyst role.", "Ran spark jobs", ["Ran jobs"]) == ["unsupported_term:Spark"]


def test_one_flag_per_term_using_the_list_spelling() -> None:
    assert _flags("Analyst role.", "PANDAS and pandas and Pandas", ["Analysed data"]) == [
        "unsupported_term:pandas"
    ]


def test_flags_keep_first_appearance_order() -> None:
    assert _flags("Analyst role.", "Used Docker, then AWS, then Docker", ["Used tools"]) == [
        "unsupported_term:Docker",
        "unsupported_term:AWS",
    ]


# --- Shape rules: what is NOT a term -------------------------------------------------


@pytest.mark.parametrize(
    "phrase", ["Finish by the 2nd week.", "Examples, e.g. reports.", "I like A grades."]
)
def test_ordinals_abbreviations_and_single_capitals_are_not_terms(phrase: str) -> None:
    assert extract_jd_terms(f"Note: {phrase}", []) & {"2nd", "e.g", "I", "A"} == set()


def test_shape_terms_are_found_anywhere() -> None:
    terms = extract_jd_terms("PostgreSQL and C++ and S3 and Node.js are used.", [])
    assert {"PostgreSQL", "C++", "S3", "Node.js"} <= terms


def test_requirements_are_a_term_source_too() -> None:
    assert "Looker" in extract_jd_terms("", ["Build reports in Looker"])


def test_a_list_marker_number_starts_a_sentence() -> None:
    assert "Reporting" not in extract_jd_terms("Duties:\n1. Reporting to the lead", [])


# --- Through verify_suggestion ------------------------------------------------------

KNOWN = {"exp1.b1": "Built dashboards in Tableau", "fact1": "I used AWS at my internship"}


def test_verify_suggestion_appends_term_flags() -> None:
    flags = verify_suggestion(
        "Built dashboards in Tableau on AWS", ["exp1.b1"], KNOWN, jd_terms=frozenset({"AWS"})
    )
    assert flags == ["unsupported_term:AWS"]


def test_a_fact_that_names_the_term_supports_it() -> None:
    flags = verify_suggestion(
        "Built dashboards in Tableau on AWS",
        ["exp1.b1", "fact1"],
        KNOWN,
        jd_terms=frozenset({"AWS"}),
    )
    assert flags == []


def test_invalid_source_ids_still_short_circuits() -> None:
    assert verify_suggestion("Docker", ["nope"], KNOWN, jd_terms=frozenset()) == [
        INVALID_SOURCE_IDS
    ]


# --- Properties --------------------------------------------------------------------

words = st.sampled_from(
    ["Built", "dashboards", "AWS", "Docker", "pandas", "sales", "Tableau", "data", "Go", "the"]
)
sentences = st.lists(words, min_size=1, max_size=8).map(" ".join)
jds = st.lists(st.sampled_from(["We use AWS.", "Docker daily.", "Know Tableau and Go well.", "Strong skills."]),
               max_size=4).map(" ".join)  # fmt: skip


@given(sentences, jds)
def test_p_sg_12_a_term_copied_from_a_source_is_never_flagged(source: str, jd: str) -> None:
    """P-SG-12, part 1: a proposal identical to its source has no term flag."""
    assert find_unsupported_terms(source, [source], extract_jd_terms(jd, [])) == []


@given(sentences, sentences, sentences, jds)
def test_p_sg_12_adding_a_source_never_adds_a_flag(
    proposed: str, source: str, extra: str, jd: str
) -> None:
    """P-SG-12, part 2: support is monotonic."""
    terms = extract_jd_terms(jd, [])
    before = set(find_unsupported_terms(proposed, [source], terms))
    after = set(find_unsupported_terms(proposed, [source, extra], terms))
    assert after <= before


@given(st.sampled_from(COMMON_TOOLS), st.sampled_from([str.lower, str.upper, str.title, str]))
def test_p_sg_14_a_listed_tool_in_any_case_without_a_source_is_flagged(
    tool: str, case: object
) -> None:
    """P-SG-14: whether or not the JD mentions it, in any case."""
    written = case(tool)  # type: ignore[operator]
    flags = find_unsupported_terms(f"Worked with {written} daily", ["Worked daily"], frozenset())
    assert flags == [f"unsupported_term:{tool}"]
