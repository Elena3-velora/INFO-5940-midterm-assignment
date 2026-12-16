"""Prompt construction. Foundation owns wrap_untrusted(); slices own their module.

Each slice owner edits only their own module, which satisfies unit-of-work.md's
rule that no two developers edit the same file. wrap_untrusted() stays here so
NFR-206 is enforced in one place rather than re-implemented five times - and so
a reviewer can verify it by reading one function.
"""

from __future__ import annotations

from typing import Final, Literal

from app.errors import InvalidInputError

#: The only tags that exist. There is deliberately NO tag for contact details:
#: ContactInfo must never reach a prompt (NFR-106, V-1), and the absence of a tag
#: is what makes that structural rather than a rule someone has to remember.
UntrustedTag = Literal[
    "resume",
    "job_description",
    # Added 2026-12-16 for Unit 2 (correction 7). A requirement is UNTRUSTED even
    # though the model wrote it: it is job-description text that made a round trip
    # through the model and the user, who can type anything into a requirement
    # row. Treating it as trusted on the way back is how an injection launders
    # itself. A confirmed fact is the user's own words, verbatim, by design.
    "requirements",
    "confirmed_facts",
    # Added 2026-12-16 for Unit 4 (F3, decision 3): typed by the user, so
    # untrusted, and capped at 100 characters each.
    "company",
    "role_title",
]

#: FR-113 size caps, enforced server-side. The browser may also check; the
#: server always does (Cross-Unit Constraint 2).
SIZE_LIMITS: Final[dict[str, int]] = {
    "resume": 20_000,
    "job_description": 15_000,
    # 20 requirements x 300 chars (R7) plus separators.
    "requirements": 8_000,
    # Answers are capped at 1,000 each (A6); this bounds the whole block.
    "confirmed_facts": 25_000,
    "company": 100,
    "role_title": 100,
}

_LIMIT_MESSAGE: Final[dict[str, str]] = {
    "resume": "That resume is too long. Please shorten it to 20,000 characters or fewer.",
    "job_description": (
        "That job description is too long. Please shorten it to 15,000 characters or fewer."
    ),
    "requirements": (
        "That requirement list is too long. Please shorten it to 8,000 characters or fewer."
    ),
    "confirmed_facts": (
        "You have confirmed too much detail to send. "
        "Please shorten it to 25,000 characters or fewer."
    ),
    # Unreachable through the API (the request model caps both at 100); kept so
    # every tag has a message and validate_size() never raises KeyError.
    "company": "Please keep the company name to 100 characters or fewer.",
    "role_title": "Please keep the role title to 100 characters or fewer.",
}


def validate_size(tag: UntrustedTag, text: str) -> None:
    """Enforce the FR-113 cap. Runs BEFORE wrapping (Cross-Unit Constraint 2).

    Raises InvalidInputError, whose message is shown to the user (NFR-804).
    """
    limit = SIZE_LIMITS[tag]
    if len(text) > limit:
        raise InvalidInputError(_LIMIT_MESSAGE[tag])


def wrap_untrusted(tag: UntrustedTag, text: str) -> str:
    """Wrap untrusted text in its own XML element (NFR-206).

    Any closing tag in the text is neutralised, so text cannot break out of its
    element and issue instructions as if it were the system prompt. The caller
    validates size first.
    """
    if tag not in SIZE_LIMITS:  # pragma: no cover - unreachable while the Literal holds
        raise ValueError(f"unknown untrusted tag: {tag!r}")
    validate_size(tag, text)
    # Neutralise '<' so no substring of the user's text can be read as markup.
    # Escaping only '</tag>' would still let a crafted '<resume>' nest.
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"<{tag}>\n{safe}\n</{tag}>"
