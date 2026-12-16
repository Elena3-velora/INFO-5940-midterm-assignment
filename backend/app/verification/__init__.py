"""Deterministic truthfulness checks, isolated from services/ per NFR-603.

Pure functions only: no LLM calls, no session store access.
"""

from app.verification.letter import check_paragraph, find_format_flags
from app.verification.matching import (
    evidence_invariant_holds,
    find_invalid_evidence,
    verify_match_evidence,
)
from app.verification.numbers import NumberToken, find_number_tokens, find_unsupported_numbers
from app.verification.suggestions import INVALID_SOURCE_IDS, verify_suggestion
from app.verification.terms import (
    COMMON_TOOLS,
    UNSUPPORTED_TERM,
    extract_jd_terms,
    find_unsupported_terms,
)
from app.verification.verbs import VERB_LEVEL, find_verb_inflation, max_level

__all__ = [
    "COMMON_TOOLS",
    "INVALID_SOURCE_IDS",
    "UNSUPPORTED_TERM",
    "VERB_LEVEL",
    "NumberToken",
    "check_paragraph",
    "find_format_flags",
    "evidence_invariant_holds",
    "extract_jd_terms",
    "find_invalid_evidence",
    "find_number_tokens",
    "find_unsupported_numbers",
    "find_unsupported_terms",
    "find_verb_inflation",
    "max_level",
    "verify_match_evidence",
    "verify_suggestion",
]
