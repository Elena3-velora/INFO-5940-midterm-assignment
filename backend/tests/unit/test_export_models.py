"""Unit 6 Step 1: export models, the split block reasons (F2), and EXPORT_BLOCKED."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import get_args

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import BaseModel, ValidationError

from app.errors import ExportBlockedError
from app.models import (
    ContactInfo,
    CoverLetter,
    CoverLetterParagraph,
    DocLine,
    ExportContent,
    ExportPreview,
    ExportRequest,
    LineKind,
    SessionStateResponse,
)
from app.store import (
    LETTER_FLAGGED_REASON,
    LETTER_STALE_REASON,
    MATCHES_STALE_REASON,
    NAME_REQUIRED_REASON,
    SUGGESTIONS_STALE_REASON,
    SessionState,
)


def _round_trips(m: BaseModel) -> None:
    assert type(m)(**m.model_dump()) == m
    assert type(m).model_validate_json(m.model_dump_json()) == m


def _session(*, name: str = "Priya Natarajan") -> SessionState:
    s = SessionState(session_id="s", last_touched=datetime.now(UTC))
    s.contact = ContactInfo(name=name)
    return s


def _letter(*, flagged: bool = False) -> CoverLetter:
    flags = ["unsupported_number:40%"] if flagged else []
    return CoverLetter(
        paragraphs=[
            CoverLetterParagraph(id="para1", text="One."),
            CoverLetterParagraph(id="para2", text="Two.", flags=flags),
            CoverLetterParagraph(id="para3", text="Three."),
        ]
    )


# --- Models ---------------------------------------------------------------------------

lines = st.builds(DocLine, kind=st.sampled_from(get_args(LineKind)), text=st.text(max_size=80))


@given(st.lists(lines, max_size=12), st.none() | st.lists(lines, max_size=8))
def test_preview_round_trips(resume: list[DocLine], letter: list[DocLine] | None) -> None:
    _round_trips(ExportPreview(resume=resume, cover_letter=letter))


def test_line_kinds_are_exactly_the_seven_of_the_design() -> None:
    assert set(get_args(LineKind)) == {
        "name", "contact", "section", "entry", "bullet", "line", "paragraph"}  # fmt: skip


@pytest.mark.parametrize("contents", ["resume", "cover_letter", "both"])
@pytest.mark.parametrize("fmt", ["docx", "pdf"])
def test_export_request_accepts_the_six_choices(contents: str, fmt: str) -> None:
    request = ExportRequest.model_validate({"contents": contents, "format": fmt})
    assert (request.contents, request.format) == (contents, fmt)


@pytest.mark.parametrize(
    "body",
    [{"contents": "letter", "format": "pdf"}, {"contents": "resume", "format": "txt"},
     {"contents": "resume"}, {"format": "pdf"}, {}],
)  # fmt: skip
def test_export_request_rejects_anything_else(body: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        ExportRequest.model_validate(body)


def test_pending_count_is_gone_from_export_content() -> None:
    """F8: nothing read it; the notice is the screen's."""
    assert "pending_suggestion_count" not in ExportContent.model_fields


def test_response_carries_what_step_9_reads() -> None:
    fields = SessionStateResponse.model_fields
    for name in ("export_blocked", "export_block_reasons", "letter_export_block_reasons",
                 "export_preview", "suggestions", "cover_letter", "contact"):  # fmt: skip
        assert name in fields, name


# --- EXPORT_BLOCKED (decision 6, FR-810) -----------------------------------------------


def test_export_blocked_error_is_409_with_the_reasons_joined() -> None:
    error = ExportBlockedError([MATCHES_STALE_REASON, NAME_REQUIRED_REASON])
    assert (error.code, error.http_status) == ("EXPORT_BLOCKED", 409)
    assert error.public_message == "Matches are out of date. Your name is required before export."
    assert error.reasons == [MATCHES_STALE_REASON, NAME_REQUIRED_REASON]


def test_reason_texts_are_the_designs_word_for_word() -> None:
    assert [MATCHES_STALE_REASON, SUGGESTIONS_STALE_REASON, NAME_REQUIRED_REASON,
            LETTER_STALE_REASON, LETTER_FLAGGED_REASON] == [
        "Matches are out of date.",
        "Suggestions are out of date.",
        "Your name is required before export.",
        "Your cover letter is out of date.",
        "Your cover letter has warnings to resolve.",
    ]  # fmt: skip


# --- The split (F2) ---------------------------------------------------------------------


def test_a_stale_letter_blocks_only_letter_exports() -> None:
    s = _session()
    s.cover_letter = _letter()
    s.mark_generated("cover_letter")
    s.mark_dependents_stale(changed="suggestion_decision")
    assert s.export_block_reasons() == []
    assert s.export_blocked is False
    assert s.letter_export_block_reasons() == [LETTER_STALE_REASON]


def test_a_stale_and_flagged_letter_lists_both_in_order() -> None:
    s = _session()
    s.cover_letter = _letter(flagged=True)
    s.mark_generated("cover_letter")
    s.mark_dependents_stale(changed="confirmed_fact")
    assert s.letter_export_block_reasons() == [LETTER_STALE_REASON, LETTER_FLAGGED_REASON]


def test_common_reasons_come_in_the_designs_order() -> None:
    s = _session(name="  ")
    for flag in ("matches", "suggestions"):
        s.mark_generated(flag)  # type: ignore[arg-type]
    s.mark_dependents_stale(changed="requirements")
    assert s.export_block_reasons() == [
        MATCHES_STALE_REASON, SUGGESTIONS_STALE_REASON, NAME_REQUIRED_REASON]  # fmt: skip


def test_the_response_carries_both_lists() -> None:
    s = _session(name="")
    s.cover_letter = _letter(flagged=True)
    response = s.to_response()
    assert response.export_block_reasons == [NAME_REQUIRED_REASON]
    assert response.letter_export_block_reasons == [LETTER_FLAGGED_REASON]
    assert response.export_blocked is True


def test_no_letter_means_no_letter_reasons() -> None:
    assert _session().letter_export_block_reasons() == []
