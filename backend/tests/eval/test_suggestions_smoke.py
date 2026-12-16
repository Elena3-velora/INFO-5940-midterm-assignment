"""Three real runs of Unit 3's suggestion generation (Code Generation Step 10).

Excluded from the default run by `addopts = "-m 'not eval'"`. To run it:

    backend/.venv/bin/pytest -m eval -s -k suggestions

Needs a working key in backend/.env, read by app/config.py. Nothing here prints
the key, any part of it, its length, or any Settings instance -- output is
timings, counts, IDs, resume text from the fictional sample, and flags.

Two fictional resumes run against the same JD: `SAMPLE_RESUME`, and
`SAMPLE_RESUME_WEAK` with weaker student-style bullets (Unit 3 approval, change 5).
Each resume is parsed and matched ONCE. The first also gets one fixed made-up
confirmed fact, so FR-334 ("Uses your answer. Check that it belongs here.") can
show up. Generation then runs three times on that same session state, so the
only thing varying between runs is the model's non-determinism on Unit 3's call.

HONEST SCOPE LIMIT: two JD/resume pairs run three times each is a smoke check, NOT
NFR-505 (8-10 pairs reviewed by hand). That stays with Build and Test.
"""

from __future__ import annotations

import time
from typing import NamedTuple

import pytest

from app.llm.client import LLMClient
from app.models import ResumeItem, Suggestion
from app.services.matching import extract_requirements, run_matching, set_jd
from app.services.resume import normalise_newlines, parse_resume
from app.services.shared import create_confirmed_fact, extract_contact_block
from app.services.suggestions import generate_suggestions, same_text
from app.store import SessionStore
from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume import SAMPLE_RESUME
from tests.eval.sample_resume_weak import SAMPLE_RESUME_WEAK

pytestmark = pytest.mark.eval

RUNS = 3
TIME_LIMIT_MS = 120_000  # NFR-404

#: Made up, like the sample resume. It answers the AWS gap, so a rewrite that
#: uses it is the FR-334 case the team wants to see.
FACT_QUESTION = "Have you used AWS?"
FACT_ANSWER = (
    "For the Transit Delay Tracker I stored the raw arrival records in an AWS S3 "
    "bucket and loaded them from there."
)


class RunSummary(NamedTuple):
    run: int
    ms: int
    jd: int
    wording: int
    withheld: int
    flags: list[str]


def check_invariants(
    suggestions: list[Suggestion],
    items: list[ResumeItem],
    evidence: set[str],
    fact_ids: set[str],
) -> None:
    """SI-1 to SI-5 and SI-13, on genuine model output."""
    by_id = {item.id: item for item in items}
    originals = [s.original_id for s in suggestions]
    assert len(originals) == len(set(originals)), "SI-1: two suggestions for one bullet"
    for s in suggestions:
        item = by_id.get(s.original_id)
        assert item is not None and item.kind == "bullet", f"SI-2: {s.original_id}"
        assert s.original_id in s.source_ids, f"SI-3: {s.id}"
        assert not same_text(s.proposed_text, item.text), f"SI-4: {s.id} unchanged"
        assert (s.group == "jd") == (s.original_id in evidence), f"SI-5: {s.id}"
        if item.entry_id is not None:  # SI-13
            for source in s.source_ids:
                ok = source in fact_ids or (
                    source in by_id and by_id[source].entry_id == item.entry_id
                )
                assert ok, f"SI-13: {s.id} cites {source} from another entry"


#: (label, resume, add the AWS fact?). The fact belongs to the first resume's
#: transit project only; the weak resume runs without a fact (change 5).
RESUMES = [
    ("sample", SAMPLE_RESUME, True),
    ("weak", SAMPLE_RESUME_WEAK, False),
]


@pytest.mark.parametrize(
    ("label", "resume", "with_fact"), RESUMES, ids=[label for label, _, _ in RESUMES]
)
async def test_three_real_runs_of_suggestion_generation(
    label: str, resume: str, with_fact: bool
) -> None:
    llm = LLMClient()
    session = SessionStore().create()
    print(f"\n\n  ######## resume: {label} ########")

    _, remaining = extract_contact_block(normalise_newlines(resume))
    items, grouping_failed = await parse_resume(session, remaining, llm=llm)
    assert not grouping_failed, "the resume did not parse -- check the key in backend/.env"
    session.resume_items = list(items)
    requirements = await extract_requirements(llm, SAMPLE_JD)
    set_jd(session, SAMPLE_JD, requirements)
    matches = await run_matching(session, llm=llm)
    fact_ids: set[str] = set()
    if with_fact:
        fact = create_confirmed_fact(session, question=FACT_QUESTION, answer=FACT_ANSWER)
        fact_ids.add(fact.id)

    evidence = {i for m in matches for i in m.evidence_ids}
    bullets = [i for i in items if i.kind == "bullet"]
    print(
        f"\n  set up once: {len(items)} items ({len(bullets)} bullets), "
        f"{len(requirements)} requirements, facts: {sorted(fact_ids) or 'none'}"
    )
    for match in matches:
        print(f"    [{match.status}] {match.requirement} <- {', '.join(match.evidence_ids)}")

    summaries: list[RunSummary] = []
    for run in range(1, RUNS + 1):
        started = time.monotonic()
        batch = await generate_suggestions(llm, session)
        ms = round((time.monotonic() - started) * 1000)
        suggestions = batch.suggestions
        flags = [f"{s.original_id}: {flag}" for s in suggestions for flag in s.flags]
        summary = RunSummary(
            run=run,
            ms=ms,
            jd=sum(1 for s in suggestions if s.group == "jd"),
            wording=sum(1 for s in suggestions if s.group == "wording"),
            withheld=batch.withheld_count,
            flags=flags,
        )
        summaries.append(summary)

        print(f"\n  === run {run} of {RUNS} ===")
        print(
            f"  {ms} ms | {len(suggestions)} suggestions "
            f"(jd={summary.jd} wording={summary.wording}) | withheld={summary.withheld}"
        )
        for s in suggestions:
            sources = ", ".join(s.source_ids)
            print(f"    {s.original_id} ({s.group}) <- {sources}: {s.proposed_text}")
        for flag in flags:
            print(f"    FLAG {flag}")

        if run == 1:
            by_bullet = {s.original_id: s for s in suggestions}
            print("\n  --- run 1: every bullet, original -> rewrite ---")
            for item in bullets:
                print(f"\n  [{item.id}] ORIGINAL: {item.text}")
                s = by_bullet.get(item.id)
                if s is None:
                    print("           no suggestion")
                    continue
                print(f"           REWRITE ({s.group}): {s.proposed_text}")
                print(f"           sources: {', '.join(s.source_ids)}")
                print(f"           reason: {s.rationale}")
                for flag in s.flags:
                    print(f"           flag: {flag}")

        # THE ASSERTION THAT MAKES THIS TEST ABLE TO FAIL. Every invariant below
        # holds vacuously on an empty list, and an empty list is exactly what a
        # wrong key or a model that returns nothing would produce.
        assert suggestions, "no suggestion at all -- the call failed or returned nothing"
        check_invariants(suggestions, items, evidence, fact_ids)
        assert ms < TIME_LIMIT_MS, f"generation took {ms} ms, over NFR-404's 120 s"

    print("\n  === summary ===")
    print("  run |    ms | jd | wording | withheld | flags")
    for s in summaries:
        print(
            f"  {s.run:3} | {s.ms:5} | {s.jd:2} | {s.wording:7} | {s.withheld:8} | {len(s.flags)}"
        )
