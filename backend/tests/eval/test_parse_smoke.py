"""One real API call against FR-120 (Unit 5 Step 14, the team's instruction).

Excluded from the default run by `addopts = "-m 'not eval'"`. To run it:

    uv run pytest -m eval -s

Needs a working key in backend/.env, which app/config.py reads through
python-dotenv. Nothing here prints the key, any part of it, its length, or any
Settings instance -- output is timings, counts and pass/fail only.

HONEST SCOPE LIMIT: one sample is a smoke check, NOT NFR-505. NFR-505 requires
8-10 resume/JD pairs reviewed manually, and that remains unmet; it belongs to
Build and Test. This test must not be recorded as satisfying it.
"""

from __future__ import annotations

import re
import time

import pytest

from app.llm.client import LLMClient
from app.llm.prompts.resume import numbered_lines
from app.services.grouping import assemble_item_text
from app.services.resume import normalise_newlines, parse_resume
from app.services.shared import extract_contact_block
from app.store import SessionStore
from tests.eval.sample_resume import SAMPLE_RESUME

pytestmark = pytest.mark.eval


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


async def test_one_real_parse_of_a_made_up_resume() -> None:
    session = SessionStore().create()
    text = normalise_newlines(SAMPLE_RESUME)

    # Steps 1-3 are deterministic and precede the call, which is what makes
    # NFR-106 hold: no contact detail is in the text the prompt is built from.
    contact, remaining = extract_contact_block(text)
    lines = numbered_lines(remaining)

    started = time.monotonic()
    items, grouping_failed = await parse_resume(session, remaining, llm=LLMClient())
    elapsed_ms = round((time.monotonic() - started) * 1000)

    print(f"\n  elapsed: {elapsed_ms} ms ({elapsed_ms / 1000:.1f} s)")
    print(f"  grouping_failed: {grouping_failed}")
    print(f"  input lines: {len(lines)}  items: {len(items)}")
    print(f"  entries: {len({i.entry_id for i in items if i.entry_id})}")
    for item in items:
        mark = "H" if item.kind == "heading" else " "
        print(f"    {mark} {item.id:10} [{item.section:10}] {item.text[:70]}")

    assert items, "the fallback guarantees at least one item for non-empty input"

    # THE POINT OF THIS TEST. Without this line it passes on a 401: the FR-120
    # fallback satisfies all three team rules below by construction -- every
    # text is copied, no line is lost, everything is `other` -- so a smoke check
    # that only asserts those would report success while never reaching the
    # model at all. That is the same "a test that cannot fail" trap that hid the
    # Unit 1 phone bug and the EntryRef mismatch, so it is closed here
    # explicitly.
    assert not grouping_failed, (
        "the real API call did not produce a usable grouping -- check the key in "
        "backend/.env and the server log for llm_call_failed"
    )

    # --- The team's three rules, on GENUINE model output ---

    # 1. Every item's text is copied from the resume. The schema has no text
    #    field at all, so this is structural -- but assert it anyway, because
    #    the assembly step is ours and could introduce characters.
    #    A heading's lines are joined with " | ", a bullet's with a space
    #    (Unit 5 §2.1, amended 2026-12-17), so assemble each run as its kind is.
    for item in items:
        reachable = {
            squash(assemble_item_text(lines[start:stop], item.kind))
            for start in range(len(lines))
            for stop in range(start + 1, len(lines) + 1)
        }
        assert squash(item.text) in reachable, f"text not copied from the resume: {item.text!r}"

    # 2. No line is lost (C5).
    joined = squash(" ".join(i.text for i in items))
    section_titles = {"education", "experience", "projects", "skills"}
    for line in lines:
        if squash(line) in section_titles:
            continue
        assert squash(line) in joined, f"line lost: {line!r}"

    # 3. Unplaceable lines are under `other`, not dropped.
    assert all(
        i.section in {"education", "experience", "project", "skills", "other"} for i in items
    )

    # NFR-106, on the real path. Asserted on the fields that are UNAMBIGUOUS.
    #
    # Not name or location: "Ithaca, NY" legitimately recurs in "Cornell
    # University, Ithaca, NY", which is the user's own resume content, and
    # invariant EC-1 exists precisely so that line is not eaten. NFR-106 forbids
    # the contact BLOCK reaching the prompt, not every string that happens to
    # match a contact value. (My first version of this assertion was wrong, and
    # a stricter version of it would demand a bug.)
    for value in [contact.email, contact.phone, *contact.links]:
        if value:
            assert value not in remaining, f"contact detail left in the prompt text: {value!r}"

    # And the header line itself is gone, which is the thing NFR-106 is about.
    assert "jordan.alvarez@example.com" not in remaining
    assert "linkedin.com/in/jordanalvarez" not in remaining

    # NFR-404: the budget is 120 s server-side. A figure far above that would
    # mean the deadline is the user's experience, not a safety net.
    assert elapsed_ms < 120_000
