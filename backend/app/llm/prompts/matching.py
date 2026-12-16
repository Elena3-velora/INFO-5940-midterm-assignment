"""Prompts for the matching slice (Unit 2 — JD & Matching).

Three prompts, one per flow. Every untrusted input goes through
wrap_untrusted() (NFR-206) -- including the requirement list, which is
job-description text that made a round trip through the model and the user and
is no more trustworthy coming back than it was going out (correction 7).

No prompt here is ever given contact details: there is no tag for them
(NFR-106), and the resume text these prompts receive has already had the contact
block removed by Unit 5's pipeline.
"""

from __future__ import annotations

from app.llm.prompts import wrap_untrusted
from app.models.matching import ConfirmedFact, RequirementMatch
from app.models.resume import ResumeItem

# --- Flow 1: extract requirements (FR-210) ------------------------------------

EXTRACT_SYSTEM = """\
You extract the requirements from a job description.

Return a list of discrete requirements: the things the job asks a candidate to
have. One requirement per entry. Keep each one short and self-contained, as it
will be shown to the candidate as a single checklist row.

ORDER MATTERS. Return the MOST EMPHASISED requirement first and the least
emphasised last. A requirement is emphasised when the posting repeats it, calls
it required or essential, puts it first, or spends more words on it. This order
decides which gaps the candidate is asked about first, so it is not cosmetic.

Return AT MOST 20. If the posting lists more, return the 20 most emphasised.

Do not invent requirements the posting does not state. Do not include company
description, benefits, salary, equal-opportunity text, or how to apply.
"""


def extract_prompt(jd_text: str) -> str:
    return "Extract the requirements from this job description.\n\n" + wrap_untrusted(
        "job_description", jd_text
    )


# --- Flow 2: match (FR-220 to FR-224) -----------------------------------------

MATCH_SYSTEM = """\
You check a candidate's resume against a list of job requirements.

For EVERY requirement you are given, return one entry with:
  - requirement_number: the number shown beside the requirement. Use that number
    and nothing else. Never rewrite the requirement text.
  - status: one of
      found              the resume clearly evidences this
      needs_confirmation the resume partly evidences it, or the depth is unclear
      not_found          the resume does not evidence it
  - evidence_ids: the IDs of the resume lines that support your status.

EVIDENCE RULES, which are checked:
  - `found` MUST have at least one evidence ID. If you cannot cite a line, the
    status is `needs_confirmation`, not `found`.
  - `not_found` MUST have no evidence IDs.
  - `needs_confirmation` may have some, or none.
  - Only use IDs from the list given. Never invent an ID.

A heading is citable: a degree or job title is often the only evidence a
requirement has. A confirmed fact is citable too -- it is something the
candidate has already told us in their own words.

Return an entry for every requirement number, including the ones with no
evidence. Do not leave any out.
"""


def _item_lines(items: list[ResumeItem]) -> str:
    return "\n".join(f"{item.id}: {item.text}" for item in items)


def _fact_lines(facts: list[ConfirmedFact]) -> str:
    return "\n".join(f"{fact.id}: {fact.question} -> {fact.answer}" for fact in facts)


def numbered_requirements(requirements: list[str]) -> str:
    """1-based, matching `requirement_number` in the schema."""
    return "\n".join(f"{n}: {text}" for n, text in enumerate(requirements, start=1))


def match_prompt(
    *,
    items: list[ResumeItem],
    facts: list[ConfirmedFact],
    requirements: list[str],
    jd_text: str,
) -> str:
    parts = [
        "Check this resume against the requirements.\n",
        wrap_untrusted("resume", _item_lines(items)),
        wrap_untrusted("requirements", numbered_requirements(requirements)),
    ]
    if facts:
        parts.append(wrap_untrusted("confirmed_facts", _fact_lines(facts)))
    # The JD is context for judging what a requirement means, not the source of
    # the requirement list -- the user's edited list is authoritative (FR-211).
    parts.append(wrap_untrusted("job_description", jd_text))
    return "\n\n".join(parts)


# --- Flow 3: generate questions (FR-301) --------------------------------------

QUESTIONS_SYSTEM = """\
You write one short follow-up question for each requirement you are given.

Each requirement is one the candidate's resume does NOT clearly evidence. The
question asks whether they have that experience, and invites a specific answer
in their own words.

Rules:
  - One question per requirement_number. Use the number, never the text.
  - Ask about the requirement, not about the resume.
  - One sentence. No preamble, no encouragement, no multiple questions in one.
  - Never assume they have the experience. "Have you used X?" is right;
    "How long have you used X?" assumes they have.
  - Do not suggest an answer, and do not hint at what a good answer would be.
"""


def questions_prompt(gaps: list[tuple[int, str]]) -> str:
    """`gaps` is (requirement_number, requirement_text), in requirement order.

    Neither the resume nor the facts are sent: every requirement here is one the
    resume does not evidence, so the resume adds nothing the model can use. Less
    input is cheaper and a smaller NFR-206 surface.
    """
    listing = "\n".join(f"{number}: {text}" for number, text in gaps)
    return "Write one follow-up question for each of these requirements.\n\n" + wrap_untrusted(
        "requirements", listing
    )


def default_question(requirement: str) -> str:
    """Q5's fallback, written by code when the model gave a gap no question.

    Deliberately flat. A model that produced nothing for a gap has shown it has
    nothing useful to say about it, and a fallback that SOUNDED specific would be
    code putting words in the user's mouth -- which is what PR-1 exists to
    prevent. Asked plainly, the user can still answer it.
    """
    return f"Do you have experience with this: {requirement}?"


def status_counts(matches: list[RequirementMatch]) -> dict[str, int]:
    """Counts for the log line (NFR-103). Numbers only, never content."""
    return {
        "found": sum(1 for m in matches if m.status == "found"),
        "needs_confirmation": sum(1 for m in matches if m.status == "needs_confirmation"),
        "not_found": sum(1 for m in matches if m.status == "not_found"),
    }
