"""Five real runs of Unit 4's cover letter (Step 9; five runs since the 2026-12-17 approval).

Excluded from the default run by `addopts = "-m 'not eval'"`. To run it:

    backend/.venv/bin/pytest -m eval -s -k cover_letter

Needs a working key in backend/.env. Nothing here prints the key or any
Settings instance -- output is timings, counts, IDs, flags and text from the
fictional sample resume.

`SAMPLE_RESUME_WEAK` and `SAMPLE_JD` are parsed, matched and given suggestions
ONCE; every unflagged suggestion is accepted, so the letter is written from
final text that differs from the original. The letter is then generated five
times on that state: runs 1 to 4 with a typed company and role, run 5 without
(D-12), to check on real output that the model never guesses them.

The team's target (2026-12-17) is at least 4 of 5 letters with no flags. It is
REPORTED, not asserted: a flag is the checks working, and a flaky assertion on
model output would teach people to ignore this test.

HONEST SCOPE LIMIT: one pair, five runs, is a smoke check, NOT NFR-505.
"""

from __future__ import annotations

import time
from typing import NamedTuple

import pytest

from app.llm.client import LLMClient
from app.services.cover_letter import draft_cover_letter
from app.services.matching import extract_requirements, run_matching, set_jd
from app.services.resume import normalise_newlines, parse_resume
from app.services.shared import build_final_resume_content, extract_contact_block
from app.services.suggestions import decide_suggestion, generate_suggestions
from app.store import SessionStore
from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume_weak import SAMPLE_RESUME_WEAK

pytestmark = pytest.mark.eval

TIME_LIMIT_MS = 120_000  # NFR-404
COMPANY = "Lakeside Mutual Insurance"
ROLE = "Data Analyst"
#: (company, role) per run; the last run types neither (D-12).
RUNS: list[tuple[str | None, str | None]] = [(COMPANY, ROLE)] * 4 + [(None, None)]


class RunSummary(NamedTuple):
    run: int
    typed: bool
    ms: int
    paragraphs: int
    words: int
    removed: int
    flags: list[str]


def removed_source_ids(caplog: pytest.LogCaptureFixture) -> int:
    """L3's count for the latest letter, read from its NFR-103 log line."""
    lines = [m for m in caplog.messages if "event=cover_letter_generated" in m]
    assert lines, "cover_letter_generated was not logged"
    field = next(p for p in lines[-1].split() if p.startswith("removed_source_ids="))
    return int(field.removeprefix("removed_source_ids="))


async def test_five_real_runs_of_the_cover_letter(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger="storywell")
    llm = LLMClient()
    session = SessionStore().create()

    contact, remaining = extract_contact_block(normalise_newlines(SAMPLE_RESUME_WEAK))
    items, grouping_failed = await parse_resume(session, remaining, llm=llm)
    assert not grouping_failed, "the resume did not parse -- check the key in backend/.env"
    session.resume_items = list(items)
    session.contact = contact
    requirements = await extract_requirements(llm, SAMPLE_JD)
    set_jd(session, SAMPLE_JD, requirements)
    await run_matching(session, llm=llm)
    batch = await generate_suggestions(llm, session)
    accepted = 0
    for suggestion in batch.suggestions:
        if not suggestion.flags:
            decide_suggestion(session, suggestion.id, "accept", None)
            accepted += 1
    print(
        f"\n  set up once: {len(items)} items, {len(requirements)} requirements, "
        f"{len(batch.suggestions)} suggestions ({accepted} accepted), name={contact.name!r}"
    )

    summaries: list[RunSummary] = []
    for run, (company, role) in enumerate(RUNS, start=1):
        started = time.monotonic()
        letter = await draft_cover_letter(llm, session, company, role)
        ms = round((time.monotonic() - started) * 1000)
        paragraphs = letter.paragraphs
        words = sum(len(p.text.split()) for p in paragraphs)
        flags = [f"{p.id}: {flag}" for p in paragraphs for flag in p.flags]
        summary = RunSummary(run, company is not None, ms, len(paragraphs), words,
                             removed_source_ids(caplog), flags)  # fmt: skip
        summaries.append(summary)

        print(f"\n  === run {run} of {len(RUNS)} "
              f"({'company and role typed' if company else 'nothing typed'}) ===")  # fmt: skip
        print(
            f"  {ms} ms | {summary.paragraphs} paragraphs | {words} words | "
            f"removed source IDs: {summary.removed} | flags: {len(flags)}"
        )
        for flag in flags:
            print(f"    FLAG {flag}")

        if run == 1:
            final = {i.id: i.text for i in build_final_resume_content(session)}
            facts = {f.id: f.answer for f in session.facts}
            print("\n  --- run 1: the full letter, as it will be exported ---\n")
            print(f"  {letter.greeting}\n")
            for p in paragraphs:
                print(f"  [{p.id}] {p.text}")
                for source in p.source_ids:
                    print(f"      source {source}: {final.get(source) or facts.get(source)}")
                if not p.source_ids:
                    print("      (no sources cited)")
                for flag in p.flags:
                    print(f"      FLAG {flag}")
                print()
            print(f"  {letter.closing}\n  {contact.name}")

        # ---------------- Assertions, on genuine model output ----------------
        live = {i.id for i in session.resume_items} | {f.id for f in session.facts}
        assert 3 <= len(paragraphs) <= 4  # CL-1 (code-enforced; a 502 would have raised)
        for p in paragraphs:
            assert set(p.source_ids) <= live, f"CL-2: {p.id} cites a dead ID"
        assert ms < TIME_LIMIT_MS, f"letter took {ms} ms, over NFR-404's 120 s"
        if company is None:
            text = " ".join(p.text for p in paragraphs)
            assert "Lakeside" not in text and "Mutual" not in text, "the model guessed the company"

        # THE ASSERTION THAT MAKES THIS TEST ABLE TO FAIL. A letter whose source
        # IDs were all invented (or all removed) still passes every check above:
        # no sources means nothing cited is dead. A real letter about this resume
        # must cite at least one line of it.
        assert any(p.source_ids for p in paragraphs), "no paragraph cites any source"

    print("\n  === summary ===")
    print("  run | typed |    ms | paras | words | removed | flags")
    for s in summaries:
        print(
            f"  {s.run:3} | {'yes' if s.typed else 'no ':5} | {s.ms:5} | {s.paragraphs:5} | "
            f"{s.words:5} | {s.removed:7} | {len(s.flags)}"
        )
    clean = sum(1 for s in summaries if not s.flags)
    print(f"\n  letters with no flags: {clean} of {len(summaries)} (team target: 4 of 5)")
    for s in summaries:
        for flag in s.flags:
            print(f"    run {s.run}  {flag}")
