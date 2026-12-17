"""Export layout: the lines a document prints (Unit 6, domain-entities §4, rules L1-L5).

Pure functions. The DOCX and PDF renderers draw exactly these lines, the step 9
preview shows them, and the read-back tests compare each file against them
(D-9, EX-12): one layout rule, three consumers, so the preview cannot drift from
the file.
"""

from __future__ import annotations

from app.models import ContactInfo, CoverLetter, DocLine, ExportPreview, ResumeItem, Section

#: Decision 2 / FR-803: fixed order, then "Additional" for the `other` section so no
#: line is ever lost.
SECTION_ORDER: tuple[tuple[Section, str], ...] = (
    ("education", "Education"),
    ("experience", "Experience"),
    ("project", "Projects"),
    ("skills", "Skills"),
    ("other", "Additional"),
)

CONTACT_SEPARATOR = " | "


def _clean(value: str | None) -> str:
    return (value or "").strip()


def contact_line(contact: ContactInfo) -> str | None:
    """L5 / D-4: email, phone, location, links; only what is set; None if nothing is."""
    parts = [_clean(contact.email), _clean(contact.phone), _clean(contact.location)]
    parts += [_clean(link) for link in contact.links]
    present = [p for p in parts if p]
    return CONTACT_SEPARATOR.join(present) if present else None


def _header(contact: ContactInfo) -> list[DocLine]:
    lines: list[DocLine] = []
    if contact.has_name:
        lines.append(DocLine(kind="name", text=contact.name.strip()))
    contact_text = contact_line(contact)
    if contact_text is not None:
        lines.append(DocLine(kind="contact", text=contact_text))
    return lines


def _item_line(item: ResumeItem) -> DocLine:
    """L2, L3: heading -> bold entry; entry-less skills bullet -> plain line; else bullet."""
    if item.kind == "heading":
        return DocLine(kind="entry", text=item.text)
    if item.section == "skills" and item.entry_id is None:
        return DocLine(kind="line", text=item.text)
    return DocLine(kind="bullet", text=item.text)


def resume_lines(contact: ContactInfo, items: list[ResumeItem]) -> list[DocLine]:
    """L1: header, then each non-empty section in SECTION_ORDER, items in document order.

    `items` is build_final_resume_content(session) (FR-805). Grouping by section keeps
    document order inside each section because the filter preserves it (EX-1).
    """
    lines = _header(contact)
    for section, title in SECTION_ORDER:
        in_section = [item for item in items if item.section == section]
        if not in_section:
            continue
        lines.append(DocLine(kind="section", text=title))
        lines.extend(_item_line(item) for item in in_section)
    return lines


def letter_lines(contact: ContactInfo, letter: CoverLetter) -> list[DocLine]:
    """L4 / decision 3: header, greeting, paragraphs, closing, name. No date, no
    recipient address, no placeholder. The name is omitted, never replaced by a
    placeholder, while it is empty -- export is blocked then anyway (FR-133)."""
    lines = _header(contact)
    lines.append(DocLine(kind="line", text=letter.greeting))
    lines.extend(DocLine(kind="paragraph", text=p.text) for p in letter.paragraphs)
    lines.append(DocLine(kind="line", text=letter.closing))
    if contact.has_name:
        lines.append(DocLine(kind="line", text=contact.name.strip()))
    return lines


def export_preview(
    contact: ContactInfo, items: list[ResumeItem], letter: CoverLetter | None
) -> ExportPreview:
    """The step 9 preview: the same lines the renderers draw (EX-12)."""
    return ExportPreview(
        resume=resume_lines(contact, items),
        cover_letter=letter_lines(contact, letter) if letter is not None else None,
    )
