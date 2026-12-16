"""The number tokenizer (business-rules.md section 2, Question 5 = D).

A number in a proposed rewrite is SUPPORTED only if some cited source contains a
numeric token with the same value AND the same unit. Anything else is flagged.

The rule was amended three times on 2026-12-16, each time because the team read
the written rule and found a gap - never because a test failed. All three gaps
failed in the same unsafe direction: an invented magnitude passed verification
clean. The three parts are, in order:

  1. K/M/B multiply          - "10K" is 10,000, so "10 teams" no longer supports it
  2. Magnitude words         - "10 million" likewise, and "$5 million" == "$5M"
  3. Word numbers 1-99       - "twenty-five" is ONE value, 25, never 20 and 5

Nine residual limitations are documented at the end of section 2 of
business-rules.md; each has a test pinning current behaviour, so changing one is
a decision rather than a surprise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

#: Word numbers 1-99, as values.
_UNITS: Final[dict[str, int]] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
}
_TEENS: Final[dict[str, int]] = {
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
_TENS: Final[dict[str, int]] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

#: Magnitude words (step 4). A trailing "s" is permitted.
_MAGNITUDES: Final[dict[str, int]] = {
    "hundred": 100,
    "thousand": 1_000,
    "million": 1_000_000,
    "billion": 1_000_000_000,
}

#: Suffix multipliers (step 3). Exactly these three letters, case-insensitive.
_SUFFIX_MULTIPLIERS: Final[dict[str, int]] = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}

_PERCENT_WORDS: Final[frozenset[str]] = frozenset({"percent", "percentage", "percents"})
_CURRENCY_WORDS: Final[frozenset[str]] = frozenset({"dollar", "dollars", "usd"})

PERCENT = "percent"
CURRENCY = "currency"
BARE = "bare"

# Longest-match alternation: compounds must precede their parts, or "twenty-five"
# stops at "twenty" and becomes two tokens instead of one value.
_COMPOUND = "|".join(f"{tens}[- ]{unit}" for tens in _TENS for unit in _UNITS)
_WORD_NUMBER = "|".join(
    [
        _COMPOUND,
        *sorted(_TENS, key=len, reverse=True),
        *sorted(_TEENS, key=len, reverse=True),
        *sorted(_UNITS, key=len, reverse=True),
    ]
)
_MAGNITUDE_ALT = "|".join(sorted(_MAGNITUDES, key=len, reverse=True))

_TOKEN_RE: Final[re.Pattern[str]] = re.compile(
    r"""
    (?:
        (?P<digit>
            (?:\$[ ]?)?
            (?<![A-Za-z0-9.,])                 # a letter directly before the digits
                                               # suppresses the token: B2B, H1B, v2
            (?:
                \d{1,3}(?:,\d{3})+(?:\.\d+)?   # 1,200   1,000,000.5
              | \d+(?:\.\d+)?                 # 40   40.5
            )
        )
        (?P<suffix>[A-Za-z]*)                  # 10K  3x  5MB  (no space)
      | \b(?P<word>"""
    + _WORD_NUMBER
    + r""")\b
      | \b(?P<article>an?)(?=[- ](?:"""
    + _MAGNITUDE_ALT
    + r"""))
    )
    (?:[- ](?P<magnitude>"""
    + _MAGNITUDE_ALT
    + r""")s?\b)?
    # A negative lookahead rather than \b: "%" is not a word character, so \b
    # after it would require a word character to follow and "40%" at end of line
    # would not match.
    (?:[ ]?(?P<unit>%|percentages|percentage|percents|percent|dollars|dollar|usd)(?![a-z]))?
    """,
    re.VERBOSE | re.IGNORECASE,
)


@dataclass(frozen=True)
class NumberToken:
    """One numeric token: a value, a unit, and the text it came from."""

    value: float
    unit: str
    surface: str

    def key(self) -> tuple[float, str]:
        """What supportedness compares: same value AND same unit."""
        return (self.value, self.unit)


def _word_value(word: str) -> int | None:
    w = word.lower()
    if w in _UNITS:
        return _UNITS[w]
    if w in _TEENS:
        return _TEENS[w]
    if w in _TENS:
        return _TENS[w]
    # A compound: "<tens><sep><unit>" is ONE value (25, never 20 and 5).
    match = re.fullmatch(r"([a-z]+)[- ]([a-z]+)", w)
    if match and match.group(1) in _TENS and match.group(2) in _UNITS:
        return _TENS[match.group(1)] + _UNITS[match.group(2)]
    return None


def find_number_tokens(text: str) -> list[NumberToken]:
    """Tokenize every number in `text` into (value, unit) pairs."""
    tokens: list[NumberToken] = []
    for m in _TOKEN_RE.finditer(text):
        unit = BARE
        suffix = (m.group("suffix") or "").lower()
        multiplier = 1

        if m.group("digit"):
            raw = m.group("digit")
            is_currency = "$" in raw
            value = float(raw.replace("$", "").replace(",", "").strip())
            if is_currency:
                unit = CURRENCY
            # Step 3: classify the suffix.
            if suffix:
                if suffix in _SUFFIX_MULTIPLIERS:
                    multiplier = _SUFFIX_MULTIPLIERS[suffix]
                else:
                    # Any other adjacent letter run IS the unit: 3x, 5MB, 2TB.
                    unit = suffix
        elif m.group("word"):
            word_value = _word_value(m.group("word"))
            if word_value is None:  # pragma: no cover - the alternation guarantees a match
                continue
            value = float(word_value)
        elif m.group("article"):
            # "a"/"an" counts as 1 only before a magnitude word; the lookahead in
            # the pattern already guarantees one follows.
            value = 1.0
        else:  # pragma: no cover - one branch always matches
            continue

        # Step 4: a magnitude word. At most one multiplier per token, so a suffix
        # multiplier and a magnitude word are mutually exclusive.
        magnitude = m.group("magnitude")
        if magnitude and multiplier == 1 and suffix not in _SUFFIX_MULTIPLIERS:
            if suffix:
                # "5MB million" is not a thing; the suffix already took the unit.
                pass
            else:
                multiplier = _MAGNITUDES[magnitude.lower()]

        value *= multiplier

        # Step 5: a unit word, which may follow a magnitude word.
        unit_word = (m.group("unit") or "").lower()
        if unit_word:
            if unit_word == "%" or unit_word in _PERCENT_WORDS:
                unit = PERCENT
            elif unit_word in _CURRENCY_WORDS:
                unit = CURRENCY

        tokens.append(NumberToken(value=value, unit=unit, surface=m.group(0).strip()))
    return tokens


def find_unsupported_numbers(proposed: str, sources: list[str]) -> list[str]:
    """Flag every number in `proposed` that no source supports.

    Returns flags of the form "unsupported_number:<surface>", using the surface
    form as written in the proposal (step 8).
    """
    supported = {t.key() for s in sources for t in find_number_tokens(s)}
    flags: list[str] = []
    for token in find_number_tokens(proposed):
        if token.key() not in supported:
            flags.append(f"unsupported_number:{token.surface}")
    return flags
