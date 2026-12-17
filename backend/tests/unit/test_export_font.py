"""Step 0: the bundled font covers what decision 4 requires, and ships with its licence."""

from __future__ import annotations

import pytest
from fontTools.ttLib import TTFont

from app.fonts import BOLD_FONT, FONT_FAMILY, LICENSE_FILE, REGULAR_FONT

#: Decision 4: accented letters, curly quotes, dashes and bullets. Latin-1 letters and Latin
#: Extended-A cover the accented names of most European languages (e.g. Ł, Ő, Š, ğ).
REQUIRED = (
    [chr(c) for c in range(0x20, 0x7F)]
    + [chr(c) for c in range(0xA0, 0x100)]
    + [chr(c) for c in range(0x100, 0x180)]
    + list("‘’“”–—•…")
)


@pytest.mark.parametrize("path", [REGULAR_FONT, BOLD_FONT], ids=["regular", "bold"])
def test_face_covers_every_required_character(path):
    cmap = TTFont(path).getBestCmap()
    missing = [f"U+{ord(c):04X}" for c in REQUIRED if ord(c) not in cmap]
    assert missing == []


@pytest.mark.parametrize(
    ("path", "subfamily"), [(REGULAR_FONT, "Regular"), (BOLD_FONT, "Bold")], ids=["regular", "bold"]
)
def test_faces_are_the_named_family(path, subfamily):
    names = TTFont(path)["name"]
    assert names.getDebugName(1) == FONT_FAMILY
    assert names.getDebugName(2) == subfamily


def test_licence_is_the_ofl_and_ships_with_the_font():
    text = LICENSE_FILE.read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in text
    assert "Reserved Font Name Liberation" in text
