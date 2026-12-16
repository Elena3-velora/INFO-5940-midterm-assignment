"""Real PDF and DOCX bytes, built in memory for tests.

Built rather than committed as binaries: a committed .pdf is opaque in review,
and a test that cannot show what it is testing is a test nobody will trust.
Everything here is made up -- no real person's resume.
"""

from __future__ import annotations

import io

#: fpdf2's core fonts encode latin-1 only, so typographic characters a real
#: resume contains must be mapped before they reach the page. This is a property
#: of the test FIXTURE, not of extraction: pdfplumber reads whatever is there.
_LATIN1 = str.maketrans(
    {
        "\u2022": "\u00b7",
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u25aa": "\u00b7",
        "\u25cf": "\u00b7",
        "\u25e6": "\u00b7",
    }
)


def make_pdf(text: str, *, pages: int = 1) -> bytes:
    """A real PDF carrying `text`, one block per page."""
    from fpdf import FPDF

    text = text.translate(_LATIN1)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=False)
    for _ in range(pages):
        pdf.add_page()
        pdf.set_font("Helvetica", size=10)
        for line in text.splitlines():
            # Latin-1 is fpdf2's core-font encoding; the sample is ASCII.
            pdf.cell(0, 5, line[:95], new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def make_docx(text: str) -> bytes:
    """A real DOCX carrying `text`, one paragraph per line."""
    import docx

    document = docx.Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
