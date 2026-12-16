"""Deterministic truthfulness checks, isolated from services/ per NFR-603.

Pure functions only: no LLM calls, no session store access.
"""

from app.verification.matching import (
    drop_unsupported_matches,
    evidence_invariant_holds,
    find_invalid_evidence,
    verify_match_evidence,
)
from app.verification.numbers import NumberToken, find_number_tokens, find_unsupported_numbers
from app.verification.suggestions import INVALID_SOURCE_IDS, verify_suggestion
from app.verification.verbs import VERB_LEVEL, find_verb_inflation, max_level

__all__ = [
    "INVALID_SOURCE_IDS",
    "VERB_LEVEL",
    "NumberToken",
    "drop_unsupported_matches",
    "evidence_invariant_holds",
    "find_invalid_evidence",
    "find_number_tokens",
    "find_unsupported_numbers",
    "find_verb_inflation",
    "max_level",
    "verify_match_evidence",
    "verify_suggestion",
]
