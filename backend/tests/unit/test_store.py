"""Session store tests.

The clock is injected everywhere, so no test sleeps and none patches time globally.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.errors import InvalidInputError, SessionNotFound, StaleResultError
from app.models import ContactInfo, ResumeItem
from app.store import SessionState, SessionStore

T0 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, start: datetime = T0) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


@pytest.fixture
def fake_clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def store(fake_clock: FakeClock) -> SessionStore:
    return SessionStore(clock=fake_clock)


def _state() -> SessionState:
    return SessionState(session_id="s1", last_touched=T0)


# --- FR-101 / X-5: session ID generation -----------------------------------


def test_session_id_is_token_urlsafe_16(store: SessionStore) -> None:
    """FR-101, NFR-204, business-rules X-5, tech-env section 8 all fix this."""
    sid = store.create().session_id
    # token_urlsafe(16) is 16 bytes base64url-encoded, unpadded: 22 characters.
    assert len(sid) == 22
    assert set(sid) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


def test_session_ids_are_unique(store: SessionStore) -> None:
    assert len({store.create().session_id for _ in range(200)}) == 200


# --- FR-103 / P-SL-1,2,3: lazy expiry --------------------------------------


def test_get_refreshes_the_timer(store: SessionStore, fake_clock: FakeClock) -> None:
    sid = store.create().session_id
    fake_clock.advance(hours=1, minutes=59)
    store.get(sid)  # refresh
    fake_clock.advance(hours=1, minutes=59)
    assert store.get(sid).session_id == sid  # still alive: 2h since last call


def test_lapsed_session_raises_and_is_evicted(store: SessionStore, fake_clock: FakeClock) -> None:
    sid = store.create().session_id
    fake_clock.advance(hours=2, seconds=1)
    with pytest.raises(SessionNotFound):
        store.get(sid)
    assert len(store) == 0


def test_unknown_session_raises(store: SessionStore) -> None:
    with pytest.raises(SessionNotFound):
        store.get("no-such-session")


def test_expire_inactive_runs_on_create(store: SessionStore, fake_clock: FakeClock) -> None:
    store.create()
    fake_clock.advance(hours=3)
    store.create()  # the sweep happens here
    assert len(store) == 1


def test_expire_inactive_sweeps_every_lapsed_session(
    store: SessionStore, fake_clock: FakeClock
) -> None:
    for _ in range(5):
        store.create()
    fake_clock.advance(hours=3)
    store.expire_inactive()
    assert len(store) == 0


@given(gaps=st.lists(st.integers(min_value=0, max_value=10800), min_size=1, max_size=8))
def test_expiry_for_any_timeline(gaps: list[int]) -> None:
    """P-SL-1 as a property: a session is alive iff every gap stayed under the TTL."""
    clock = FakeClock()
    s = SessionStore(clock=clock)
    sid = s.create().session_id
    alive = True
    for gap in gaps:
        clock.advance(seconds=gap)
        if gap > 7200:
            alive = False
        if alive:
            assert s.get(sid).session_id == sid
        else:
            with pytest.raises(SessionNotFound):
                s.get(sid)
            break


# --- P-NFRD-6: an evicted session leaves no lock behind ---------------------


def test_lock_is_created_with_the_session(store: SessionStore) -> None:
    sid = store.create().session_id
    assert store.has_lock(sid)


def test_evicted_session_leaves_no_lock(store: SessionStore, fake_clock: FakeClock) -> None:
    sid = store.create().session_id
    fake_clock.advance(hours=3)
    store.expire_inactive()
    assert not store.has_lock(sid)


def test_get_with_lock_returns_both(store: SessionStore) -> None:
    sid = store.create().session_id
    state, lock = store.get_with_lock(sid)
    assert state.session_id == sid and not lock.locked()


# --- FR-905: the wizard step --------------------------------------------------


@pytest.mark.parametrize("step", [1, 2, 5, 8, 9])
def test_set_current_step_persists(step: int) -> None:
    s = _state()
    s.set_current_step(step)
    assert s.current_step == step
    assert s.to_response().current_step == step


@pytest.mark.parametrize("step", [0, 10, -1, 99])
def test_set_current_step_rejects_out_of_range(step: int) -> None:
    s = _state()
    with pytest.raises(InvalidInputError):
        s.set_current_step(step)
    assert s.current_step == 1  # unchanged


@pytest.mark.parametrize("step", range(1, 10))
def test_set_current_step_marks_nothing_stale(step: int) -> None:
    """FR-905: navigation is not a content change.

    Without this, pressing Back would invalidate every dependent result -
    the exact inverse of what FR-903 is for.
    """
    s = _state()
    for flag in ("matches", "suggestions", "cover_letter"):
        s.mark_generated(flag)  # type: ignore[arg-type]
    s.set_current_step(step)
    assert s.stale_flags.matches is False
    assert s.stale_flags.suggestions is False
    assert s.stale_flags.cover_letter is False


# --- FR-903 / FR-903.1: all four triggers -----------------------------------


ALL_THREE = ("matches", "suggestions", "cover_letter")


def _generated_state() -> SessionState:
    s = _state()
    for flag in ALL_THREE:
        s.mark_generated(flag)  # type: ignore[arg-type]
    return s


@pytest.mark.parametrize("changed", ["resume", "requirements"])
def test_resume_and_requirements_mark_all_three(changed: str) -> None:
    s = _generated_state()
    s.mark_dependents_stale(changed=changed)  # type: ignore[arg-type]
    assert s.stale_flags.matches
    assert s.stale_flags.suggestions
    assert s.stale_flags.cover_letter


@pytest.mark.parametrize("changed", ["suggestion_decision", "confirmed_fact"])
def test_decision_and_fact_mark_only_the_cover_letter(changed: str) -> None:
    """FR-903.1 - the team's reason: so the letter never contains text the
    user has since rejected. Matching and suggestions are unaffected."""
    s = _generated_state()
    s.mark_dependents_stale(changed=changed)  # type: ignore[arg-type]
    assert s.stale_flags.cover_letter is True
    assert s.stale_flags.matches is False
    assert s.stale_flags.suggestions is False


# --- FR-903.2: only results that exist are marked ---------------------------


@pytest.mark.parametrize(
    "changed", ["resume", "requirements", "suggestion_decision", "confirmed_fact"]
)
def test_ungenerated_results_are_never_marked(changed: str) -> None:
    """FR-903.2 for all four triggers: a user who never generated a result is
    never blocked from export by it."""
    s = _state()  # nothing generated
    s.mark_dependents_stale(changed=changed)  # type: ignore[arg-type]
    assert s.stale_flags == s.to_response().stale
    assert not any((s.stale_flags.matches, s.stale_flags.suggestions, s.stale_flags.cover_letter))


def test_partially_generated_marks_only_what_exists() -> None:
    s = _state()
    s.mark_generated("matches")
    s.mark_dependents_stale(changed="resume")
    assert s.stale_flags.matches is True
    assert s.stale_flags.suggestions is False  # never generated
    assert s.stale_flags.cover_letter is False


@given(
    generated=st.sets(st.sampled_from(ALL_THREE)),
    changed=st.sampled_from(["resume", "requirements", "suggestion_decision", "confirmed_fact"]),
)
def test_stale_is_always_a_subset_of_generated(generated: set[str], changed: str) -> None:
    """PBT-03: the FR-903.2 invariant over any state and any trigger."""
    s = _state()
    for flag in generated:
        s.mark_generated(flag)  # type: ignore[arg-type]
    s.mark_dependents_stale(changed=changed)  # type: ignore[arg-type]
    stale = {f for f in ALL_THREE if s.is_stale(f)}  # type: ignore[arg-type]
    assert stale <= generated


def test_regenerating_clears_the_flag() -> None:
    s = _generated_state()
    s.mark_dependents_stale(changed="resume")
    s.mark_generated("matches")
    assert s.stale_flags.matches is False
    assert s.stale_flags.suggestions is True


def test_clear_stale_discards_one_flag() -> None:
    s = _generated_state()
    s.mark_dependents_stale(changed="resume")
    s.clear_stale("suggestions")
    assert s.stale_flags.suggestions is False


# --- Q7: require_fresh -------------------------------------------------------


def test_require_fresh_passes_when_current() -> None:
    _generated_state().require_fresh("matches", "suggestions")


def test_require_fresh_raises_when_stale() -> None:
    s = _generated_state()
    s.mark_dependents_stale(changed="resume")
    with pytest.raises(StaleResultError, match="regenerate"):
        s.require_fresh("matches")


def test_require_fresh_ignores_ungenerated_results() -> None:
    """A result that never existed cannot be out of date."""
    _state().require_fresh("matches", "suggestions")


# --- IDs: P-ID-1, P-ID-2, P-ID-3 ---------------------------------------------


def test_ids_are_monotonic_per_prefix() -> None:
    s = _state()
    assert [s.next_id("fact") for _ in range(3)] == ["fact1", "fact2", "fact3"]
    assert s.next_id("sug") == "sug1"


def test_bullet_ids_are_per_entry_and_never_reset() -> None:
    s = _state()
    assert s.next_bullet_id("exp1") == "exp1.b1"
    assert s.next_bullet_id("exp1") == "exp1.b2"
    assert s.next_bullet_id("exp2") == "exp2.b1"
    s.retire_ids("exp1.b2")
    # Never reused, even after the delete (Q1).
    assert s.next_bullet_id("exp1") == "exp1.b3"


@given(ops=st.lists(st.sampled_from(["alloc", "retire"]), min_size=1, max_size=40))
def test_live_ids_never_intersect_retired(ops: list[str]) -> None:
    """P-ID-2, the core PR-1 property, over any operation sequence."""
    s = _state()
    allocated: list[str] = []
    for op in ops:
        if op == "alloc" or not allocated:
            allocated.append(s.next_bullet_id("exp1"))
        else:
            s.retire_ids(allocated.pop())
    assert set(allocated).isdisjoint(s.retired_ids)


@given(n=st.integers(min_value=1, max_value=50))
def test_allocated_ids_are_unique(n: int) -> None:
    """P-ID-1 over any number of allocations."""
    s = _state()
    assert len({s.next_bullet_id("exp1") for _ in range(n)}) == n


def test_retired_ids_are_never_reissued_across_prefixes() -> None:
    s = _state()
    ids = [s.next_id("skl") for _ in range(5)]
    s.retire_ids(*ids)
    assert s.next_id("skl") == "skl6"
    assert s.next_id("skl") not in s.retired_ids


# --- Export gating: S-4, S-5, S-6, FR-904, FR-133 ----------------------------


def test_export_blocked_while_stale() -> None:
    s = _generated_state()
    s.contact = ContactInfo(name="A Student")
    assert s.export_blocked is False
    s.mark_dependents_stale(changed="resume")
    assert s.export_blocked is True


def test_export_blocked_while_name_is_blank() -> None:
    s = _state()
    assert s.export_blocked is True
    assert any("name" in r.lower() for r in s.export_block_reasons())


def test_export_reasons_list_every_cause() -> None:
    s = _generated_state()
    s.mark_dependents_stale(changed="resume")
    reasons = s.export_block_reasons()
    assert len(reasons) == 4  # three stale flags plus the missing name


def test_pending_suggestions_are_a_notice_not_a_block() -> None:
    """S-6 / FR-808."""
    from app.models import Suggestion

    s = _state()
    s.contact = ContactInfo(name="A Student")
    s.suggestions = [
        Suggestion(
            id="sug1",
            original_id="exp1.b1",
            original_text="a",
            proposed_text="b",
            source_ids=["exp1.b1"],
            rationale="r",
        )
    ]
    assert s.pending_suggestion_count == 1
    assert s.export_blocked is False  # a notice, never a block


# --- NFR-101: the read model excludes the writing sample ---------------------


def test_response_omits_writing_sample_even_when_set() -> None:
    s = _state()
    s.writing_sample = "a paragraph the user pasted"
    dumped = s.to_response().model_dump()
    assert "writing_sample" not in dumped
    assert "a paragraph the user pasted" not in str(dumped)


# --- entries and grouping_failed (added 2026-12-16, team's approval) ---------


def test_entries_are_exactly_the_live_headings_in_document_order() -> None:
    """RI-6. Computed server-side so the Move list can never offer a retired heading."""
    session = _state()
    session.resume_items = [
        ResumeItem(
            id="edu1.h", entry_id="edu1", kind="heading", section="education", text="Cornell"
        ),
        ResumeItem(id="edu1.b1", entry_id="edu1", section="education", text="BA, 2025"),
        ResumeItem(id="exp1.h", entry_id="exp1", kind="heading", section="experience", text="Acme"),
        ResumeItem(id="skl1", section="skills", text="Python"),
    ]
    entries = session.entries()
    # The ENTRY id, not the heading item's. The browser sends this value back as
    # `to_entry_id`, which _move() matches against `item.entry_id`. This test
    # asserted "edu1.h" when it was written in Step 0, which is exactly the bug
    # it should have caught -- corrected in Step 8 (2026-12-16).
    assert [e.id for e in entries] == ["edu1", "exp1"]
    assert [e.heading_text for e in entries] == ["Cornell", "Acme"]
    assert [e.section for e in entries] == ["education", "experience"]


def test_entries_is_empty_when_there_are_no_headings() -> None:
    """Every FR-120 fallback case. The UI hides the Move control on exactly this."""
    session = _state()
    session.resume_items = [ResumeItem(id="oth1", section="other", text="A line")]
    assert session.entries() == []
    assert session.to_response().entries == []


def test_grouping_failed_round_trips_through_the_response() -> None:
    session = _state()
    assert session.to_response().grouping_failed is False
    session.grouping_failed = True
    assert session.to_response().grouping_failed is True


def test_grouping_failed_is_not_a_staleness_flag() -> None:
    """It describes how the items were produced, not whether they are current."""
    session = _state()
    session.grouping_failed = True
    assert session.stale_flags.matches is False
    assert session.export_block_reasons() == ["Your name is required before export."]
