"""What the three Unit 2 LLM calls are allowed to return.

A new file rather than an addition to `parsing.py`, which belongs to Unit 5 --
`unit-of-work.md` forbids two owners editing one file. Confirmed by the team.

THE DEFINING PROPERTY OF THIS MODULE: no model here has a requirement text field.
The LLM names a requirement by NUMBER and the text is read from
`session.requirements`, so the model cannot restate, paraphrase, shorten or
invent a requirement. The checklist always shows what the user approved at step
4. That absence is the enforcement mechanism, exactly as in Unit 5's
`ProposedItem`, and `tests/unit/test_jd_models.py` asserts the field sets so a
later edit cannot quietly add one.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.matching import MatchStatus


class ProposedRequirements(BaseModel):
    """Flow 1. Requirements in the order the model judged most-emphasised first.

    The order IS the design: FR-310 spends it on question order, so the most
    important gap is asked about first. Nothing re-sorts this list.
    """

    requirements: list[str]


class ProposedMatch(BaseModel):
    """Flow 2, one requirement.

    DELIBERATELY CARRIES NO VALIDATOR. It must be able to hold `found` with an
    empty `evidence_ids`, because that combination is precisely what M4 exists to
    see and normalise. Validating here would raise on exactly the input the checks
    are there to repair -- and `RequirementMatch`, which this becomes, does carry
    the FR-223 validator.
    """

    #: 1-based index into `session.requirements`. M1 range-checks it.
    requirement_number: int
    status: MatchStatus
    evidence_ids: list[str] = Field(default_factory=list)


class ProposedMatches(BaseModel):
    matches: list[ProposedMatch]


class ProposedQuestion(BaseModel):
    """Flow 3, one question. The number again, never the requirement text."""

    requirement_number: int
    question: str


class ProposedQuestions(BaseModel):
    questions: list[ProposedQuestion]
