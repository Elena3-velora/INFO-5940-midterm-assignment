"""Unit 6 Step 3: characters that cannot be written (rules C1, C2; EX-5, EX-6; FR-809)."""

from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.errors import InvalidInputError
from app.fonts import BOLD_FONT
from app.models import DocLine
from app.services import export_render
from app.services.export_render import (
    character_message,
    check_characters,
    unshowable_characters,
)
from tests.unit.export_fixtures import FONT_ALPHABET, LETTER_LINES, RESUME_LINES


def name(text: str) -> DocLine:
    return DocLine(kind="name", text=text)


def bullet(text: str) -> DocLine:
    return DocLine(kind="bullet", text=text)


# --- C1: PDF ----------------------------------------------------------------------------


def test_the_samples_have_nothing_unwritable_in_either_format() -> None:
    for fmt in ("pdf", "docx"):
        assert character_message(RESUME_LINES, fmt) is None
        assert character_message(LETTER_LINES, fmt) is None


def test_a_cjk_name_is_refused_for_pdf_with_the_exact_message() -> None:
    lines = [name("李明"), *RESUME_LINES[1:]]
    assert character_message(lines, "pdf") == (
        'The PDF font cannot show "李" (U+674E), "明" (U+660E) in "李明". '
        "Please export as DOCX instead."
    )
    with pytest.raises(InvalidInputError) as caught:
        check_characters(lines, "pdf")
    assert caught.value.public_message == character_message(lines, "pdf")


def test_the_same_name_is_fine_for_docx() -> None:
    assert character_message([name("李明"), *RESUME_LINES[1:]], "docx") is None
    check_characters([name("李明")], "docx")


def test_four_characters_name_three_and_one_more() -> None:
    message = character_message([bullet("一二三四 x")], "pdf")
    assert message == (
        'The PDF font cannot show "一" (U+4E00), "二" (U+4E8C), "三" (U+4E09) and 1 more '
        'in "一二三四 x". Please export as DOCX instead.'
    )


def test_an_invisible_character_is_named_by_code_point_and_left_out_of_the_quote() -> None:
    assert character_message([bullet("Built⁠ dashboards")], "pdf") == (
        'The PDF font cannot show U+2060 in "Built dashboards". Please export as DOCX instead.'
    )


def test_the_quote_is_the_first_line_holding_the_first_character_cut_at_30() -> None:
    lines = [bullet("Fine line"), bullet("A" * 40 + " 中"), bullet("Another 中")]
    assert character_message(lines, "pdf") == (
        f'The PDF font cannot show "中" (U+4E2D) in "{"A" * 30}…". Please export as DOCX instead.'
    )


def test_ordinary_space_is_exempt_but_a_tab_is_not() -> None:
    assert unshowable_characters([bullet("a b")], "pdf") == []
    assert unshowable_characters([bullet("a\tb")], "pdf") == ["\t"]


def test_a_character_missing_only_from_the_bold_face_is_caught_on_a_bold_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The two real faces have identical maps, so the bold map is reduced here."""
    real = export_render._codepoints

    def reduced(path: Path) -> frozenset[int]:
        cmap = real(path)
        return cmap - {ord("é")} if path == BOLD_FONT else cmap

    monkeypatch.setattr(export_render, "_codepoints", reduced)
    assert unshowable_characters([bullet("café")], "pdf") == []
    assert unshowable_characters([DocLine(kind="entry", text="Café Lumière")], "pdf") == ["é"]
    assert unshowable_characters([name("José")], "pdf") == ["é"]


# --- C2: DOCX ---------------------------------------------------------------------------


def test_a_form_feed_in_a_bullet_is_refused_for_docx_with_the_exact_message() -> None:
    lines = [bullet("Helped with SQL queries\x0cto pull applicant numbers")]
    assert character_message(lines, "docx") == (
        'There is a hidden control character (U+000C) in "Helped with SQL queriesto pull…". '
        "Please remove it on the resume review step."
    )


def test_two_control_characters_use_the_plural() -> None:
    assert character_message([bullet("a\x01b\x0bc")], "docx") == (
        'There are hidden control characters (U+0001, U+000B) in "abc". '
        "Please remove them on the resume review step."
    )


def test_a_control_character_in_a_letter_paragraph_points_to_the_letter_step() -> None:
    lines = [DocLine(kind="paragraph", text="I would\x08 welcome the chance.")]
    assert character_message(lines, "docx") == (
        'There is a hidden control character (U+0008) in "I would welcome the chance.". '
        "Please remove it on the cover letter step."
    )


def test_tab_and_newline_are_allowed_in_docx() -> None:
    assert unshowable_characters([bullet("a\tb\nc")], "docx") == []


# --- Properties -------------------------------------------------------------------------

outside_font = st.characters(min_codepoint=0x4E00, max_codepoint=0x9FFF)
xml_invalid = st.sampled_from(sorted(export_render._XML_INVALID - set(range(0xD800, 0xE000))))
safe = st.text(alphabet=FONT_ALPHABET, max_size=30)


@given(safe, outside_font, safe, st.sampled_from(["name", "bullet", "paragraph", "line"]))
def test_ex5_a_character_outside_the_font_always_refuses_pdf(
    before: str, bad: str, after: str, kind: str
) -> None:
    lines = [*RESUME_LINES, DocLine(kind=kind, text=before + bad + after)]  # type: ignore[arg-type]
    assert unshowable_characters(lines, "pdf") == [bad]
    with pytest.raises(InvalidInputError) as caught:
        check_characters(lines, "pdf")
    assert f"(U+{ord(bad):04X})" in caught.value.public_message
    assert caught.value.public_message.endswith("Please export as DOCX instead.")


@given(safe, xml_invalid.map(chr), safe)
def test_ex6_an_xml_invalid_character_always_refuses_docx(
    before: str, bad: str, after: str
) -> None:
    lines = [*RESUME_LINES, bullet(before + bad + after)]
    assert unshowable_characters(lines, "docx") == [bad]
    with pytest.raises(InvalidInputError) as caught:
        check_characters(lines, "docx")
    assert f"(U+{ord(bad):04X})" in caught.value.public_message


@given(st.lists(st.text(alphabet=FONT_ALPHABET + [" "], min_size=1, max_size=60), max_size=8))
def test_font_alphabet_text_is_always_writable_in_both(texts: list[str]) -> None:
    lines = [bullet(t) for t in texts]
    assert character_message(lines, "pdf") is None
    assert character_message(lines, "docx") is None
