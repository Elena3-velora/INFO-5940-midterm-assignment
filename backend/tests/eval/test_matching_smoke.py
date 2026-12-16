"""Three real end-to-end runs of Unit 2's three flows (Step 17, the team's ask).

Excluded from the default run by `addopts = "-m 'not eval'"`. To run it:

    uv run pytest -m eval -s -k matching

Needs a working key in backend/.env, which app/config.py reads through
python-dotenv. Nothing here prints the key, any part of it, its length, or any
Settings instance -- output is timings, counts, requirement text and question
text only.

Each run is extraction -> matching -> questions on `SAMPLE_JD` and
`SAMPLE_RESUME`, both entirely fictional. The resume is parsed ONCE, outside the
loop: parsing is Unit 5's flow and re-running it three times would spend three
more calls measuring something this test is not about. The three runs then share
one set of resume items, which is also the honest comparison -- the only thing
varying between runs is the model's non-determinism on Unit 2's own calls.

HONEST SCOPE LIMIT: one JD/resume pair run three times is a smoke check, NOT
NFR-505. NFR-505 wants 8-10 pairs reviewed by hand, and that remains unmet; it
belongs to Build and Test. This test must not be recorded as satisfying it.
"""

from __future__ import annotations

import time
from typing import NamedTuple

import pytest

from app.llm.client import LLMClient
from app.llm.prompts.matching import default_question, status_counts
from app.services.follow_up import gaps_for, generate_follow_up_questions
from app.services.matching import (
    MAX_REQUIREMENT_CHARS,
    MAX_REQUIREMENTS,
    extract_requirements,
    run_matching,
    set_jd,
)
from app.services.resume import normalise_newlines, parse_resume
from app.services.shared import extract_contact_block
from app.store import SessionStore
from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume import SAMPLE_RESUME

pytestmark = pytest.mark.eval

RUNS = 3


class RunSummary(NamedTuple):
    """One run's numbers, kept typed so the summary table needs no casts."""

    run: int
    extract_ms: int
    match_ms: int
    questions_ms: int
    requirements: int
    counts: dict[str, int]
    questions: int
    defaulted: int
    dropped: int


def dropped_evidence(caplog: pytest.LogCaptureFixture) -> int:
    """M3's drop count for the most recent match, read back out of the log.

    `run_matching()` returns the matches alone, and widening its return type so a
    test can see one number would be the test shaping the API. The count is
    already logged under NFR-103 as a count, so reading it from there is honest
    and costs the production code nothing.
    """
    lines = [m for m in caplog.messages if "event=matching_completed" in m]
    assert lines, "matching_completed was not logged"
    field = next(p for p in lines[-1].split() if p.startswith("dropped_evidence="))
    return int(field.removeprefix("dropped_evidence="))


async def test_three_real_runs_of_extraction_matching_and_questions(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO", logger="storywell")
    llm = LLMClient()
    store = SessionStore()

    # --- Unit 5's flow once, to get real resume items to match against ---
    base = store.create()
    _, remaining = extract_contact_block(normalise_newlines(SAMPLE_RESUME))
    items, grouping_failed = await parse_resume(base, remaining, llm=llm)
    assert not grouping_failed, (
        "the resume did not parse, so the matching runs below would be measuring "
        "the FR-120 fallback -- check the key in backend/.env"
    )
    print(f"\n  resume parsed once: {len(items)} items, grouping_failed={grouping_failed}")

    summaries: list[RunSummary] = []

    for run in range(1, RUNS + 1):
        session = store.create()
        session.resume_items = list(items)

        started = time.monotonic()
        requirements = await extract_requirements(llm, SAMPLE_JD)
        extract_ms = round((time.monotonic() - started) * 1000)
        set_jd(session, SAMPLE_JD, requirements)

        started = time.monotonic()
        matches = await run_matching(session, llm=llm)
        match_ms = round((time.monotonic() - started) * 1000)
        dropped = dropped_evidence(caplog)

        gaps = gaps_for(session)
        started = time.monotonic()
        questions = await generate_follow_up_questions(session, llm=llm)
        questions_ms = round((time.monotonic() - started) * 1000)

        counts = status_counts(matches)
        # Q5's exact text, from the one place that defines it.
        defaulted = sum(1 for q in questions if q.question == default_question(q.requirement))

        print(f"\n  === run {run} of {RUNS} ===")
        print(
            f"  extract {extract_ms} ms | match {match_ms} ms | questions {questions_ms} ms"
            f" | total {extract_ms + match_ms + questions_ms} ms"
        )
        print(f"  requirements: {len(requirements)}")
        print(
            f"  statuses: found={counts.get('found', 0)}"
            f" needs_confirmation={counts.get('needs_confirmation', 0)}"
            f" not_found={counts.get('not_found', 0)}"
        )
        print(f"  gaps: {len(gaps)}  questions: {len(questions)}  defaulted by Q5: {defaulted}")
        print(f"  dropped_evidence (M3): {dropped}")
        for match in matches:
            print(f"    [{match.status:18}] {match.requirement[:62]}")
            for evidence_id in match.evidence_ids:
                text = next((i.text for i in items if i.id == evidence_id), "")
                print(f"         <- {evidence_id:10} {text[:56]}")
        for question in questions:
            print(f"    Q {question.requirement[:30]:32} {question.question[:60]}")

        # ---------------- Invariants, on genuine model output ----------------

        # MI-1 / M5: every requirement appears exactly once, whatever came back.
        assert [m.requirement for m in matches] == requirements

        # MI-2 and MI-3: found has evidence, not_found has none.
        for match in matches:
            if match.status == "found":
                assert match.evidence_ids, f"found with no evidence: {match.requirement!r}"
            if match.status == "not_found":
                assert not match.evidence_ids, f"not_found with evidence: {match.requirement!r}"

        # MI-4: every surviving evidence ID resolves to a real item.
        known = {item.id for item in items}
        for match in matches:
            assert set(match.evidence_ids) <= known

        # MI-10 and MI-5: a question for every gap, none for a found requirement.
        assert len(questions) == len(gaps)
        assert {q.requirement for q in questions} == {text for _, text in gaps}
        found = {m.requirement for m in matches if m.status == "found"}
        assert not ({q.requirement for q in questions} & found)

        # FR-210 caps, on real output.
        assert len(requirements) <= MAX_REQUIREMENTS
        assert all(len(r) <= MAX_REQUIREMENT_CHARS for r in requirements)

        # THE ASSERTION THAT MAKES THIS TEST ABLE TO FAIL. Every check above is
        # satisfied by a model that marks all 6 requirements `found` and asks
        # nothing: no gaps means no questions means MI-10 and MI-5 hold
        # vacuously. The JD deliberately asks for AWS and Docker, neither of
        # which appears anywhere in the resume, so a run with no gap is a real
        # failure of the flow -- not a resume that happens to cover everything.
        # Without this line the test would report success on exactly the case it
        # exists to detect, which is the trap the Unit 5 eval hit on a 401.
        assert gaps, (
            "no gap found, though the JD asks for AWS and Docker and the resume "
            "mentions neither -- matching is over-reporting `found`"
        )
        assert questions, "there are gaps but no question was generated (MI-10)"

        summaries.append(
            RunSummary(
                run=run,
                extract_ms=extract_ms,
                match_ms=match_ms,
                questions_ms=questions_ms,
                requirements=len(requirements),
                counts=counts,
                questions=len(questions),
                defaulted=defaulted,
                dropped=dropped,
            )
        )

        # NFR-404: 120 s server-side per call.
        assert max(extract_ms, match_ms, questions_ms) < 120_000

    print("\n  === summary ===")
    for s in summaries:
        print(
            f"  run {s.run}: {s.requirements} reqs | "
            f"f={s.counts.get('found', 0)} "
            f"n={s.counts.get('needs_confirmation', 0)} "
            f"x={s.counts.get('not_found', 0)} | "
            f"{s.questions} questions ({s.defaulted} defaulted) | "
            f"dropped={s.dropped} | "
            f"{s.extract_ms}+{s.match_ms}+{s.questions_ms} ms"
        )
