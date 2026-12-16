"""Shared fixtures for the Unit 3 service tests: two jobs, a skills line, one fact."""

from __future__ import annotations

from datetime import UTC, datetime

from app.llm.fake import FakeLLMClient
from app.models import (
    ConfirmedFact,
    ProposedRewrite,
    ProposedRewrites,
    RequirementMatch,
    ResumeItem,
)
from app.store import SessionState


def item(item_id: str, entry: str | None, kind: str, section: str, text: str) -> ResumeItem:
    return ResumeItem(id=item_id, entry_id=entry, kind=kind, section=section, text=text)  # type: ignore[arg-type]


ITEMS = [
    item("exp1.h", "exp1", "heading", "experience", "Data Intern, Finger Lakes Co"),
    item("exp1.b1", "exp1", "bullet", "experience", "Built dashboards for 40% of regional offices"),
    item("exp1.b2", "exp1", "bullet", "experience", "Helped clean survey data"),
    item("exp2.h", "exp2", "heading", "experience", "Tutor, Campus Center"),
    item("exp2.b1", "exp2", "bullet", "experience", "Tutored students in statistics"),
    item("sk1", None, "bullet", "skills", "Python, SQL, Tableau"),
]
MATCHES = [
    RequirementMatch(requirement="Python", status="found", evidence_ids=["sk1"]),
    RequirementMatch(requirement="Dashboards", status="found", evidence_ids=["exp1.b1"]),
    RequirementMatch(requirement="AWS", status="not_found", evidence_ids=[]),
]
FACT = ConfirmedFact(
    id="fact1", question="Have you presented?", answer="I presented to the director"
)
JD = "We use AWS and Tableau. Experience with Docker preferred."
REQUIREMENTS = ["Python", "Dashboards", "AWS"]


def session(*, matched: bool = True) -> SessionState:
    s = SessionState(session_id="s1", last_touched=datetime.now(UTC))
    s.resume_items = list(ITEMS)
    s.matches = list(MATCHES)
    s.facts = [FACT]
    s.jd_text = JD
    s.requirements = list(REQUIREMENTS)
    if matched:
        s.mark_generated("matches")
    return s


def rewrite(
    bullet_id: str, text: str, sources: list[str] | None = None, reason: str = "clearer"
) -> ProposedRewrite:
    return ProposedRewrite(
        bullet_id=bullet_id, proposed_text=text, source_ids=sources or [], reason=reason
    )


def llm_returning(*rewrites: ProposedRewrite) -> FakeLLMClient:
    llm = FakeLLMClient()
    llm.register(ProposedRewrites, ProposedRewrites(rewrites=list(rewrites)))
    return llm
