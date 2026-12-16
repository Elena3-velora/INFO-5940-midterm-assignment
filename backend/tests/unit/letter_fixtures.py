"""Shared fixtures for the Unit 4 service tests.

Reuses Unit 3's two-job resume. One suggestion is ACCEPTED, so the final resume
content differs from the original and a test can see which text the letter used.
"""

from __future__ import annotations

from app.llm.fake import FakeLLMClient
from app.models import ProposedLetter, ProposedParagraph, Suggestion
from app.store import SessionState
from tests.unit.suggestion_fixtures import session as suggestion_session

#: exp1.b2's original is "Helped clean survey data"; the accepted rewrite adds
#: nothing new, so it is the final text the letter must see.
ACCEPTED_TEXT = "Helped clean and merge survey data"

OPENING = "I am applying for this role because my data work fits what your team needs."
EVIDENCE = "I built dashboards for 40% of regional offices and helped clean survey data."
SKILLS = "I work in Python, SQL and Tableau every week."
CLOSING = "I would welcome the chance to talk about how I could help your team."


def session(*, suggestions: bool = True) -> SessionState:
    s = suggestion_session()
    if suggestions:
        s.suggestions = [
            Suggestion(
                id="sug1",
                original_id="exp1.b2",
                original_text="Helped clean survey data",
                proposed_text=ACCEPTED_TEXT,
                source_ids=["exp1.b2"],
                rationale="r",
                group="wording",
                status="accepted",
            ),  # fmt: skip
        ]
        s.mark_generated("suggestions")
    s.contact = s.contact.model_copy(update={"name": "Jordan Alvarez"})
    return s


def para(text: str, *sources: str) -> ProposedParagraph:
    return ProposedParagraph(text=text, source_ids=list(sources))


def good_letter() -> ProposedLetter:
    return ProposedLetter(
        paragraphs=[
            para(OPENING),
            para(EVIDENCE, "exp1.b1", "exp1.b2"),
            para(SKILLS, "sk1"),
            para(CLOSING),
        ]
    )


def llm_returning(letter: ProposedLetter) -> FakeLLMClient:
    llm = FakeLLMClient()
    llm.register(ProposedLetter, letter)
    return llm
