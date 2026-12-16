"""The verification gate (business-rules.md section 1, FR-420).

PR-1 in one function: the LLM proposes, deterministic code verifies. Nothing
reaches the UI without passing through here.
"""

from __future__ import annotations

from app.verification.numbers import find_unsupported_numbers
from app.verification.terms import find_unsupported_terms
from app.verification.verbs import find_verb_inflation

INVALID_SOURCE_IDS = "invalid_source_ids"


def verify_suggestion(
    proposed: str, source_ids: list[str], known: dict[str, str], *, jd_terms: frozenset[str]
) -> list[str]:
    """Return every flag a suggestion earns. An empty list means it passed.

    `known` maps ID to text for every live ResumeItem (headings included) and
    every ConfirmedFact. Headings are in `known` because a bullet rewrite may
    legitimately cite its own entry's job title as the source of a seniority
    claim - citable but never rewritable (FR-410 as amended).

    Note on flag prefixes: find_unsupported_numbers() and find_verb_inflation()
    each return fully-formed flags. business-rules.md's snippet shows the prefix
    being added here, which would double it; the output is the same either way,
    and keeping the prefix with the rule that knows the surface form means the
    caller cannot get it wrong.

    `jd_terms` (FR-424, Unit 3) is keyword-only and REQUIRED: with a default of
    frozenset() a caller that forgot it would skip the JD half of the term
    check, and no test of that caller would notice. COMMON_TOOLS is checked
    even when it is empty.
    """
    # FR-423 short-circuit: with no resolvable source there is nothing to check
    # numbers or verbs against, and a flag list claiming otherwise would mislead.
    if not source_ids or any(sid not in known for sid in source_ids):
        return [INVALID_SOURCE_IDS]

    sources = [known[sid] for sid in source_ids]
    return (
        find_unsupported_numbers(proposed, sources)
        + find_verb_inflation(proposed, sources)
        + find_unsupported_terms(proposed, sources, jd_terms)
    )
