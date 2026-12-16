"""RequirementMatch evidence invariants (FR-222, FR-223).

Isolated from services/ per NFR-603 and property-tested per PBT-03. Pure
functions: no LLM calls, no session store access.
"""

from __future__ import annotations

from app.models import RequirementMatch


def evidence_invariant_holds(match: RequirementMatch) -> bool:
    """`found` implies non-empty evidence; `not_found` implies empty."""
    if match.status == "found":
        return bool(match.evidence_ids)
    if match.status == "not_found":
        return not match.evidence_ids
    return True


def find_invalid_evidence(matches: list[RequirementMatch], known_ids: set[str]) -> list[str]:
    """Return every evidence ID that does not resolve to a live item or fact.

    NFR-207, FR-423: this is a truthfulness control as much as a validation one -
    an evidence ID naming nothing is a citation the user cannot check.
    """
    return [
        evidence_id
        for match in matches
        for evidence_id in match.evidence_ids
        if evidence_id not in known_ids
    ]


def drop_unsupported_matches(
    matches: list[RequirementMatch], known_ids: set[str]
) -> list[RequirementMatch]:
    """Downgrade any match whose evidence does not resolve.

    Fails closed (NFR-304): an unresolvable citation becomes `not_found` with no
    evidence, never a `found` the user cannot verify.
    """
    cleaned: list[RequirementMatch] = []
    for match in matches:
        valid = [e for e in match.evidence_ids if e in known_ids]
        if valid == match.evidence_ids:
            cleaned.append(match)
        elif valid:
            cleaned.append(
                RequirementMatch(
                    requirement=match.requirement, status="needs_confirmation", evidence_ids=valid
                )
            )
        else:
            cleaned.append(
                RequirementMatch(requirement=match.requirement, status="not_found", evidence_ids=[])
            )
    return cleaned
