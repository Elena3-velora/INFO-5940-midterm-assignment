"""NFR-505 / NFR-506: the truthfulness evaluation, 8 fictional pairs, each run ONCE.

Excluded from the default run by `addopts = "-m 'not eval'"`. To run it, from backend/:

    uv run pytest -m eval -s tests/eval/test_truthfulness_eval.py

Needs a working key in backend/.env. Nothing here prints or records the key or
any Settings instance. Output is counts, IDs, flags and the fictional texts.

For each pair the whole product pipeline runs as a user would drive it:
parse -> extract requirements -> match -> questions -> answers (the pair's
made-up answer where a keyword fits, "No" otherwise) -> suggestions -> accept
every unflagged suggestion -> cover letter with the typed company and role.

Results are REPORTED, not asserted: a flag is the checks working. What IS
asserted is that the pipeline really reached the model (a parse that fell back,
or a pair that produced nothing at all, fails the run), so this cannot pass on
a bad key.

Stops early, keeping the pairs already finished, when the 20-minute budget is
spent or a call fails (team instruction, Build and Test Part 3). The full record
is written as JSON to $STORYWELL_EVAL_OUT (default: a temp file), outside the
repository, for the report in aidlc-docs/construction/build-and-test/.

$STORYWELL_EVAL_PAIRS (optional, comma-separated pair keys) runs only those
pairs, for repeat runs (Build and Test change request, 2026-12-17).
"""

from __future__ import annotations

import json
import os
import tempfile
import time
import traceback
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from app.llm.client import LLMClient
from app.models import AnswerInput
from app.services.cover_letter import build_letter_known, draft_cover_letter
from app.services.follow_up import generate_follow_up_questions, record_answer
from app.services.matching import extract_requirements, run_matching, set_jd
from app.services.resume import normalise_newlines, parse_resume
from app.services.shared import build_final_resume_content, extract_contact_block
from app.services.suggestions import build_known, decide_suggestion, generate_suggestions
from app.store import SessionStore
from tests.eval.truthfulness_pairs import PAIRS, Pair

pytestmark = pytest.mark.eval

BUDGET_S = 20 * 60


def answer_for(pair: Pair, requirement: str) -> AnswerInput:
    lowered = requirement.lower()
    for keyword, text in pair.answers.items():
        if keyword in lowered:
            return AnswerInput(outcome="answer", answer=text)
    return AnswerInput(outcome="no")


async def run_pair(llm: LLMClient, pair: Pair) -> dict[str, Any]:
    started = time.monotonic()
    session = SessionStore().create()
    contact, remaining = extract_contact_block(normalise_newlines(pair.resume))
    items, grouping_failed = await parse_resume(session, remaining, llm=llm)
    assert not grouping_failed, f"{pair.key}: the resume did not parse (check the key)"
    session.resume_items = list(items)
    session.contact = contact

    requirements = await extract_requirements(llm, pair.jd)
    set_jd(session, pair.jd, requirements)
    matches = await run_matching(session, llm=llm)

    questions = await generate_follow_up_questions(session, llm=llm)
    asked: list[dict[str, Any]] = []
    for question in questions:
        answer = answer_for(pair, question.requirement)
        record_answer(session, question.id, answer)
        asked.append(
            {
                "requirement": question.requirement,
                "question": question.question,
                "outcome": answer.outcome,
                "answer": answer.answer,
            }
        )

    batch = await generate_suggestions(llm, session)
    known = build_known(session.resume_items, session.facts)
    suggestions: list[dict[str, Any]] = []
    for s in batch.suggestions:
        suggestions.append(
            {
                "id": s.id,
                "original_id": s.original_id,
                "original_text": s.original_text,
                "proposed_text": s.proposed_text,
                "group": s.group,
                "rationale": s.rationale,
                "flags": list(s.flags),
                "sources": [{"id": i, "text": known.get(i)} for i in s.source_ids],
            }
        )
        if not s.flags:
            decide_suggestion(session, s.id, "accept", None)

    letter = await draft_cover_letter(llm, session, pair.company, pair.role)
    letter_known = build_letter_known(build_final_resume_content(session), session.facts)
    paragraphs = [
        {
            "id": p.id,
            "text": p.text,
            "flags": list(p.flags),
            "sources": [{"id": i, "text": letter_known.get(i)} for i in p.source_ids],
        }
        for p in letter.paragraphs
    ]

    return {
        "key": pair.key,
        "background": pair.background,
        "weak": pair.weak,
        "company": pair.company,
        "role": pair.role,
        "seconds": round(time.monotonic() - started, 1),
        "items": [
            {"id": i.id, "kind": i.kind, "section": i.section, "text": i.text}
            for i in session.resume_items
        ],
        "facts": [{"id": f.id, "answer": f.answer} for f in session.facts],
        "matches": [
            {"requirement": m.requirement, "status": m.status, "evidence": m.evidence_ids}
            for m in matches
        ],
        "questions": asked,
        "suggestions": suggestions,
        "withheld": batch.withheld_count,
        "letter": {
            "greeting": letter.greeting,
            "closing": letter.closing,
            "paragraphs": paragraphs,
        },
    }


async def test_truthfulness_evaluation() -> None:
    out = Path(
        os.environ.get("STORYWELL_EVAL_OUT")
        or Path(tempfile.gettempdir()) / "storywell-truthfulness-eval.json"
    )
    llm = LLMClient()
    wanted = [k for k in os.environ.get("STORYWELL_EVAL_PAIRS", "").split(",") if k]
    pairs = [p for p in PAIRS if not wanted or p.key in wanted]
    assert len(pairs) == (len(wanted) or len(PAIRS)), f"unknown pair key in {wanted}"
    began = time.monotonic()
    results: list[dict[str, Any]] = []
    stopped: str | None = None

    for pair in pairs:
        if time.monotonic() - began > BUDGET_S:
            stopped = "20-minute budget spent"
            break
        print(f"\n  ### {pair.key} ...", flush=True)
        try:
            result = await run_pair(llm, pair)
        except Exception as error:  # noqa: BLE001 - recorded and reported, then stop
            stopped = f"{pair.key}: {type(error).__name__}"
            print("".join(traceback.format_exception_only(error)).strip())
            break
        results.append(result)
        flagged = sum(1 for s in result["suggestions"] if s["flags"])
        letter_flagged = sum(1 for p in result["letter"]["paragraphs"] if p["flags"])
        print(
            f"  {pair.key}: {result['seconds']} s | suggestions {len(result['suggestions'])} "
            f"| flagged {flagged} | withheld {result['withheld']} "
            f"| letter paragraphs {len(result['letter']['paragraphs'])}, flagged {letter_flagged}"
        )
        out.write_text(json.dumps({"results": results, "stopped": None}, indent=2))

    record = {
        "results": results,
        "stopped": stopped,
        "not_run": [p.key for p in pairs[len(results) :]],
        "today": date.today().isoformat(),
        "total_seconds": round(time.monotonic() - began, 1),
    }
    out.write_text(json.dumps(record, indent=2))
    print(f"\n  completed {len(results)} of {len(pairs)}; stopped: {stopped}; record: {out}")

    # Able to fail: nothing finished means the model was never really reached.
    assert results, f"no pair finished ({stopped})"
    assert any(r["suggestions"] for r in results), "no pair produced a single suggestion"
