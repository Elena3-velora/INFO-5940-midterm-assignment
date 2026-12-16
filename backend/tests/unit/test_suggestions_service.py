"""generate_suggestions() and the S1-S7 pipeline (Unit 3 Step 3).

Required tests 1-6, 10, 11 and 13 from business-rules.md section 6, plus
properties P-SG-1 to P-SG-6, P-SG-10 and P-SG-13 over random model output.
"""

from __future__ import annotations

import asyncio

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.errors import LLMError, StaleResultError
from app.llm.fake import FakeLLMClient
from app.models import ProposedRewrite, ProposedRewrites
from app.services.shared import build_final_resume_content
from app.services.suggestions import apply_suggestion_checks, generate_suggestions, same_text
from tests.unit.suggestion_fixtures import (
    FACT,
    ITEMS,
    MATCHES,
    llm_returning,
    rewrite,
    session,
)

# --- Required tests ------------------------------------------------------------


async def test_1_the_original_bullet_is_always_a_source() -> None:
    s = session()
    await generate_suggestions(llm_returning(rewrite("exp1.b2", "Cleaned survey data", [])), s)
    assert s.suggestions[0].source_ids == ["exp1.b2"]


async def test_2_an_evidence_bullet_may_get_no_suggestion() -> None:
    s = session()
    await generate_suggestions(
        llm_returning(rewrite("exp2.b1", "Taught statistics to students")), s
    )
    assert [x.original_id for x in s.suggestions] == ["exp2.b1"]
    final = {i.id: i.text for i in build_final_resume_content(s)}
    assert final["exp1.b1"] == "Built dashboards for 40% of regional offices"


async def test_3_a_heading_id_from_the_model_is_dropped_and_not_withheld() -> None:
    s = session()
    batch = await generate_suggestions(llm_returning(rewrite("exp1.h", "Senior Data Intern")), s)
    assert batch.suggestions == [] and batch.withheld_count == 0
    assert s.withheld_suggestion_count == 0


async def test_3b_an_unknown_bullet_id_is_dropped_and_not_withheld() -> None:
    s = session()
    batch = await generate_suggestions(llm_returning(rewrite("exp9.b9", "Invented line")), s)
    assert batch.suggestions == [] and batch.withheld_count == 0


async def test_4_two_rewrites_for_one_bullet_keep_the_first() -> None:
    s = session()
    llm = llm_returning(
        rewrite("exp1.b2", "Cleaned survey data"), rewrite("exp1.b2", "Scrubbed survey data")
    )
    await generate_suggestions(llm, s)
    assert [x.proposed_text for x in s.suggestions] == ["Cleaned survey data"]


async def test_5_an_unknown_cited_source_is_withheld_and_counted() -> None:
    s = session()
    llm = llm_returning(
        rewrite("exp1.b2", "Cleaned survey data", ["nope"]),
        rewrite("exp2.b1", "Taught statistics to students"),
    )
    batch = await generate_suggestions(llm, s)
    assert [x.original_id for x in batch.suggestions] == ["exp2.b1"]
    assert batch.withheld_count == 1 and s.withheld_suggestion_count == 1


async def test_6_group_is_set_by_code_not_by_the_reason() -> None:
    s = session()
    llm = llm_returning(
        rewrite(
            "exp1.b1", "Built dashboards used by 40% of regional offices", reason="just wording"
        ),
        rewrite("exp1.b2", "Cleaned survey data", reason="matches the job"),
    )
    await generate_suggestions(llm, s)
    assert {x.original_id: x.group for x in s.suggestions} == {
        "exp1.b1": "jd",
        "exp1.b2": "wording",
    }


async def test_10_regenerate_resets_decisions_and_retires_ids() -> None:
    s = session()
    await generate_suggestions(llm_returning(rewrite("exp1.b2", "Cleaned survey data")), s)
    first = s.suggestions[0]
    s.suggestions[0] = first.model_copy(update={"status": "accepted"})
    await generate_suggestions(llm_returning(rewrite("exp1.b2", "Cleaned survey data")), s)
    second = s.suggestions[0]
    assert second.status == "pending"
    assert second.id != first.id
    assert first.id in s.retired_ids


async def test_11_a_failed_generation_keeps_suggestions_and_decisions() -> None:
    s = session()
    await generate_suggestions(llm_returning(rewrite("exp1.b2", "Cleaned survey data")), s)
    s.suggestions[0] = s.suggestions[0].model_copy(update={"status": "rejected"})
    before = list(s.suggestions)
    llm = FakeLLMClient()
    llm.register(ProposedRewrites, LLMError("boom"))
    with pytest.raises(LLMError):
        await generate_suggestions(llm, s)
    assert s.suggestions == before
    assert s.retired_ids == frozenset()


async def test_13_a_number_taken_from_another_job_is_flagged() -> None:
    """Team's test 1 (correction 1): exp2 may not borrow exp1's "40%"."""
    s = session()
    llm = llm_returning(rewrite("exp2.b1", "Tutored 40% of students in statistics", ["exp1.b1"]))
    await generate_suggestions(llm, s)
    tutor = s.suggestions[0]
    assert tutor.source_ids == ["exp2.b1"]  # exp1.b1 removed at S5b
    assert tutor.flags == ["unsupported_number:40%"]


async def test_13b_a_skills_line_may_cite_any_entry() -> None:
    s = session()
    llm = llm_returning(
        rewrite("sk1", "Python, SQL, Tableau (dashboards for 40% of offices)", ["exp1.b1"])
    )
    await generate_suggestions(llm, s)
    skills = s.suggestions[0]
    assert skills.source_ids == ["exp1.b1", "sk1"]
    assert skills.flags == []


async def test_13c_a_fact_is_always_in_scope() -> None:
    s = session()
    llm = llm_returning(
        rewrite("exp2.b1", "Tutored students; presented to the director", ["fact1"])
    )
    await generate_suggestions(llm, s)
    assert s.suggestions[0].source_ids == ["fact1", "exp2.b1"]


# --- Preconditions and the call ----------------------------------------------------


async def test_g1_matching_must_have_run() -> None:
    llm = llm_returning()
    with pytest.raises(StaleResultError, match="check your requirements"):
        await generate_suggestions(llm, session(matched=False))
    assert llm.calls() == []


async def test_g2_matching_must_be_current() -> None:
    s = session()
    s.mark_dependents_stale(changed="requirements")
    with pytest.raises(StaleResultError):
        await generate_suggestions(llm_returning(), s)


async def test_g3_no_bullets_means_no_call_but_generated() -> None:
    s = session()
    s.resume_items = [i for i in ITEMS if i.kind == "heading"]
    llm = FakeLLMClient()
    batch = await generate_suggestions(llm, s)
    assert llm.calls() == [] and batch.suggestions == []
    assert s.is_generated("suggestions")


async def test_one_call_at_high_effort() -> None:
    llm = llm_returning()
    await generate_suggestions(llm, session())
    assert [c.effort for c in llm.calls()] == ["high"]
    assert [c.schema for c in llm.calls()] == [ProposedRewrites]


async def test_generation_marks_only_the_cover_letter_stale() -> None:
    s = session()
    s.mark_generated("cover_letter")
    await generate_suggestions(llm_returning(), s)
    assert s.stale_flags.model_dump() == {
        "matches": False,
        "suggestions": False,
        "cover_letter": True,
    }


async def test_suggestions_come_back_in_document_order() -> None:
    s = session()
    llm = llm_returning(
        rewrite("sk1", "Python, SQL and Tableau"), rewrite("exp1.b2", "Cleaned survey data")
    )
    await generate_suggestions(llm, s)
    assert [x.original_id for x in s.suggestions] == ["exp1.b2", "sk1"]


async def test_unchanged_text_is_dropped_including_case_and_spacing() -> None:
    s = session()
    llm = llm_returning(rewrite("exp1.b2", "  helped   CLEAN survey data "))
    assert (await generate_suggestions(llm, s)).suggestions == []


async def test_s2_overlong_or_blank_text_is_dropped() -> None:
    s = session()
    llm = llm_returning(rewrite("exp1.b2", "x" * 1_001), rewrite("exp2.b1", "   "))
    assert (await generate_suggestions(llm, s)).suggestions == []


async def test_reason_is_cut_to_300_characters() -> None:
    s = session()
    await generate_suggestions(
        llm_returning(rewrite("exp1.b2", "Cleaned survey data", reason="r" * 400)), s
    )
    assert len(s.suggestions[0].rationale) == 300


async def test_an_added_tool_is_flagged() -> None:
    s = session()
    await generate_suggestions(llm_returning(rewrite("exp1.b2", "Cleaned survey data on AWS")), s)
    assert s.suggestions[0].flags == ["unsupported_term:AWS"]


def test_same_text() -> None:
    assert same_text("A  b", "a B") and not same_text("a b", "a c")


# --- Properties --------------------------------------------------------------------

BULLETS = [i for i in ITEMS if i.kind == "bullet"]
ENTRY_OF = {i.id: i.entry_id for i in ITEMS}
ALL_IDS = [i.id for i in ITEMS] + ["fact1", "nope", "exp9.b9"]
EVIDENCE = {e for m in MATCHES for e in m.evidence_ids}
texts = st.sampled_from(
    [b.text for b in BULLETS]
    + ["Cleaned data", "Led 90% of teams", "Used AWS daily", "", "x" * 1_001]
)
rewrites = st.lists(
    st.builds(
        ProposedRewrite,
        bullet_id=st.sampled_from(ALL_IDS),
        proposed_text=texts,
        source_ids=st.lists(st.sampled_from(ALL_IDS), max_size=3),
        reason=st.just("r"),
    ),
    max_size=8,
)


def _run(candidates: list[ProposedRewrite]) -> tuple[list, int]:  # type: ignore[type-arg]
    counter = iter(range(1, 1_000))
    out, withheld, _ = apply_suggestion_checks(
        candidates, items=ITEMS, matches=MATCHES, facts=[FACT],
        jd_terms=frozenset({"AWS"}), next_id=lambda: f"sug{next(counter)}",
    )  # fmt: skip
    return out, withheld


@given(rewrites)
def test_p_sg_1_to_5_and_13_hold_on_any_model_output(candidates: list[ProposedRewrite]) -> None:
    out, _ = _run(candidates)
    originals = [s.original_id for s in out]
    assert len(originals) == len(set(originals))  # SI-1
    by_id = {b.id: b for b in BULLETS}
    for s in out:
        assert s.original_id in by_id  # SI-2: a live bullet, never a heading
        assert s.original_id in s.source_ids  # SI-3
        assert not same_text(s.proposed_text, by_id[s.original_id].text)  # SI-4
        assert (s.group == "jd") == (s.original_id in EVIDENCE)  # SI-5
        entry = ENTRY_OF[s.original_id]
        if entry is not None:  # SI-13
            assert all(src == "fact1" or ENTRY_OF.get(src) == entry for src in s.source_ids)


@given(rewrites)
def test_p_sg_6_withheld_plus_shown_is_every_bullet_with_a_real_change(
    candidates: list[ProposedRewrite],
) -> None:
    """SI-6, counted independently: bullets that got at least one usable candidate."""
    out, withheld = _run(candidates)
    by_id = {b.id: b for b in BULLETS}
    usable = {
        c.bullet_id
        for c in candidates
        if c.bullet_id in by_id
        and 1 <= len(c.proposed_text.strip()) <= 1_000
        and not same_text(c.proposed_text, by_id[c.bullet_id].text)
    }
    assert all("invalid_source_ids" not in s.flags for s in out)
    assert len(out) + withheld == len(usable)


@given(st.lists(rewrites, min_size=2, max_size=4))
def test_p_sg_10_regeneration_never_reuses_an_id(batches: list[list[ProposedRewrite]]) -> None:
    """Driven with asyncio.run: Hypothesis does not await an async test body."""
    s = session()
    issued: set[str] = set()
    for batch in batches:
        old = {x.id for x in s.suggestions}
        asyncio.run(generate_suggestions(llm_returning(*batch), s))
        new = {x.id for x in s.suggestions}
        assert old <= s.retired_ids
        assert not new & issued
        assert all(x.status == "pending" for x in s.suggestions)
        issued |= new
