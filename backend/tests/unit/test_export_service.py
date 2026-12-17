"""Unit 6 Step 6: the export service (rules B1-B6, F1-F8; EX-7 to EX-11)."""

from __future__ import annotations

import builtins
import copy
import os
import tempfile
import zipfile
from collections.abc import Iterator
from io import BytesIO
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.errors import ExportBlockedError, InvalidInputError
from app.models import Suggestion
from app.services.export import (
    MEDIA_TYPES,
    NO_LETTER_MESSAGE,
    assemble_export_content,
    export_files,
    file_name,
    file_stem,
    package_zip,
)
from app.services.export_layout import letter_lines, resume_lines
from app.store import (
    LETTER_FLAGGED_REASON,
    LETTER_STALE_REASON,
    MATCHES_STALE_REASON,
    NAME_REQUIRED_REASON,
    SUGGESTIONS_STALE_REASON,
    SessionState,
)
from tests.unit.export_fixtures import CONTACT, ITEMS, letter, session
from tests.unit.export_readback import (
    assert_docx_matches,
    assert_pdf_matches,
    docx_paragraphs,
    pdf_text,
)


def flagged(s: SessionState) -> SessionState:
    assert s.cover_letter is not None
    paragraphs = list(s.cover_letter.paragraphs)
    paragraphs[1] = paragraphs[1].model_copy(update={"flags": ["unsupported_number:40%"]})
    s.cover_letter = s.cover_letter.model_copy(update={"paragraphs": paragraphs})
    return s


def suggestion(original: str, status: str, proposed: str) -> Suggestion:
    return Suggestion(id=f"sug-{original}", original_id=original, original_text="x",
                      proposed_text=proposed, source_ids=[original], rationale="r",
                      group="wording", status=status)  # type: ignore[arg-type]  # fmt: skip


def refusal(s: SessionState, contents: str) -> str:
    with pytest.raises(ExportBlockedError) as caught:
        export_files(s, contents, "docx")  # type: ignore[arg-type]
    return caught.value.public_message


# --- B1-B4 -------------------------------------------------------------------------------


def test_no_letter_with_a_letter_option_is_the_b2_message() -> None:
    for contents in ("cover_letter", "both"):
        with pytest.raises(InvalidInputError) as caught:
            export_files(session(), contents, "pdf")  # type: ignore[arg-type]
        assert caught.value.public_message == NO_LETTER_MESSAGE == (
            "There is no cover letter to export. Choose the resume only.")  # fmt: skip


def test_b2_answers_before_b3() -> None:
    with pytest.raises(InvalidInputError):
        export_files(session(name=""), "both", "pdf")


def test_empty_name_refuses_every_export_with_the_exact_message() -> None:
    for contents in ("resume", "cover_letter", "both"):
        assert refusal(session(name="  ", with_letter=True), contents) == NAME_REQUIRED_REASON


def test_stale_matches_and_suggestions_refuse_in_order_with_the_name() -> None:
    s = session(name="", with_letter=True)
    s.mark_generated("matches")
    s.mark_generated("suggestions")
    s.mark_dependents_stale(changed="resume")
    assert refusal(s, "resume") == (
        "Matches are out of date. Suggestions are out of date. "
        "Your name is required before export.")  # fmt: skip
    assert refusal(s, "both") == (
        "Matches are out of date. Suggestions are out of date. "
        "Your name is required before export. Your cover letter is out of date.")  # fmt: skip


@pytest.mark.parametrize("problem", ["stale", "flagged"])
def test_a_letter_problem_blocks_letter_exports_but_not_the_resume(problem: str) -> None:
    s = session(with_letter=True)
    if problem == "stale":
        s.mark_dependents_stale(changed="suggestion_decision")
        reason = LETTER_STALE_REASON
    else:
        flagged(s)
        reason = LETTER_FLAGGED_REASON
    assert refusal(s, "cover_letter") == reason
    assert refusal(s, "both") == reason
    assert export_files(s, "resume", "docx").filename == "Priya_Natarajan_Resume.docx"


def test_pending_suggestions_never_block_and_print_their_original_text() -> None:
    s = session()
    s.suggestions = [suggestion("exp1.b1", "pending", "A rewrite nobody accepted")]
    s.mark_generated("suggestions")
    paragraphs = docx_paragraphs(export_files(s, "resume", "docx").data)
    assert ITEMS[3].text in paragraphs
    assert "A rewrite nobody accepted" not in paragraphs


def test_accepted_and_edited_suggestions_print_their_final_text() -> None:
    s = session()
    s.suggestions = [suggestion("exp1.b1", "accepted", "Accepted rewrite"),
                     suggestion("exp2.b1", "edited", "Edited rewrite"),
                     suggestion("exp1.b2", "rejected", "Rejected rewrite")]  # fmt: skip
    text = pdf_text(export_files(s, "resume", "pdf").data)
    assert "Accepted rewrite" in text and "Edited rewrite" in text
    assert "Rejected rewrite" not in text and "“weekly numbers”" in text


def test_assembled_content_carries_only_what_was_selected() -> None:
    s = session(with_letter=True)
    resume_only = assemble_export_content(s, "resume")
    assert (resume_only.items != [], resume_only.cover_letter) == (True, None)
    letter_only = assemble_export_content(s, "cover_letter")
    assert (letter_only.items, letter_only.cover_letter) == ([], s.cover_letter)


# --- Files -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "stem"),
    [("Priya Natarajan", "Priya_Natarajan"), ("José O'Brien-Lee", "Jose_O_Brien-Lee"),
     ("Øystein Ås", "Oystein_As"), ("  Ana   María  ", "Ana_Maria"), ("李明", ""), ("   ", ""),
     ("Dr. A.-B. Smith, Jr.", "Dr_A_-B_Smith_Jr"), ("A" * 80, "A" * 60)],
)  # fmt: skip
def test_file_stem(name: str, stem: str) -> None:
    assert file_stem(name) == stem


@pytest.mark.parametrize(
    ("contents", "fmt", "expected"),
    [("resume", "docx", "Priya_Natarajan_Resume.docx"),
     ("resume", "pdf", "Priya_Natarajan_Resume.pdf"),
     ("cover_letter", "pdf", "Priya_Natarajan_Cover_Letter.pdf"),
     ("both", "docx", "Priya_Natarajan_Application.zip")],
)  # fmt: skip
def test_file_names_and_media_types(contents: str, fmt: str, expected: str) -> None:
    result = export_files(session(with_letter=True), contents, fmt)  # type: ignore[arg-type]
    assert result.filename == expected
    assert result.media_type == MEDIA_TYPES["zip" if contents == "both" else fmt]


def test_fallback_names_when_nothing_is_left_after_cleaning() -> None:
    s = session(name="李明", with_letter=True)
    assert export_files(s, "resume", "docx").filename == "Resume.docx"
    assert export_files(s, "cover_letter", "docx").filename == "Cover_Letter.docx"
    with zipfile.ZipFile(BytesIO(export_files(s, "both", "docx").data)) as archive:
        assert archive.namelist() == ["Resume.docx", "Cover_Letter.docx"]
    assert export_files(s, "both", "docx").filename == "Application.zip"


def test_a_cjk_name_refuses_pdf_and_returns_no_partial_zip() -> None:
    with pytest.raises(InvalidInputError, match="U\\+674E"):
        export_files(session(name="李明", with_letter=True), "both", "pdf")


@pytest.mark.parametrize("fmt", ["docx", "pdf"])
def test_both_zips_exactly_the_two_documents_and_each_reads_back(fmt: str) -> None:
    s = session(with_letter=True)
    with zipfile.ZipFile(BytesIO(export_files(s, "both", fmt).data)) as archive:  # type: ignore[arg-type]
        names = archive.namelist()
        assert names == [f"Priya_Natarajan_Resume.{fmt}", f"Priya_Natarajan_Cover_Letter.{fmt}"]
        assert all(i.compress_type == zipfile.ZIP_DEFLATED for i in archive.infolist())
        resume, cover = (archive.read(n) for n in names)
    check = assert_pdf_matches if fmt == "pdf" else assert_docx_matches
    check(resume, resume_lines(CONTACT, ITEMS))
    assert s.cover_letter is not None
    check(cover, letter_lines(CONTACT, s.cover_letter))


# --- Properties -------------------------------------------------------------------------


@given(st.booleans(), st.booleans(), st.booleans(),
       st.sampled_from(["none", "clean", "stale", "flagged"]),
       st.sampled_from(["resume", "cover_letter", "both"]),
       st.sampled_from(["docx", "pdf"]))  # fmt: skip
@settings(max_examples=60, deadline=None)
def test_ex7_refused_exactly_when_the_reasons_say(
    named: bool, matches_stale: bool, suggestions_stale: bool, letter_state: str,
    contents: str, fmt: str,
) -> None:  # fmt: skip
    s = session(name="Priya" if named else "", with_letter=letter_state != "none")
    for flag, stale in (("matches", matches_stale), ("suggestions", suggestions_stale)):
        s.mark_generated(flag)  # type: ignore[arg-type]
        if stale:
            s._stale.add(flag)
    if letter_state == "stale":
        s.mark_dependents_stale(changed="confirmed_fact")
    if letter_state == "flagged":
        flagged(s)
    s.suggestions = [suggestion("exp1.b1", "pending", "Pending text")]  # never a reason

    common = [r for r, on in ((MATCHES_STALE_REASON, matches_stale),
                              (SUGGESTIONS_STALE_REASON, suggestions_stale),
                              (NAME_REQUIRED_REASON, not named)) if on]  # fmt: skip
    letter_reasons = {"stale": [LETTER_STALE_REASON], "flagged": [LETTER_FLAGGED_REASON]}.get(
        letter_state, []
    )
    with_letter = contents != "resume"

    if with_letter and letter_state == "none":
        with pytest.raises(InvalidInputError):
            export_files(s, contents, fmt)  # type: ignore[arg-type]
        return
    expected = common + (letter_reasons if with_letter else [])
    if expected:
        with pytest.raises(ExportBlockedError) as caught:
            export_files(s, contents, fmt)  # type: ignore[arg-type]
        assert caught.value.reasons == expected
        assert caught.value.public_message == " ".join(expected)
    else:
        assert export_files(s, contents, fmt).data  # type: ignore[arg-type]


@given(st.text(max_size=120))
def test_ex8_stem_alphabet_never_empty_name_one_stem(name: str) -> None:
    stem = file_stem(name)
    assert all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in stem)
    assert len(stem) <= 60 and not stem.startswith("_") and not stem.endswith("_")
    names = [file_name(stem, label, ext) for label, ext in
             (("Resume", "pdf"), ("Cover_Letter", "pdf"), ("Application", "zip"))]  # fmt: skip
    assert all(n and not n.startswith(".") and "/" not in n and '"' not in n for n in names)
    assert len({n.rsplit("_", 1)[0] if stem else "" for n in names[:1]}) == 1
    assert all(n.startswith(f"{stem}_") for n in names) if stem else names == [
        "Resume.pdf", "Cover_Letter.pdf", "Application.zip"]  # fmt: skip
    assert file_stem(stem) == stem  # cleaning is idempotent


@given(st.dictionaries(st.text(alphabet="abcXYZ_-.", min_size=1, max_size=12), st.binary(),
                       min_size=1, max_size=4))  # fmt: skip
def test_ex9_package_zip_round_trips_names_and_bytes(files: dict[str, bytes]) -> None:
    with zipfile.ZipFile(BytesIO(package_zip(files))) as archive:
        assert archive.namelist() == list(files)
        assert {n: archive.read(n) for n in archive.namelist()} == files


@pytest.fixture
def no_disk_writes(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """EX-10: any file opened for writing, or any temp file, fails the test."""
    attempts: list[str] = []
    real_open, real_os_open = builtins.open, os.open

    def guarded_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if any(flag in mode for flag in "wax+"):
            attempts.append(f"open({file!r}, {mode!r})")
            raise AssertionError(f"export wrote to disk: {file!r}")
        return real_open(file, mode, *args, **kwargs)

    def guarded_os_open(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
            attempts.append(f"os.open({path!r})")
            raise AssertionError(f"export wrote to disk: {path!r}")
        return real_os_open(path, flags, *args, **kwargs)

    def no_temp(*args: Any, **kwargs: Any) -> Any:
        attempts.append("tempfile")
        raise AssertionError("export created a temporary file")

    monkeypatch.setattr(builtins, "open", guarded_open)
    monkeypatch.setattr(os, "open", guarded_os_open)
    for name in ("mkstemp", "mkdtemp", "NamedTemporaryFile", "TemporaryFile",
                 "SpooledTemporaryFile", "TemporaryDirectory"):  # fmt: skip
        monkeypatch.setattr(tempfile, name, no_temp)
    yield attempts


@pytest.mark.parametrize("contents", ["resume", "cover_letter", "both"])
@pytest.mark.parametrize("fmt", ["docx", "pdf"])
def test_ex10_export_writes_nothing_to_disk(
    no_disk_writes: list[str], contents: str, fmt: str
) -> None:
    result = export_files(session(with_letter=True), contents, fmt)  # type: ignore[arg-type]
    assert result.data and no_disk_writes == []


def test_ex10_the_guard_itself_catches_a_write(no_disk_writes: list[str]) -> None:
    """The guard refuses before the file system is touched, so no file is created."""
    with pytest.raises(AssertionError):
        open("never-created-by-this-test.txt", "w")  # noqa: SIM115
    with pytest.raises(AssertionError):
        tempfile.TemporaryFile()  # noqa: SIM115
    assert no_disk_writes


def _snapshot(s: SessionState) -> dict[str, Any]:
    return copy.deepcopy(vars(s))


@settings(max_examples=20, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.sampled_from(["resume", "cover_letter", "both"]), st.sampled_from(["docx", "pdf"]),
       st.booleans())  # fmt: skip
def test_ex11_export_changes_no_session_state(contents: str, fmt: str, blocked: bool) -> None:
    s = session(name="" if blocked else "Priya Natarajan", with_letter=True)
    s.suggestions = [suggestion("exp1.b1", "accepted", "Accepted rewrite")]
    before = _snapshot(s)
    try:
        export_files(s, contents, fmt)  # type: ignore[arg-type]
    except ExportBlockedError:
        assert blocked
    assert _snapshot(s) == before


def test_letter_fixture_is_the_shared_one() -> None:
    assert session(with_letter=True).cover_letter == letter()


# --- 2026-12-17: a multi-line heading prints with " | " in all three places ---


@pytest.mark.parametrize("fmt", ["docx", "pdf"])
def test_a_bar_joined_heading_reads_the_same_in_preview_and_file(fmt: str) -> None:
    """Unit 5 §2.1 (amended 2026-12-17) through Unit 6: the heading the parser
    builds from two lines is the heading the preview shows and the file prints."""
    from app.models import ParsedGrouping, ProposedItem
    from app.services.export_layout import export_preview
    from app.services.grouping import apply_checks, build_entries
    from tests.unit.test_grouping import Ids

    lines = [
        "Data Analyst Intern, Finger Lakes Health Collective",
        "June 2026 - August 2026",
        "Built a dashboard tracking 1,200 patient referrals",
    ]
    grouping = ParsedGrouping(
        items=[
            ProposedItem(lines=[1], section="experience", kind="heading"),
            ProposedItem(lines=[2], section="experience", kind="heading"),
            ProposedItem(lines=[3], section="experience", kind="bullet"),
        ],
        section_title_lines=[],
    )
    s = session()
    s.resume_items = build_entries(apply_checks(grouping, lines).items, ids=Ids())

    preview = export_preview(s.contact, s.resume_items, None).resume
    heading = "Data Analyst Intern, Finger Lakes Health Collective | June 2026 - August 2026"
    assert [line.text for line in preview if line.kind == "entry"] == [heading]
    data = export_files(s, "resume", fmt).data  # type: ignore[arg-type]
    check = assert_pdf_matches if fmt == "pdf" else assert_docx_matches
    check(data, preview)
