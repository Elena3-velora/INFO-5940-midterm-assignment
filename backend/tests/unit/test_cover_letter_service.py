"""draft_cover_letter (Unit 4 Step 3; business-rules.md sections 1 to 3)."""

from __future__ import annotations

import asyncio

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.errors import LLMError, StaleResultError
from app.llm.fake import FakeLLMClient
from app.models import ProposedLetter
from app.services.cover_letter import (
    MSG_NO_MATCHES,
    MSG_NO_SUGGESTIONS,
    draft_cover_letter,
)
from tests.unit.letter_fixtures import (
    ACCEPTED_TEXT,
    CLOSING,
    EVIDENCE,
    OPENING,
    SKILLS,
    good_letter,
    llm_returning,
    para,
    session,
)


async def _draft(s, llm, company=None, role=None):  # type: ignore[no-untyped-def]
    return await draft_cover_letter(llm, s, company, role)


# --- G1 to G3 ------------------------------------------------------------------------


async def test_g1_needs_matches() -> None:
    s = session()
    s.discard_generated("matches")
    with pytest.raises(StaleResultError) as exc:
        await _draft(s, llm_returning(good_letter()))
    assert exc.value.public_message == MSG_NO_MATCHES == "Please check your requirements first."


async def test_g2_needs_suggestions() -> None:
    with pytest.raises(StaleResultError) as exc:
        await _draft(session(suggestions=False), llm_returning(good_letter()))
    assert exc.value.public_message == MSG_NO_SUGGESTIONS == "Please review the suggestions first."


async def test_g3_needs_current_suggestions_and_makes_no_call() -> None:
    s = session()
    s.mark_dependents_stale(changed="matches")  # suggestions and letter targets
    llm = llm_returning(good_letter())
    with pytest.raises(StaleResultError) as exc:
        await _draft(s, llm)
    assert exc.value.public_message == "Please regenerate suggestions first."
    assert llm.calls() == []


# --- The call ----------------------------------------------------------------------


async def test_one_high_effort_call_on_the_final_text() -> None:
    llm = llm_returning(good_letter())
    await _draft(session(), llm)
    [call] = llm.calls()
    assert (call.schema, call.effort) == (ProposedLetter, "high")
    assert f"exp1.b2 | exp1 | bullet | experience | {ACCEPTED_TEXT}" in call.user
    assert "Helped clean survey data" not in call.user
    assert "Jordan Alvarez" not in call.user  # NFR-106


async def test_g5_blank_company_is_not_typed_and_typed_ones_are_stripped() -> None:
    llm = llm_returning(good_letter())
    letter = await _draft(session(), llm, company="   ", role="  Data Analyst ")
    assert (letter.company, letter.role_title) == (None, "Data Analyst")
    user = llm.calls()[0].user
    assert "<company>" not in user
    assert "<role_title>\nData Analyst\n</role_title>" in user


# --- L1 and L2: a bad shape stores nothing --------------------------------------------


@pytest.mark.parametrize("count", [0, 2, 5])
async def test_l1_wrong_paragraph_count_is_a_failed_call(count: int) -> None:
    s = session()
    letter = ProposedLetter(paragraphs=[para(f"Paragraph {n}.") for n in range(count)])
    with pytest.raises(LLMError):
        await _draft(s, llm_returning(letter))
    assert s.cover_letter is None
    assert not s.is_generated("cover_letter")
    assert s.next_id("para") == "para1"  # no IDs spent


@pytest.mark.parametrize("bad", ["   ", "x" * 1_001])
async def test_l2_empty_or_long_paragraph_is_a_failed_call(bad: str) -> None:
    s = session()
    letter = ProposedLetter(paragraphs=[para(OPENING), para(bad), para(CLOSING)])
    with pytest.raises(LLMError):
        await _draft(s, llm_returning(letter))
    assert s.cover_letter is None


async def test_a_failed_call_keeps_the_previous_letter() -> None:
    """CL-6."""
    s = session()
    first = await _draft(s, llm_returning(good_letter()))
    failing = FakeLLMClient()
    failing.register(ProposedLetter, LLMError())
    with pytest.raises(LLMError):
        await _draft(s, failing)
    assert s.cover_letter == first
    assert s.is_generated("cover_letter") and not s.is_stale("cover_letter")


# --- L3: source IDs ----------------------------------------------------------------


async def test_l3_unknown_and_duplicate_source_ids_are_removed_not_flagged() -> None:
    letter = ProposedLetter(
        paragraphs=[
            para(OPENING, "ghost9"),
            para(EVIDENCE, "exp1.b1", "exp1.b1", "nope", "exp1.b2"),
            para(SKILLS, "sk1"),
        ]
    )
    result = await _draft(session(), llm_returning(letter))
    assert [p.source_ids for p in result.paragraphs] == [[], ["exp1.b1", "exp1.b2"], ["sk1"]]
    assert all(p.flags == [] for p in result.paragraphs)


async def test_removed_source_ids_are_counted_in_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO", logger="storywell")
    letter = ProposedLetter(
        paragraphs=[
            para(OPENING, "ghost9"),
            para(EVIDENCE, "exp1.b1", "nope", "exp1.b1"),
            para(SKILLS, "sk1"),
        ]  # fmt: skip
    )
    await _draft(session(), llm_returning(letter))
    [line] = [m for m in caplog.messages if "event=cover_letter_generated" in m]
    assert "removed_source_ids=2" in line.split()
    assert "count=3" in line.split()


async def test_text_is_stored_stripped() -> None:
    letter = ProposedLetter(paragraphs=[para(f"  {OPENING}\n"), para(SKILLS, "sk1"),
                                        para(CLOSING)])  # fmt: skip
    result = await _draft(session(), llm_returning(letter))
    assert result.paragraphs[0].text == OPENING


# --- L4 to L6: flags ---------------------------------------------------------------


async def test_a_number_from_another_source_is_flagged_only_where_uncited() -> None:
    letter = ProposedLetter(
        paragraphs=[
            para(OPENING),
            para("I built dashboards for 40% of regional offices.", "exp1.b1"),
            para("I tutored 40% of the students.", "exp2.b1"),  # 40% is exp1.b1's
            para(CLOSING),
        ]
    )
    result = await _draft(session(), llm_returning(letter))
    assert [p.flags for p in result.paragraphs] == [[], [], ["unsupported_number:40%"], []]


def _company_letter() -> ProposedLetter:
    return ProposedLetter(
        paragraphs=[
            para("I am applying for the Data Analyst role at Lakeside."),
            para("I presented to the director.", "fact1"),
            para(CLOSING),
        ]
    )


async def test_a_fact_counts_by_its_answer_and_company_and_role_count_too() -> None:
    """Decision 4. The JD names the company, so "Lakeside" is a JD term."""
    s = session()
    s.jd_text = "Join Lakeside as a Data Analyst. We use AWS."
    result = await _draft(s, llm_returning(_company_letter()), company="Lakeside",
                          role="Data Analyst")  # fmt: skip
    assert [p.flags for p in result.paragraphs] == [[], [], []]


async def test_without_typed_company_and_role_naming_them_is_flagged() -> None:
    s = session()
    s.jd_text = "Join Lakeside as a Data Analyst. We use AWS."
    result = await _draft(s, llm_returning(_company_letter()))
    assert result.paragraphs[0].flags == [
        "unsupported_term:Data",
        "unsupported_term:Analyst",
        "unsupported_term:Lakeside",
    ]


async def test_a_claim_only_a_requirement_states_is_flagged() -> None:
    """CL-9: AWS is a requirement (not_found) and in the JD, in no source."""
    letter = ProposedLetter(
        paragraphs=[para(OPENING), para("I have used AWS with Python.", "sk1"), para(CLOSING)]
    )
    result = await _draft(session(), llm_returning(letter))
    assert result.paragraphs[1].flags == ["unsupported_term:AWS"]


async def test_format_flags_are_added() -> None:
    letter = ProposedLetter(
        paragraphs=[
            para(f"Dear team, {OPENING}"),
            para(SKILLS, "sk1"),
            para(f"{CLOSING}\nSincerely,"),
        ]  # fmt: skip
    )
    result = await _draft(session(), llm_returning(letter))
    assert [p.flags for p in result.paragraphs] == [["greeting"], [], ["sign_off"]]


# --- Commit ------------------------------------------------------------------------


async def test_commit_marks_generated_and_regenerating_retires_old_ids() -> None:
    """CL-5."""
    s = session()
    first = await _draft(s, llm_returning(good_letter()))
    assert [p.id for p in first.paragraphs] == ["para1", "para2", "para3", "para4"]
    s.mark_dependents_stale(changed="confirmed_fact")
    second = await _draft(s, llm_returning(good_letter()))
    old = {p.id for p in first.paragraphs}
    assert old <= s.retired_ids
    assert not ({p.id for p in second.paragraphs} & old)
    assert not s.is_stale("cover_letter")
    assert all(not p.edited for p in second.paragraphs)


# --- Properties ----------------------------------------------------------------------

KNOWN_IDS = ["exp1.h", "exp1.b1", "exp1.b2", "exp2.b1", "sk1", "fact1"]
source_id = st.sampled_from([*KNOWN_IDS, "ghost1", "x.b9"])
paragraph_text = st.sampled_from([OPENING, EVIDENCE, SKILLS, CLOSING, "", " ", "y" * 1_001])


@settings(max_examples=60, deadline=None)
@given(
    paras=st.lists(
        st.tuples(paragraph_text, st.lists(source_id, max_size=4)), min_size=0, max_size=6
    )
)
def test_any_model_output_is_a_valid_letter_or_a_failed_call(
    paras: list[tuple[str, list[str]]],
) -> None:
    """CL-1, CL-2, CL-3: either LLMError with nothing stored, or a valid letter."""
    s = session()
    proposed = ProposedLetter(paragraphs=[para(t, *ids) for t, ids in paras])
    try:
        letter = asyncio.run(_draft(s, llm_returning(proposed)))
    except LLMError:
        assert s.cover_letter is None
        assert not (3 <= len(paras) <= 4 and all(0 < len(t.strip()) <= 1_000 for t, _ in paras))
        return
    assert 3 <= len(letter.paragraphs) <= 4
    for p in letter.paragraphs:
        assert p.text.strip() and len(p.text) <= 1_000
        assert set(p.source_ids) <= set(KNOWN_IDS)
        assert len(p.source_ids) == len(set(p.source_ids))
    assert s.cover_letter == letter


# --- FR-709: the date reaches the prompt through the replaceable clock ------


async def test_the_injected_date_is_the_one_sent_to_the_model() -> None:
    from datetime import date

    llm = llm_returning(good_letter())
    await draft_cover_letter(llm, session(), None, None, today=lambda: date(2026, 12, 17))
    (call,) = llm.calls()
    assert "Today's date is 17 December 2026." in call.user
    assert "DATES AND TENSE" in call.system


async def test_by_default_the_local_date_is_sent() -> None:
    from datetime import date

    from app.llm.prompts.cover_letter import today_line

    llm = llm_returning(good_letter())
    await draft_cover_letter(llm, session(), None, None)
    assert today_line(date.today()) in llm.calls()[0].user
