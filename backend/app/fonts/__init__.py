"""The one bundled font (Unit 6 D-1, FR-806). See README.md for source and hashes.

Reading these files is the export's only file access (business-rules F1).
"""

from __future__ import annotations

from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent

#: The name both formats use: the PDF registers it, the DOCX names it on every run.
FONT_FAMILY = "Liberation Sans"
REGULAR_FONT = FONT_DIR / "LiberationSans-Regular.ttf"
BOLD_FONT = FONT_DIR / "LiberationSans-Bold.ttf"
LICENSE_FILE = FONT_DIR / "LICENSE"
