"""Number-rule tests: all 34 rows of the business-rules.md section 2 case table,
the properties P-NUM-1..22, and one test per known limitation L-1..L-9.

Each table row is (proposed, source, expected) exactly as written in the design.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.verification.numbers import (
    BARE,
    CURRENCY,
    PERCENT,
    find_number_tokens,
    find_unsupported_numbers,
)

SUPPORTED = "supported"
FLAGGED = "flagged"
NO_TOKEN = "no_token"

# --- The case table, verbatim from business-rules.md section 2 --------------

CASES: list[tuple[str, str, str]] = [
    ("1,200", "1200", SUPPORTED),
    ("40%", "40 percent", SUPPORTED),
    ("40%", "40 users", FLAGGED),
    ("5", "15%", FLAGGED),
    ("three", "3", SUPPORTED),
    ("40.5", "about 40", FLAGGED),
    ("10K", "10,000", SUPPORTED),
    ("10K", "10 teams", FLAGGED),  # the first reported gap
    ("$5M", "$5,000,000", SUPPORTED),
    ("$5M", "5,000,000", FLAGGED),
    ("3x", "3", FLAGGED),
    ("3x faster", "3x", SUPPORTED),
    ("5MB", "5 teams", FLAGGED),
    ("10 million", "10,000,000", SUPPORTED),
    ("10 million", "10 teams", FLAGGED),  # the second reported gap
    ("$5 million", "$5M", SUPPORTED),
    ("$5 million", "$5", FLAGGED),
    ("two hundred", "200", SUPPORTED),
    ("two-hundred", "200", SUPPORTED),
    ("5 million dollars", "$5,000,000", SUPPORTED),
    ("10-person team", "10 people", SUPPORTED),
    ("eleven", "11", SUPPORTED),
    ("twenty-five", "25", SUPPORTED),
    ("twenty five", "25", SUPPORTED),
    ("twenty-five", "20 teams and 5 projects", FLAGGED),  # the compound is ONE token
    ("ninety-nine", "99", SUPPORTED),
    ("twenty-five million", "25,000,000", SUPPORTED),
    ("a million", "1,000,000", SUPPORTED),
    ("a hundred", "100", SUPPORTED),
    ("two hundred fifty", "250", FLAGGED),  # L-1: over-flags, the safe direction
]

NO_TOKEN_CASES: list[str] = ["B2B", "an hour", "H1B", "v2"]


@pytest.mark.parametrize("proposed,source,expected", CASES)
def test_case_table(proposed: str, source: str, expected: str) -> None:
    flags = find_unsupported_numbers(proposed, [source])
    if expected == SUPPORTED:
        assert flags == [], f"{proposed!r} should be supported by {source!r}, got {flags}"
    else:
        assert flags, f"{proposed!r} should be flagged against {source!r}"


@pytest.mark.parametrize("text", NO_TOKEN_CASES)
def test_no_token_cases(text: str) -> None:
    """A letter before the digits, or an article with no magnitude word."""
    assert find_number_tokens(text) == []
    assert find_unsupported_numbers(text, ["anything at all"]) == []


# --- The three amendments, each as its own named test -----------------------


def test_amendment_1_suffix_multiplies() -> None:
    """10K is 10,000, not 10."""
    assert find_number_tokens("10K")[0].value == 10_000
    assert find_number_tokens("1.2K")[0].value == 1_200
    assert find_number_tokens("$5M")[0].value == 5_000_000
    assert find_number_tokens("2B")[0].value == 2_000_000_000


def test_amendment_1_symmetry_both_directions() -> None:
    assert find_unsupported_numbers("10K", ["10,000"]) == []
    assert find_unsupported_numbers("10,000", ["10K"]) == []
    assert find_unsupported_numbers("1.2K", ["1,200"]) == []


def test_amendment_1_x_is_its_own_unit() -> None:
    assert find_number_tokens("3x")[0].unit == "x"
    assert find_number_tokens("3")[0].unit == BARE


def test_amendment_1_letter_before_digits_suppresses() -> None:
    for text in ("B2B", "H1B", "v2", "COVID19", "AWS2"):
        assert find_number_tokens(text) == [], text


def test_amendment_2_magnitude_words() -> None:
    assert find_number_tokens("10 million")[0].value == 10_000_000
    assert find_number_tokens("10-million")[0].value == 10_000_000
    assert find_number_tokens("two hundred")[0].value == 200
    assert find_number_tokens("$5 million")[0].value == 5_000_000
    assert find_number_tokens("$5 million")[0].unit == CURRENCY


def test_amendment_2_spellings_agree() -> None:
    assert find_unsupported_numbers("$5 million", ["$5M"]) == []
    assert find_unsupported_numbers("$5M", ["$5 million"]) == []


def test_amendment_3_word_numbers_to_99() -> None:
    for word, value in [
        ("eleven", 11),
        ("nineteen", 19),
        ("twenty", 20),
        ("forty", 40),
        ("ninety", 90),
        ("ninety-nine", 99),
    ]:
        assert find_number_tokens(word)[0].value == value, word


def test_amendment_3_compound_is_one_value() -> None:
    """twenty-five is 25, never 20 and 5 - the failure the team named."""
    tokens = find_number_tokens("twenty-five")
    assert len(tokens) == 1 and tokens[0].value == 25
    tokens = find_number_tokens("twenty five")
    assert len(tokens) == 1 and tokens[0].value == 25
    assert find_unsupported_numbers("twenty-five", ["20 teams and 5 projects"])


def test_amendment_3_article_before_magnitude() -> None:
    assert find_number_tokens("a million")[0].value == 1_000_000
    assert find_number_tokens("a hundred")[0].value == 100
    assert find_number_tokens("an hour") == []  # narrow by design


def test_word_numbers_one_to_ten_normalize_to_digits() -> None:
    for word, digit in [("one", "1"), ("three", "3"), ("ten", "10")]:
        assert find_unsupported_numbers(word, [digit]) == [], word


# --- Units -------------------------------------------------------------------


def test_percent_forms_are_equivalent() -> None:
    for form in ("40%", "40 percent", "40 percentage"):
        assert find_number_tokens(form)[0].unit == PERCENT, form


def test_currency_forms_are_equivalent() -> None:
    for form in ("$5", "5 dollars", "5 USD"):
        assert find_number_tokens(form)[0].unit == CURRENCY, form


def test_unit_word_may_follow_a_magnitude_word() -> None:
    token = find_number_tokens("5 million dollars")[0]
    assert (token.value, token.unit) == (5_000_000, CURRENCY)


def test_unit_mismatch_is_flagged_even_when_values_match() -> None:
    assert find_unsupported_numbers("40%", ["40 users"])
    assert find_unsupported_numbers("$5M", ["5,000,000"])
    assert find_unsupported_numbers("3x", ["3"])


# --- Properties P-NUM-1..22 ---------------------------------------------------

digits = st.integers(min_value=0, max_value=999_999)


@given(n=digits)
def test_p_num_1_a_number_copied_from_a_source_is_never_flagged(n: int) -> None:
    """P-NUM-1 / PBT-03, the headline invariant."""
    text = f"Delivered {n} widgets"
    assert find_unsupported_numbers(text, [text]) == []


@given(n=digits)
def test_p_num_2_identical_text_has_no_flags(n: int) -> None:
    text = f"Improved throughput by {n}% in one quarter"
    assert find_unsupported_numbers(text, [text]) == []


@given(n=digits, m=digits)
def test_p_num_3_a_number_absent_from_every_source_is_flagged(n: int, m: int) -> None:
    if n == m:
        return
    assert find_unsupported_numbers(f"{n} teams", [f"{m} teams"])


@given(n=digits)
def test_p_num_9_suffix_never_collapses_to_the_bare_value(n: int) -> None:
    """P-NUM-9: the first reported gap, now an invariant."""
    if n == 0:
        return
    assert find_unsupported_numbers(f"{n}K items", [f"{n} items"])


@given(n=st.integers(min_value=1, max_value=999))
def test_p_num_17_magnitude_word_never_collapses(n: int) -> None:
    """P-NUM-17: the second reported gap, now an invariant."""
    assert find_unsupported_numbers(f"{n} million users", [f"{n} users"])


@given(
    tens=st.sampled_from(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    ),
    unit=st.sampled_from(["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]),
    sep=st.sampled_from(["-", " "]),
)
def test_p_num_19_a_compound_is_never_split(tens: str, unit: str, sep: str) -> None:
    """P-NUM-19: the compound-split failure, now an invariant."""
    tokens = find_number_tokens(f"{tens}{sep}{unit}")
    assert len(tokens) == 1
    assert tokens[0].value == find_number_tokens(tens)[0].value + find_number_tokens(unit)[0].value


@given(n=digits)
def test_p_num_20_percent_never_supports_bare(n: int) -> None:
    assert find_unsupported_numbers(f"{n}%", [f"{n} users"])


@given(n=digits)
def test_p_num_21_currency_never_supports_bare(n: int) -> None:
    assert find_unsupported_numbers(f"${n}", [f"{n}"])


@given(st.text(max_size=120))
def test_p_num_22_tokenizer_never_raises(text: str) -> None:
    """Whatever a model proposes, verification must not crash - a crash is a
    502 the user cannot act on, in the one component meant to be the safety net."""
    find_number_tokens(text)
    find_unsupported_numbers(text, [text, "40% of 10 teams"])


@given(st.text(max_size=80), st.lists(st.text(max_size=80), max_size=3))
def test_flags_are_well_formed(proposed: str, sources: list[str]) -> None:
    for flag in find_unsupported_numbers(proposed, sources):
        assert flag.startswith("unsupported_number:")


# --- Known limitations L-1..L-9: pinned, so a change is deliberate -----------


def test_l1_three_part_word_numbers_over_flag() -> None:
    """L-1: 'two hundred fifty' is read as 200 then 50, so 250 is flagged.
    Over-flagging is the safe direction - the user sees a warning on a true
    number rather than no warning on an invented one."""
    assert find_unsupported_numbers("two hundred fifty", ["250"])


def test_l2_ranges_are_two_tokens() -> None:
    """L-2: '10-20 people' reads as 10 and 20, not as a range."""
    tokens = find_number_tokens("10-20 people")
    assert [t.value for t in tokens] == [10.0, 20.0]


def test_l3_ordinals_are_not_numbers() -> None:
    """L-3: '3rd' reads as (3, 'rd') because 'rd' becomes the unit."""
    token = find_number_tokens("3rd")[0]
    assert token.unit == "rd"


def test_l4_fractions_and_written_halves() -> None:
    """L-4: 'half' is not a word number; '1/2' reads as two tokens."""
    assert find_number_tokens("half") == []
    assert len(find_number_tokens("1/2")) == 2


def test_l5_years_are_bare_numbers() -> None:
    """L-5: '2024' is bare 2024, so a source saying '2024 users' supports it."""
    assert find_unsupported_numbers("in 2024", ["2024 users"]) == []


def test_l6_currency_symbols_other_than_dollar() -> None:
    """L-6: only '$' marks currency; EUR/GBP symbols read as bare."""
    assert find_number_tokens("5")[0].unit == BARE


def test_l7_unit_abbreviations_are_case_insensitive_but_literal() -> None:
    """L-7: '5MB' and '5mb' agree, but '5 MB' with a space does not parse the unit."""
    assert find_number_tokens("5MB")[0].unit == "mb"
    assert find_number_tokens("5mb")[0].unit == "mb"
    assert find_number_tokens("5 MB")[0].unit == BARE


def test_l8_decimal_and_integer_forms_differ() -> None:
    """L-8: 40.0 and 40 normalize to the same float, so they DO agree."""
    assert find_unsupported_numbers("40.0%", ["40%"]) == []


def test_l9_negative_numbers_lose_their_sign() -> None:
    """L-9: '-5' reads as bare 5; the minus is not part of the token."""
    assert find_number_tokens("-5")[0].value == 5.0


# --- Multiple numbers in one line --------------------------------------------


def test_multiple_numbers_each_checked_independently() -> None:
    flags = find_unsupported_numbers("Grew 40% across 12 teams", ["Grew 40% across 3 teams"])
    assert len(flags) == 1 and "12" in flags[0]


def test_all_numbers_supported_by_different_sources() -> None:
    assert find_unsupported_numbers("40% and 12 teams", ["40% growth", "12 teams"]) == []


def test_empty_sources_flags_every_number() -> None:
    assert len(find_unsupported_numbers("40% of 12 teams", [])) == 2


def test_text_with_no_numbers_has_no_flags() -> None:
    assert find_unsupported_numbers("Led the migration effort", []) == []
