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

from app.models.resume import ItemKind, ResumeItem, Section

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
    """Remove one leading bullet mark or list number. Nothing else changes."""
    return _BULLET_RE.sub("", line, count=1)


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
