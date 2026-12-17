"""Section titles and entry construction (business-logic-model.md §2.1-§2.2).

Pure functions, no LLM and no session. Everything here runs on the model's
output to decide what is a section title and which heading each bullet belongs
to, so each rule can be tested on a literal rather than through a mocked call.

The closed vocabulary in SECTION_WORDS/QUALIFIERS is the correction the team
required on 2026-12-16. The first version of C4 tested "at most 5 words and no
digit", which accepts both "Python, SQL" and "Analyst Intern, Example Co" --
and a line wrongly called a section title is removed from the resume. Both are
required tests in business-rules.md §2.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

from app.models.parsing import ParsedGrouping
from app.models.resume import ItemKind, ResumeItem, Section
from app.services.shared import COUNTRIES, LOCATION_RE, US_STATES

# business-logic-model.md §2.1, verbatim.
SECTION_WORDS: frozenset[str] = frozenset(
    {
        "education",
        "experience",
        "employment",
        "history",
        "projects",
        "project",
        "skills",
        "skill",
        "leadership",
        "activities",
        "awards",
        "honors",
        "honours",
        "certifications",
        "certification",
        "publications",
        "summary",
        "objective",
        "profile",
        "interests",
        "volunteer",
        "volunteering",
        "research",
        "coursework",
        "languages",
        "references",
        "affiliations",
        "training",
        "qualifications",
        "achievements",
        "extracurricular",
        "involvement",
    }
)

QUALIFIERS: frozenset[str] = frozenset(
    {
        "relevant",
        "selected",
        "technical",
        "professional",
        "additional",
        "other",
        "core",
        "key",
        "work",
        "personal",
        "academic",
        "and",
    }
)

#: Section prefix per label (domain-entities.md §7).
SECTION_PREFIX: dict[Section, str] = {
    "education": "edu",
    "experience": "exp",
    "project": "prj",
    "skills": "skl",
    "other": "oth",
}

# Words are letters only: "Honors," and "Honors" are one word, and "Awards &
# Honors" splits on the ampersand rather than carrying it into a lookup that
# would then fail.
_WORD_RE = re.compile(r"[A-Za-z]+")

#: Month names, so "June 2026 - August 2026" is recognised as a date range.
#: Foundation's _YEAR_RANGE_RE covers bare years only ("2021 - 2025"), which is
#: all the contact extractor needed.
_MONTHS = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?"
    r"|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
    r"|spring|summer|fall|autumn|winter"
)
_YEAR = r"(?:19|20)\d{2}"
_DATE_POINT = rf"(?:(?:{_MONTHS})\.?\s+)?{_YEAR}|(?:{_MONTHS})\.?\s+{_YEAR}"
_OPEN_END = r"present|current|now|ongoing|date"

#: Location lines with no comma. A closed set, like everything else that can
#: absorb a line into a heading -- an open test would eat the user's content.
_BARE_LOCATIONS = frozenset({"remote", "hybrid", "on-site", "onsite", "in person", "in-person"})

#: A whole line that is nothing but a date or a date range (§2.3).
_DATE_ONLY_RE = re.compile(
    rf"^\(?\s*(?:{_DATE_POINT})"
    rf"(?:\s*(?:[-–—]|to|until)\s*(?:(?:{_DATE_POINT})|(?:{_OPEN_END})))?"
    rf"\s*\)?[.,;]?$",
    re.IGNORECASE,
)

#: Leading bullet marks stripped from an item's first line (§2.1, text assembly).
_BULLET_RE = re.compile(r"^\s*(?:[•·∙▪●◦*\-–—]+|\d+[.)])\s+")
_WHITESPACE_RE = re.compile(r"\s+")


def is_section_title(line: str) -> bool:
    """C4: is `line` a section title?

    True only if the line has at least one word, every word is in the closed
    vocabulary, and at least one is a SECTION word. The second condition is what
    rejects "Analyst Intern, Example Co"; the third is what rejects "Relevant
    Additional", which is two qualifiers and names no section.
    """
    words = [w.lower() for w in _WORD_RE.findall(line)]
    if not words:
        return False
    # A section title is a label, not a sentence: any word outside the
    # vocabulary means this is the user's own content.
    if any(w not in SECTION_WORDS and w not in QUALIFIERS for w in words):
        return False
    return any(w in SECTION_WORDS for w in words)


def strip_bullet_mark(line: str) -> str:
    """Remove one leading bullet mark or list number. Nothing else changes.

    A line that is NOTHING BUT a mark ("- ", "1. ") is returned unchanged.
    Stripping it would leave empty text, which fails ResumeItem's RI-5 validator
    at commit -- a 500 on a resume that happens to contain a stray bullet. The
    mark is then that line's whole content; the user sees it and can delete it,
    which is what C5 is for.
    """
    stripped = _BULLET_RE.sub("", line, count=1)
    return line if not stripped.strip() else stripped


def assemble_text(lines: list[str]) -> str:
    """Join an item's lines in order (§2.1, text assembly).

    Strips the bullet mark from the FIRST line only -- a dash inside line two of
    a wrapped bullet is the user's own punctuation -- then joins with a single
    space and collapses whitespace runs. The result is still, word for word, the
    resume's own text.
    """
    if not lines:
        return ""
    parts = [strip_bullet_mark(lines[0]), *lines[1:]]
    return _WHITESPACE_RE.sub(" ", " ".join(parts)).strip()


HEADING_SEPARATOR = " | "


def assemble_heading_text(lines: list[str]) -> str:
    """Join a heading's lines with " | " (§2.1, amended 2026-12-17).

    A heading's lines are separate labels -- employer, job title, dates,
    location -- so a plain space printed them as one run-on. Each line is
    assembled as `assemble_text` would (bullet mark stripped from the first,
    whitespace collapsed) and empty lines are skipped, so the words are the
    resume's own and the only added characters are the separators.
    """
    if not lines:
        return ""
    # The bullet mark comes off the FIRST line only, exactly as assemble_text.
    parts = [assemble_text([lines[0]])]
    parts += [_WHITESPACE_RE.sub(" ", line).strip() for line in lines[1:]]
    return HEADING_SEPARATOR.join(part for part in parts if part)


def assemble_item_text(lines: list[str], kind: str) -> str:
    """A heading joins its lines with " | "; a bullet with one space (§2.1)."""
    return assemble_heading_text(lines) if kind == "heading" else assemble_text(lines)


def is_date_only(text: str) -> bool:
    """§2.3: is this line nothing but a date or a date range?

    "June 2026 - August 2026" yes; "Promoted June 2026" no. A line that says
    anything beyond the date is never absorbed into a heading, because absorbing
    it would move real content into a label.
    """
    return bool(_DATE_ONLY_RE.match(text.strip()))


def is_location_only(text: str) -> bool:
    """§2.3: is this line nothing but a place?

    Applies Foundation's own test -- the one extract_contact_block() uses -- so
    "Ithaca, NY" and "Ithaca, New York" are locations while "Analyst Intern,
    Example Co" is not. The closed set of states and countries is the same
    defence as C4's vocabulary, for the same reason: an open test would absorb
    the user's content into a heading label.
    """
    stripped = text.strip().rstrip(".,;")
    if stripped.lower() in _BARE_LOCATIONS:
        return True
    match = LOCATION_RE.match(stripped)
    if match is None:
        return False
    # Strip a ZIP code BEFORE testing, or "New York, NY 14850" fails the
    # two-letter check and then fails the spelled-out check too.
    rest = re.sub(r"\s+\d{5}$", "", match.group("rest").strip()).strip().lower()
    if len(rest) == 2 and rest.isalpha():
        return True  # a postal abbreviation
    return rest in US_STATES or rest in COUNTRIES


@dataclass(frozen=True)
class AssembledItem:
    """One accepted item, text already joined, before it has an ID or an entry.

    `after_section_title` records that a confirmed section title sits between
    this item and the previous one. §2.2 ends an entry at a section title, and
    carrying that as a flag keeps build_entries free of line arithmetic -- which
    belongs to the checks in C1-C5, not here.
    """

    text: str
    section: Section
    kind: ItemKind
    after_section_title: bool = False


class SupportsIdAllocation(Protocol):
    """The slice of SessionState that build_entries needs.

    Narrowed to two methods so the entry rules can be tested without a session,
    and so this function cannot reach for anything else on the session by
    accident.
    """

    def next_id(self, prefix: str) -> str: ...

    def next_bullet_id(self, entry_id: str) -> str: ...


def build_entries(items: list[AssembledItem], *, ids: SupportsIdAllocation) -> list[ResumeItem]:
    """Derive entries and mint IDs (§2.2).

    The model returns heading/bullet flags but never an entry_id, so an entry
    exists only where a heading introduced one.

        heading -> opens a NEW entry
        bullet  -> belongs to the NEAREST HEADING ABOVE IT

        an entry ENDS at whichever comes first:
            the next heading
            a confirmed section title
            a change of section

    A bullet with no heading above it is entry-less (`skl1`, `oth3`), which
    domain-entities.md §7 provides for. Every bullet in the Q2 fallback is
    entry-less by this rule, the fallback having produced no headings at all.

    "Change of section" is in the list because of RI-4: every item sharing an
    entry_id must share a section. Without it, a bullet the model labelled
    `project` falling under an `experience` heading would build an entry that
    fails the model-list validator the moment it was committed.
    """
    built: list[ResumeItem] = []
    open_entry: str | None = None
    open_section: Section | None = None

    for item in items:
        if item.after_section_title:
            open_entry = None
            open_section = None

        if item.kind == "heading":
            entry_id = ids.next_id(SECTION_PREFIX[item.section])
            open_entry, open_section = entry_id, item.section
            built.append(
                ResumeItem(
                    id=f"{entry_id}.h",
                    entry_id=entry_id,
                    kind="heading",
                    section=item.section,
                    text=item.text,
                )
            )
            continue

        if open_entry is not None and item.section != open_section:
            # RI-4 would fail on commit; the entry ends here instead.
            open_entry = None
            open_section = None

        if open_entry is None:
            built.append(
                ResumeItem(
                    id=ids.next_id(SECTION_PREFIX[item.section]),
                    entry_id=None,
                    kind="bullet",
                    section=item.section,
                    text=item.text,
                )
            )
        else:
            built.append(
                ResumeItem(
                    id=ids.next_bullet_id(open_entry),
                    entry_id=open_entry,
                    kind="bullet",
                    section=item.section,
                    text=item.text,
                )
            )

    return built


@dataclass(frozen=True)
class CheckedGrouping:
    """What survived C1-C5.

    `from_model` and `from_leftover` are counted separately because §3 needs the
    distinction: "no items at all, or every item dropped by C1-C3" is the
    fallback condition, and C5 guarantees `items` is never empty for non-empty
    input -- so a count of items could never express it.
    """

    items: list[AssembledItem]
    from_model: int
    from_leftover: int
    titles: frozenset[int]


def apply_checks(grouping: ParsedGrouping, lines: list[str]) -> CheckedGrouping:
    """Run C1-C5 over the model's output (business-logic-model.md §2).

    `lines` holds the non-empty resume lines in document order; line number `n`
    is `lines[n - 1]`, matching the numbering the prompt sent.

    | C1 | every line number in range     | the item is dropped, its lines go to leftover |
    | C2 | each line used at most once    | the later use is dropped                      |
    | C3 | an item's lines are consecutive| the item is split at each gap                 |
    | C4 | a claimed title is in §2.1     | otherwise not a title; the line becomes other  |
    | C5 | no line is lost                | every leftover line becomes its own other item |

    C5 is the check that makes this feature safe to ship. A grouping model that
    quietly omits a bullet produces a resume the user never notices is short.
    """
    in_range = range(1, len(lines) + 1)

    # C4 first: a title is settled before items are read, so that a line can
    # never be both a title and part of an item and break C5's "exactly one".
    titles = frozenset(
        n for n in grouping.section_title_lines if n in in_range and is_section_title(lines[n - 1])
    )

    claimed: set[int] = set(titles)
    accepted: list[tuple[list[int], AssembledItem]] = []

    for item in grouping.items:
        # C1: one out-of-range number condemns the item -- a model that cannot
        # count lines has not reliably grouped the ones it could.
        if any(n not in in_range for n in item.lines):
            continue

        # C2: the line stays with its FIRST item; a later claim is dropped.
        kept = sorted({n for n in item.lines if n not in claimed})
        if not kept:
            continue
        claimed.update(kept)

        # C3: split at each gap. A run of one line is still a run.
        for run in _consecutive_runs(kept):
            accepted.append(
                (
                    run,
                    AssembledItem(
                        text=assemble_item_text([lines[n - 1] for n in run], item.kind),
                        section=item.section,
                        kind=item.kind,
                    ),
                )
            )

    from_model = len(accepted)

    # C5: nothing is lost. Every line no item claimed and no title consumed
    # becomes its own `other` item, so the user sees it and can place it.
    leftover = [n for n in in_range if n not in claimed]
    for n in leftover:
        accepted.append(
            ([n], AssembledItem(text=assemble_text([lines[n - 1]]), section="other", kind="bullet"))
        )

    accepted.sort(key=lambda pair: pair[0][0])
    accepted = _merge_heading_continuations(accepted, lines, titles)
    return CheckedGrouping(
        items=_mark_section_titles(accepted, titles),
        from_model=from_model,
        from_leftover=len(leftover),
        titles=titles,
    )


def _consecutive_runs(numbers: list[int]) -> list[list[int]]:
    """Split a sorted list into maximal runs of consecutive integers (C3)."""
    runs: list[list[int]] = []
    for n in numbers:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    return runs


def _merge_heading_continuations(
    accepted: list[tuple[list[int], AssembledItem]],
    lines: list[str],
    titles: frozenset[int],
) -> list[tuple[list[int], AssembledItem]]:
    """§2.3: absorb a date-only or location-only heading into the one above it.

    A resume entry's title spans several lines -- employer, job title, dates and
    location are one label for one thing. Across real calls the model split
    those into two headings, so one job became two entries and the real job
    title headed nothing.

    These lines are NOT turned into bullets, and that is the point: a bullet is
    rewritable by Unit 3 and prints with a bullet mark (FR-803). A date range is
    neither a claim to verify nor a line to restyle.

    ONLY the following heading is tested for being date- or location-only. Two
    headings that both carry other text are two entries -- two degrees with no
    bullets between them must stay apart.

    This can only ever REDUCE the item count, and it re-assembles from the same
    `lines`, so no text is invented, dropped or altered: C5 still holds after it
    runs (P-RP-13). The merged text joins its lines with " | " (P-RP-15).
    """
    merged: list[tuple[list[int], AssembledItem]] = []

    for run, item in accepted:
        previous = merged[-1] if merged else None
        if previous is not None and _continues(previous, run, item, titles):
            prior_run, heading = previous
            combined = prior_run + run
            merged[-1] = (
                combined,
                AssembledItem(
                    text=assemble_heading_text([lines[n - 1] for n in combined]),
                    section=heading.section,
                    kind="heading",
                ),
            )
            continue
        merged.append((run, item))

    return merged


def _continues(
    previous: tuple[list[int], AssembledItem],
    run: list[int],
    item: AssembledItem,
    titles: frozenset[int],
) -> bool:
    """Whether `item` is the tail of the heading in `previous` (§2.3)."""
    prior_run, heading = previous
    return (
        item.kind == "heading"
        and heading.kind == "heading"
        and item.section == heading.section
        # A section title between them ends the heading (§2.2). Consecutive
        # accepted items are adjacent in document order, so a bullet between
        # them is impossible by construction -- only a title line can sit in
        # the gap, because C4 claims title lines before any item is read.
        and not any(prior_run[-1] < t < run[0] for t in titles)
        and (is_date_only(item.text) or is_location_only(item.text))
    )


def _mark_section_titles(
    accepted: list[tuple[list[int], AssembledItem]], titles: frozenset[int]
) -> list[AssembledItem]:
    """Set `after_section_title` where a confirmed title sits above an item.

    §2.2 ends an entry at a section title; this is how build_entries learns one
    was there, without being given line numbers of its own.
    """
    marked: list[AssembledItem] = []
    previous = 0
    for run, item in accepted:
        if any(previous < t < run[0] for t in titles):
            item = AssembledItem(
                text=item.text,
                section=item.section,
                kind=item.kind,
                after_section_title=True,
            )
        marked.append(item)
        previous = run[-1]
    return marked
