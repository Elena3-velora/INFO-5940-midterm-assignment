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

#: Backstop only. The contact block really ends at the first section heading;
#: this cap exists for a resume that has no headings at all.
_CONTACT_WINDOW_LINES = 10

#: How far down the window a name may be found.
_NAME_SEARCH_LINES = 3

_EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
#: CORRECTED 2026-12-16 (second review): the pattern began `\+?\d`, so it could
#: not start on a bracket. "(607) 555-0199" matched from the 6 and was stored as
#: "607) 555-0199" -- a stray bracket in the user's own contact details, and a
#: field they would have had to retype. The leading group now admits an optional
#: `+`, an optional country digit, separators, and an optional opening bracket,
#: so "+1 (607) 555-0199" is captured whole rather than from its area code.
_PHONE_RE = re.compile(r"\+?\d?[\s.\-]*\(?\d[\d\s().\-]{5,}\d")
_URL_RE = re.compile(r"(?:https?://\S+|(?:www\.)?(?:linkedin\.com|github\.com)/\S+)", re.I)

#: Header lines carry several fields side by side. A whole-line scan can match at
#: most one of them, which is how the first implementation lost the real phone
#: number and then found a date range further down the resume.
#: " - " is deliberately absent: a hyphen is part of phone numbers and of
#: hyphenated place names.
_SEPARATOR_RE = re.compile(r"(\s*[|•·∙▪●◦¦‖]\s*|\t+|\s{3,})")

#: A phone candidate that is really a date. Anchored to the WHOLE segment on
#: purpose: "607-555-2021" must stay a phone number, so adjacency to a 4-digit
#: year cannot be the test.
_YEAR_RANGE_RE = re.compile(
    r"^(?:19|20)\d{2}"
    r"(?:\s*(?:[-–—]|to)\s*(?:(?:19|20)\d{2}|present|current|now))?$",
    re.IGNORECASE,
)

#: PUBLIC since 2026-12-16, same reason as US_STATES.
LOCATION_RE = re.compile(
    r"^(?P<town>[A-Z][A-Za-z.\-' ]*?),\s*"
    r"(?P<rest>[A-Z]{2}(?:\s+\d{5})?|[A-Z][A-Za-z.\- ]+)$"
)

#: Spelled-out US states, so "Ithaca, New York" is a location and
#: "Analyst Intern, Example Co" is not.
#:
#: PUBLIC since 2026-12-16: Unit 5's heading-continuation rule (§2.3) applies
#: the same closed-set test, and duplicating a 51-entry list is how two copies
#: drift apart. A rename only -- no behaviour changed.
US_STATES = frozenset(
    {
        "alabama", "alaska", "arizona", "arkansas", "california", "colorado",
        "connecticut", "delaware", "florida", "georgia", "hawaii", "idaho",
        "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana", "maine",
        "maryland", "massachusetts", "michigan", "minnesota", "mississippi",
        "missouri", "montana", "nebraska", "nevada", "new hampshire", "new jersey",
        "new mexico", "new york", "north carolina", "north dakota", "ohio",
        "oklahoma", "oregon", "pennsylvania", "rhode island", "south carolina",
        "south dakota", "tennessee", "texas", "utah", "vermont", "virginia",
        "washington", "west virginia", "wisconsin", "wyoming",
        "district of columbia", "puerto rico",
    }
)  # fmt: skip

COUNTRIES = frozenset(
    {
        "usa",
        "us",
        "u.s.",
        "u.s.a.",
        "united states",
        "united states of america",
        "canada",
        "mexico",
        "uk",
        "u.k.",
        "united kingdom",
        "england",
        "scotland",
        "wales",
        "ireland",
        "france",
        "germany",
        "spain",
        "italy",
        "portugal",
        "netherlands",
        "belgium",
        "switzerland",
        "austria",
        "sweden",
        "norway",
        "denmark",
        "finland",
        "poland",
        "czech republic",
        "hungary",
        "romania",
        "greece",
        "russia",
        "ukraine",
        "china",
        "india",
        "japan",
        "south korea",
        "korea",
        "taiwan",
        "hong kong",
        "singapore",
        "malaysia",
        "indonesia",
        "thailand",
        "vietnam",
        "philippines",
        "australia",
        "new zealand",
        "brazil",
        "argentina",
        "chile",
        "colombia",
        "peru",
        "israel",
        "turkey",
        "egypt",
        "south africa",
        "nigeria",
        "kenya",
        "ghana",
        "uae",
        "united arab emirates",
        "saudi arabia",
        "qatar",
        "pakistan",
        "bangladesh",
        "sri lanka",
        "nepal",
    }
)

#: Lines that end the contact block. Matched on the letters-only lowercase form,
#: so "EDUCATION", "Education:" and "Education" are one entry.
_HEADING_WORDS = frozenset(
    {
        "education",
        "experience",
        "work experience",
        "professional experience",
        "relevant experience",
        "employment",
        "employment history",
        "skills",
        "technical skills",
        "core skills",
        "projects",
        "project experience",
        "leadership",
        "leadership experience",
        "activities",
        "awards",
        "honors",
        "awards and honors",
        "certifications",
        "publications",
        "summary",
        "professional summary",
        "objective",
        "profile",
        "interests",
        "volunteer",
        "volunteer experience",
        "research",
        "research experience",
        "coursework",
        "relevant coursework",
        "additional",
        "additional information",
        "languages",
        "references",
    }
)

#: Lowercase particles that are legitimate inside a name.
_NAME_PARTICLES = frozenset(
    {"van", "von", "de", "del", "der", "den", "da", "di", "du", "la", "le", "bin", "al", "ter"}
)

_HEADING_MAX_WORDS = 4
_NAME_MAX_WORDS = 5
_PHONE_MIN_DIGITS = 7
_PHONE_MAX_DIGITS = 15


def create_confirmed_fact(
    session: SessionState, *, question: str, answer: str, requirement: str | None = None
) -> ConfirmedFact:
    """Record a user's answer as a verification source (FR-320, FR-330).

    Three things, all of them part of the contract rather than the caller's job:

    1. `answer` is stored byte-identically -- no stripping, no normalisation, no
       rephrasing. The whole point of a confirmed fact is that it is the user's
       own words, so anything that edits it undermines the source it is meant to be.
    2. The fact is appended to `session.facts`, which is what makes its id a live
       source id for verification.
    3. `mark_dependents_stale(changed="confirmed_fact")` runs (FR-903.1). A new
       fact that exists without its dependents marked is precisely the state
       FR-903.1 exists to prevent: a cover letter written before the fact
       existed, presented as current.

    `requirement` is OPTIONAL and defaults to None (Unit 2, decision 4). FR-330
    creates a fact from a flagged suggestion, where there is no requirement at
    all, so requiring it would force that caller to invent one. When it IS given,
    two Unit 2 readers depend on it being an exact text snapshot: the checklist's
    "You confirmed" and already_confirmed().

    Synchronous. Nothing here awaits; it appends to a list and sets flags.
    """
    fact = ConfirmedFact(
        id=session.next_id("fact"),
        question=question,
        answer=answer,
        requirement=requirement,
    )
    session.facts.append(fact)
    session.mark_dependents_stale(changed="confirmed_fact")
    return fact


def _heading_form(text: str) -> str:
    """Letters and single spaces only, lowercased."""
    return re.sub(r"\s+", " ", re.sub(r"[^A-Za-z ]", "", text)).strip().lower()


def _is_section_heading(line: str, *, is_first: bool) -> bool:
    """True if this line ends the contact block."""
    stripped = line.strip()
    if not stripped:
        return False
    if _heading_form(stripped) in _HEADING_WORDS:
        return True
    # The all-capitals test is skipped on the first non-empty line: a name set in
    # capitals is the commonest resume header there is, and reading it as a
    # heading would empty the window.
    if is_first:
        return False
    letters = [c for c in stripped if c.isalpha()]
    return bool(
        letters
        and all(c.isupper() for c in letters)
        and not any(c.isdigit() for c in stripped)
        and len(stripped.split()) <= _HEADING_MAX_WORDS
        and not _EMAIL_RE.search(stripped)
        and not _URL_RE.search(stripped)
    )


def _split_segments(line: str) -> tuple[list[str], list[str]]:
    """Split a line into segments, keeping the separators that joined them.

    Returns (segments, separators) where separators[i] is the text that sat
    immediately before segments[i + 1]. Keeping them is what lets a partially
    consumed line be rebuilt as it was written rather than re-punctuated.
    """
    parts = _SEPARATOR_RE.split(line)
    segments = [parts[i].strip() for i in range(0, len(parts), 2)]
    separators = [parts[i] for i in range(1, len(parts), 2)]
    return segments, separators


def _phone_in(segment: str) -> str | None:
    """A phone number, or None if this segment is a date or an implausible run of digits."""
    if _YEAR_RANGE_RE.match(segment):
        return None
    if _URL_RE.search(segment):
        return None
    match = _PHONE_RE.search(segment)
    if match is None:
        return None
    digits = re.sub(r"\D", "", match.group(0))
    if not _PHONE_MIN_DIGITS <= len(digits) <= _PHONE_MAX_DIGITS:
        return None
    return match.group(0).strip()


def _location_in(segment: str) -> str | None:
    """A "Town, ST" or "Town, Country" segment, or None.

    The closed region list is the point. Without it "Analyst Intern, Example Co"
    is a location, and the line it sits on gets deleted from the resume.
    """
    match = LOCATION_RE.match(segment)
    if match is None:
        return None
    rest = match.group("rest").strip()
    if re.fullmatch(r"[A-Z]{2}(?:\s+\d{5})?", rest):
        return segment
    normalised = re.sub(r"\s+", " ", rest).strip().lower()
    if normalised in US_STATES or normalised in COUNTRIES:
        return segment
    return None


def _looks_like_name(segment: str) -> bool:
    words = segment.split()
    if not 1 <= len(words) <= _NAME_MAX_WORDS:
        return False
    if any(ch.isdigit() for ch in segment):
        return False
    if _heading_form(segment) in _HEADING_WORDS:
        return False
    if not any(ch.isalpha() for ch in segment):
        return False
    for word in words:
        head = word[0]
        if not head.isalpha():
            return False
        if not head.isupper() and word.strip(".,").lower() not in _NAME_PARTICLES:
            return False
    return True


def extract_contact_block(raw_text: str) -> tuple[ContactInfo, str]:
    """Pull the contact block out of raw resume text (FR-132).

    Deterministic by requirement, not by preference. The team's instruction was
    that code must extract the contact block BEFORE any resume text reaches the
    LLM. An LLM-based extractor would require sending the contact block to the
    model, which is exactly what NFR-106 forbids - so order of operations is the
    enforcement mechanism (V-1).

    INVARIANT EC-1: nothing is removed that was not identified as a contact
    field. Removal operates on matched SEGMENTS, never on whole lines and never
    on text that merely sat near a match. A field this misses costs the user one
    typed box (FR-133); a line this eats costs them resume content they cannot
    see is gone. The first implementation failed in the second direction - it
    read "2021 - 2025" as a phone number and "Analyst Intern, Example Co" as a
    location, and deleted both lines.
    """
    lines = raw_text.splitlines()

    # --- 1. Window: stop at the first section heading, or 10 non-empty lines ---
    window: list[int] = []
    seen_nonempty = False
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        if _is_section_heading(line, is_first=not seen_nonempty):
            break
        seen_nonempty = True
        window.append(index)
        if len(window) == _CONTACT_WINDOW_LINES:
            break

    # --- 2. Segments -------------------------------------------------------
    segments: dict[int, list[str]] = {}
    separators: dict[int, list[str]] = {}
    for index in window:
        segments[index], separators[index] = _split_segments(lines[index])

    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[str] = []
    #: line index -> positions of the segments that yielded a field
    consumed: dict[int, set[int]] = {index: set() for index in window}

    # --- 3. Fields: every segment, every hit -------------------------------
    for index in window:
        for position, segment in enumerate(segments[index]):
            if not segment:
                continue
            hit = False
            if email is None and (match := _EMAIL_RE.search(segment)):
                email = match.group(0)
                hit = True
            if found_links := [m.group(0) for m in _URL_RE.finditer(segment)]:
                links.extend(found_links)
                hit = True
            if phone is None and (found_phone := _phone_in(segment)) is not None:
                phone = found_phone
                hit = True
            if location is None and (found_location := _location_in(segment)) is not None:
                location = found_location
                hit = True
            if hit:
                consumed[index].add(position)

    # The name is the first unconsumed segment of the first window line that has
    # one, within the first few lines. Sharing a line with the email and phone no
    # longer hides it - which is how "EDUCATION" became the name before.
    name = ""
    for index in window[:_NAME_SEARCH_LINES]:
        leftover = [
            (position, segment)
            for position, segment in enumerate(segments[index])
            if position not in consumed[index] and segment
        ]
        if not leftover:
            continue
        position, candidate = leftover[0]
        if _looks_like_name(candidate):
            name = candidate
            consumed[index].add(position)
        break

    # --- 5. Rebuild: only consumed segments disappear -----------------------
    rebuilt: list[str] = []
    for index, line in enumerate(lines):
        if index not in consumed:
            rebuilt.append(line)
            continue
        kept = [p for p in range(len(segments[index])) if p not in consumed[index]]
        if not kept:
            continue  # every segment was a contact field; the line is gone
        if len(kept) == len(segments[index]):
            rebuilt.append(line)  # nothing matched here; keep it verbatim
            continue
        out = segments[index][kept[0]]
        for position in kept[1:]:
            out += separators[index][position - 1] + segments[index][position]
        rebuilt.append(out)

    contact = ContactInfo(name=name, email=email, phone=phone, location=location, links=links)
    return contact, "\n".join(rebuilt)


def build_final_resume_content(session: SessionState) -> list[ResumeItem]:
    """Assemble the "final resume content" defined term (requirements.md section 5).

    Per item, in the ORIGINAL PARSED ORDER (FR-412, FR-701, FR-805):

        heading                         -> unchanged
        latest suggestion accepted/edited -> the proposed text
        rejected, pending, or none      -> the item's original text

    The parameter is the session, not a list of items: the rule above cannot be
    evaluated without `session.suggestions`. The first implementation took
    `list[ResumeItem]` and returned it unchanged, which silently exported the
    user's original resume no matter what they had accepted.

    NOT in accepted-bullet order: bullet reordering was cut on 2026-12-16
    (FR-501 to FR-505), so there is no accepted order to sort by.
    """
    latest: dict[str, str] = {}
    for suggestion in session.suggestions:
        if suggestion.status in ("accepted", "edited"):
            latest[suggestion.original_id] = suggestion.proposed_text
        else:
            # A later rejection or reset overrides an earlier acceptance of the
            # same bullet: last decision wins, per "latest suggestion".
            latest.pop(suggestion.original_id, None)

    final: list[ResumeItem] = []
    for item in session.resume_items:
        text = latest.get(item.id) if item.kind != "heading" else None
        final.append(item if text is None else item.model_copy(update={"text": text}))
    return final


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
