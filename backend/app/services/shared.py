"""Cross-slice shared logic (components.md, per Q3).

Houses the capabilities more than one slice needs, so no slice imports another
slice's module.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from app.models import ConfirmedFact, ContactInfo, ResumeItem, StyleChoice

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from app.store import SessionState

#: Contact blocks sit at the top of every ATS resume.
_CONTACT_WINDOW_LINES = 10

_EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().\-]{6,}\d)")
_URL_RE = re.compile(r"(?:https?://\S+|(?:www\.)?(?:linkedin\.com|github\.com)/\S+)", re.I)
_LOCATION_RE = re.compile(r"^[A-Z][A-Za-z.\- ]+,\s*(?:[A-Z]{2}|[A-Z][A-Za-z.\- ]+)$")


def create_confirmed_fact(fact_id: str, question: str, answer: str) -> ConfirmedFact:
    """Store a user's answer verbatim (FR-320).

    `answer` is stored byte-identically: no stripping, no normalisation, no
    rephrasing. The whole point of a confirmed fact is that it is the user's own
    words, so anything that edits it undermines the source it is meant to be.
    """
    return ConfirmedFact(id=fact_id, question=question, answer=answer)


def extract_contact_block(raw_text: str) -> tuple[ContactInfo, str]:
    """Pull the contact block out of raw resume text (FR-132).

    Deterministic by requirement, not by preference. The team's instruction was
    that code must extract the contact block BEFORE any resume text reaches the
    LLM. An LLM-based extractor would require sending the contact block to the
    model, which is exactly what NFR-106 forbids - so order of operations is the
    enforcement mechanism (V-1).

    The heuristic will sometimes be wrong. That is designed for, not against:
    FR-133 puts every field in an editable panel, pre-filled where extraction
    succeeded and blank where it failed. The cost of a miss is a field the user
    types; the cost of using an LLM here would be a privacy rule that cannot hold.
    """
    lines = raw_text.splitlines()
    # Index the first N non-empty lines - the window the scan is confined to.
    window: list[int] = []
    for index, line in enumerate(lines):
        if line.strip():
            window.append(index)
        if len(window) == _CONTACT_WINDOW_LINES:
            break

    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[str] = []
    consumed: set[int] = set()

    for index in window:
        line = lines[index].strip()
        matched = False

        if email is None and (m := _EMAIL_RE.search(line)):
            email = m.group(0)
            matched = True
        for m in _URL_RE.finditer(line):
            links.append(m.group(0))
            matched = True
        # Check the phone last and only on a line that is not already a URL: a
        # LinkedIn path full of digits would otherwise read as a phone number.
        if phone is None and not _URL_RE.search(line) and (m := _PHONE_RE.search(line)):
            phone = m.group(0).strip()
            matched = True
        if location is None and _LOCATION_RE.match(line):
            location = line
            matched = True

        if matched:
            consumed.add(index)

    # The name is the first window line with no contact field and no digits.
    name = ""
    for index in window:
        line = lines[index].strip()
        if index in consumed or any(ch.isdigit() for ch in line):
            continue
        if _EMAIL_RE.search(line) or _URL_RE.search(line):
            continue
        name = line
        consumed.add(index)
        break

    remaining = "\n".join(line for i, line in enumerate(lines) if i not in consumed)
    contact = ContactInfo(name=name, email=email, phone=phone, location=location, links=links)
    return contact, remaining


def build_final_resume_content(items: list[ResumeItem]) -> list[ResumeItem]:
    """Return the items to export, in their original parsed order.

    NOT in accepted-bullet order: bullet reordering was cut on 2026-12-16
    (FR-501 to FR-505), so there is no accepted order to sort by. This docstring
    is the corrected one - the first version still said "in accepted bullet
    order", a straggler the reordering-cut sweep missed.
    """
    return list(items)


def get_style_context(session: SessionState) -> tuple[StyleChoice, str | None]:
    """Return (style, writing_sample) for prompt construction (FR-601 to FR-604).

    Used by Suggestions & Verification and by Cover Letter.

    The sample is returned ONLY for keep_my_voice (V-7). Returning it for every
    style would quietly send the user's writing to the model on requests where
    they never asked for voice matching.
    """
    style = session.style or StyleChoice.natural
    if style is not StyleChoice.keep_my_voice:
        return style, None
    return style, session.writing_sample
