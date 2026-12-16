"""Verb inflation checking (business-rules.md section 3, Question 4 = A modified).

Flag any verb in the proposed text whose seniority level EXCEEDS the highest
level across the cited sources, with the source level floored at 1.

Levels come from technical-environment.md section 9 verbatim - including
`managed` at level 3, which the plan's option A wrongly placed at 2 - and were
extended on 2026-12-16 at the team's instruction.
"""

from __future__ import annotations

import re
from typing import Final

#: Lemma -> level, with every lemma expanded to its common inflected forms.
_LEVELS: Final[dict[int, dict[str, list[str]]]] = {
    1: {
        "assist": ["assist", "assists", "assisting", "assisted"],
        "participate": ["participate", "participates", "participating", "participated"],
        "contribute": ["contribute", "contributes", "contributing", "contributed"],
        "support": ["support", "supports", "supporting", "supported"],
        "help": ["help", "helps", "helping", "helped"],
    },
    2: {
        "build": ["build", "builds", "building", "built"],
        "develop": ["develop", "develops", "developing", "developed"],
        "create": ["create", "creates", "creating", "created"],
        "implement": ["implement", "implements", "implementing", "implemented"],
        "design": ["design", "designs", "designing", "designed"],
        "coordinate": ["coordinate", "coordinates", "coordinating", "coordinated"],
        # Added 2026-12-16 (Unit 3 approval, change 2). Before this, "write" had no
        # level, so a source saying "Wrote a SQL dashboard" set only the floor of 1
        # and the equal-weight rewrite "Built a SQL dashboard" was flagged.
        "write": ["write", "writes", "writing", "wrote", "written"],
    },
    3: {
        "lead": ["lead", "leads", "leading", "led"],
        "manage": ["manage", "manages", "managing", "managed"],
        "own": ["own", "owns", "owning", "owned"],
        "direct": ["direct", "directs", "directing", "directed"],
        "spearhead": ["spearhead", "spearheads", "spearheading", "spearheaded"],
        # The bare form `found` is DELIBERATELY ABSENT. It is the past tense of
        # "find" far more often than the present of "found": "Found and fixed 12
        # data errors" is an ordinary bullet, and flagging it would force an edit
        # to a sentence that was never a truthfulness problem.
        # Team-confirmed 2026-12-16.
        "found": ["founds", "founding", "founded"],
        "head": ["head", "heads", "heading", "headed"],
        "oversee": ["oversee", "oversees", "overseeing", "oversaw", "overseen"],
        "orchestrate": ["orchestrate", "orchestrates", "orchestrating", "orchestrated"],
        "establish": ["establish", "establishes", "establishing", "established"],
        "drive": ["drive", "drives", "driving", "drove", "driven"],
    },
}

#: Flattened form -> level.
VERB_LEVEL: Final[dict[str, int]] = {
    form: level for level, lemmas in _LEVELS.items() for forms in lemmas.values() for form in forms
}

_WORD_RE: Final[re.Pattern[str]] = re.compile(r"[a-z]+")

#: The team's floor: a source with no listed verb still sets a threshold of 1,
#: which is what makes "took part in" -> "led" flag.
SOURCE_LEVEL_FLOOR = 1


def max_level(text: str) -> int:
    """The highest seniority level any word in `text` carries."""
    return max((VERB_LEVEL.get(w, 0) for w in _WORD_RE.findall(text.lower())), default=0)


def find_verb_inflation(proposed: str, sources: list[str]) -> list[str]:
    """Flag verbs implying greater seniority than any source verb (FR-422).

    Tier comparison, not literal presence: flagging any seniority verb absent
    from the sources would flag an equal-seniority synonym swap
    ("coordinated" -> "organised") as inflation, and FR-431 would then force the
    user to edit a rewrite that never overstated anything.
    """
    source_level = max((max_level(s) for s in sources), default=0)
    threshold = max(source_level, SOURCE_LEVEL_FLOOR)
    seen: set[str] = set()
    flags: list[str] = []
    for word in _WORD_RE.findall(proposed.lower()):
        if VERB_LEVEL.get(word, 0) > threshold and word not in seen:
            seen.add(word)
            flags.append(f"verb_inflation:{word}")
    return flags
