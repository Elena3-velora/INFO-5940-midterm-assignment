"""Real PDF and DOCX bytes, built in memory for tests.

Built rather than committed as binaries: a committed .pdf is opaque in review,
and a test that cannot show what it is testing is a test nobody will trust.
Everything here is made up -- no real person's resume.
"""

from __future__ import annotations

import io


def make_pdf(text: str, *, pages: int = 1) -> bytes:
    """A real PDF carrying `text`, one block per page."""
    from fpdf import FPDF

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
