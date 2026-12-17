"""Cover letter paragraph checks (Unit 4; cover-letter business-rules.md sections 2 and 5).

`check_paragraph()` reuses Unit 3's three claim finders unchanged and adds the
three format flags. It deliberately does NOT call verify_suggestion(): that
function turns an empty or unknown source list into `invalid_source_ids`, which
decision 4 replaces with removing unknown IDs, and which would flag every
closing paragraph that, correctly, cites nothing (F2).

Pure functions: no LLM, no session.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from app.verification.numbers import find_unsupported_numbers
from app.verification.terms import find_unsupported_terms
from app.verification.verbs import find_verb_inflation

PLACEHOLDER: Final = "placeholder"
GREETING: Final = "greeting"
SIGN_OFF: Final = "sign_off"

#: Text in square, curly or angle brackets, 1 to 40 characters: "[Company Name]".
_PLACEHOLDER_RE: Final = re.compile(r"\[[^\[\]\n]{1,40}\]|\{[^{}\n]{1,40}\}|<[^<>\n]{1,40}>")

#: Starts like a greeting. `\b` keeps "Highly" and "Helloworld" out.
_GREETING_RE: Final = re.compile(
    r"^\s*(?:dear|to whom it may concern|hello|hi|greetings)\b", re.IGNORECASE
)

#: Ends with a sign-off word, optionally followed by a comma. A sentence that
#: merely ends in "respectfully." keeps its full stop and is not matched, and
#: "Thank you for your time." is a closing sentence, not a sign-off.
_SIGN_OFF_RE: Final = re.compile(
    r"(?:^|[\s.!?])(?:sincerely|best regards|kind regards|regards|best wishes|warm regards|"
    r"yours sincerely|yours truly|yours faithfully|respectfully)\s*,?\s*$",
    re.IGNORECASE,
)


def find_format_flags(text: str) -> list[str]:
    """placeholder:<text>, greeting and sign_off (FR-705, FR-707, D-3)."""
    flags: list[str] = []
    seen: set[str] = set()
    for match in _PLACEHOLDER_RE.finditer(text):
        if match.group(0) not in seen:
            seen.add(match.group(0))
            flags.append(f"{PLACEHOLDER}:{match.group(0)}")
    if _GREETING_RE.search(text):
        flags.append(GREETING)
    if _SIGN_OFF_RE.search(text):
        flags.append(SIGN_OFF)
    return flags


def check_paragraph(
    text: str,
    source_texts: list[str],
    jd_terms: frozenset[str],
    *,
    tool_sources: Sequence[str] = (),
) -> list[str]:
    """Every flag one paragraph earns (FR-707). An empty list means it passed.

    `source_texts` are the texts of the paragraph's remaining cited sources plus
    the typed company and role. With no source text at all (L6), any number, any
    verb above level 1 and any term is flagged, while a plain closing passes.

    `tool_sources` (L3a, 2026-12-17) are skills lines that code added for a
    tool the paragraph names. They support the TERM check only: a number or a
    verb on a skills line could belong to a different job.
    """
    return (
        find_unsupported_numbers(text, source_texts)
        + find_verb_inflation(text, source_texts)
        + find_unsupported_terms(text, [*source_texts, *tool_sources], jd_terms)
        + find_format_flags(text)
    )
