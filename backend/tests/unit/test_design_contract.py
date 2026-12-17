"""Every Foundation signature declared in component-methods.md, asserted.

Added 2026-12-16 after a code review found four functions whose signatures had
drifted from the approved design: build_final_resume_content() took a list
instead of the session, create_confirmed_fact() took a fact id instead of the
session, FakeLLMClient.register() keyed on call order instead of schema type,
and verify_match_evidence() did not exist at all.

None of those were caught by a test, because each function was tested against
the shape it had rather than the shape it was specified to have. Units 2 to 6
import these names; a signature change here is a breaking change for five other
people, so it should fail loudly in Foundation's own suite rather than in
someone else's branch.

Source of truth: aidlc-docs/inception/application-design/component-methods.md,
Foundation Unit section.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

import pytest

from app.llm.client import LLMClient
from app.llm.fake import FakeLLMClient
from app.llm.prompts import wrap_untrusted
from app.services.cover_letter import (
    discard_cover_letter,
    draft_cover_letter,
    edit_letter_paragraph,
)
from app.services.export import (
    assemble_export_content,
    export_files,
    file_name,
    file_stem,
    package_zip,
)
from app.services.export_layout import contact_line, export_preview, letter_lines, resume_lines
from app.services.export_render import (
    character_message,
    check_characters,
    render_docx,
    render_pdf,
    unshowable_characters,
)
from app.services.shared import (
    build_final_resume_content,
    create_confirmed_fact,
    extract_contact_block,
)
from app.services.suggestions import (
    confirm_flagged_suggestion_fact,
    decide_suggestion,
    generate_suggestions,
)
from app.store import SessionState, SessionStore
from app.verification import (
    check_paragraph,
    find_format_flags,
    find_unsupported_numbers,
    find_verb_inflation,
    verify_match_evidence,
    verify_suggestion,
)

#: (callable, expected parameter names in order, expected keyword-only names)
CONTRACT: list[tuple[Callable[..., Any], list[str], set[str]]] = [
    (SessionState.mark_dependents_stale, ["self", "changed"], {"changed"}),
    (SessionState.clear_stale, ["self", "flag"], set()),
    (SessionState.require_fresh, ["self", "flags"], set()),
    (SessionState.retire_ids, ["self", "ids"], set()),
    (SessionState.set_current_step, ["self", "step"], set()),
    (SessionStore.create, ["self"], set()),
    (SessionStore.get, ["self", "session_id"], set()),
    (SessionStore.expire_inactive, ["self"], set()),
    (
        LLMClient.structured,
        ["self", "system", "user", "schema", "effort"],
        {"system", "user", "schema", "effort"},
    ),
    (FakeLLMClient.register, ["self", "schema", "result"], set()),
    (FakeLLMClient.calls, ["self"], set()),
    (wrap_untrusted, ["tag", "text"], set()),
    (find_unsupported_numbers, ["proposed", "sources"], set()),
    (find_verb_inflation, ["proposed", "sources"], set()),
    (verify_suggestion, ["proposed", "source_ids", "known", "jd_terms"], {"jd_terms"}),
    (verify_match_evidence, ["status", "evidence_ids"], set()),
    # `requirement` added 2026-12-16 with the team's approval (Unit 2, decision 4).
    # Keyword-only and defaulted, so Unit 3's FR-330 call site is unaffected.
    (
        create_confirmed_fact,
        ["session", "question", "answer", "requirement"],
        {"question", "answer", "requirement"},
    ),
    (build_final_resume_content, ["session"], set()),
    # Unit 3 (Code Generation Step 12), as component-methods.md declares them.
    (generate_suggestions, ["llm", "session"], set()),
    (decide_suggestion, ["session", "suggestion_id", "decision", "edited_text"], set()),
    (confirm_flagged_suggestion_fact, ["session", "suggestion_id", "supporting_detail"], set()),
    (extract_contact_block, ["raw_text"], set()),
    # Unit 4 (Code Generation Step 11), as component-methods.md declares them.
    # FR-709 (2026-12-17): `today`, keyword-only, the replaceable local-date clock.
    (draft_cover_letter, ["llm", "session", "company", "role_title", "today"], {"today"}),
    (edit_letter_paragraph, ["session", "paragraph_id", "text"], set()),
    (discard_cover_letter, ["session"], set()),
    # `tool_sources` added 2026-12-17 (Unit 4 approval change 2, L3a).
    (check_paragraph, ["text", "source_texts", "jd_terms", "tool_sources"], {"tool_sources"}),
    (find_format_flags, ["text"], set()),
    # Unit 6 (Code Generation Step 12), as component-methods.md declares them.
    (contact_line, ["contact"], set()),
    (resume_lines, ["contact", "items"], set()),
    (letter_lines, ["contact", "letter"], set()),
    (export_preview, ["contact", "items", "letter"], set()),
    (unshowable_characters, ["lines", "fmt"], set()),
    (character_message, ["lines", "fmt"], set()),
    (check_characters, ["lines", "fmt"], set()),
    (render_docx, ["lines", "title"], set()),
    (render_pdf, ["lines", "title"], set()),
    (assemble_export_content, ["session", "contents"], set()),
    (file_stem, ["name"], set()),
    (file_name, ["stem", "label", "extension"], set()),
    (package_zip, ["files"], set()),
    (export_files, ["session", "contents", "fmt"], set()),
]


@pytest.mark.parametrize(
    ("fn", "expected", "keyword_only"), CONTRACT, ids=lambda v: getattr(v, "__name__", "")
)
def test_signature_matches_the_approved_design(
    fn: Callable[..., Any], expected: list[str], keyword_only: set[str]
) -> None:
    parameters = inspect.signature(fn).parameters
    assert list(parameters) == expected, f"{fn.__qualname__} parameters drifted"
    actual_kwonly = {
        name for name, p in parameters.items() if p.kind is inspect.Parameter.KEYWORD_ONLY
    }
    assert actual_kwonly == keyword_only, f"{fn.__qualname__} keyword-only set drifted"


def test_create_confirmed_fact_is_not_async() -> None:
    """component-methods.md declared `async def` while business-logic-model.md
    declared it synchronous. Nothing in it awaits, so synchronous is the
    contract and the async declaration was the error (resolved 2026-12-16)."""
    assert not inspect.iscoroutinefunction(create_confirmed_fact)


def test_unit3_generate_is_async_and_confirm_is_not() -> None:
    """Unit 3 FD: generation calls the model; confirm re-checks deterministically
    and no longer takes `llm`, so it must not be a coroutine."""
    assert inspect.iscoroutinefunction(generate_suggestions)
    assert not inspect.iscoroutinefunction(confirm_flagged_suggestion_fact)
    assert not inspect.iscoroutinefunction(decide_suggestion)


def test_unit4_draft_is_async_and_edit_and_discard_are_not() -> None:
    """Unit 4 FD: only drafting calls the model; edit and remove are deterministic."""
    assert inspect.iscoroutinefunction(draft_cover_letter)
    assert not inspect.iscoroutinefunction(edit_letter_paragraph)
    assert not inspect.iscoroutinefunction(discard_cover_letter)


def test_shared_services_are_reachable_under_their_declared_names() -> None:
    """An ImportError here is what Unit 2 would have hit on day one."""
    import app.services.shared as shared
    import app.verification as verification

    for name in (
        "create_confirmed_fact",
        "build_final_resume_content",
        "extract_contact_block",
    ):
        assert hasattr(shared, name), name
    for name in (
        "verify_match_evidence",
        "verify_suggestion",
        "find_unsupported_numbers",
        "find_verb_inflation",
    ):
        assert hasattr(verification, name), name


def test_session_state_response_carries_entries_and_grouping_failed() -> None:
    """Added 2026-12-16 with the team's approval.

    Both fields belong on the single read model. A per-unit response shape would
    break WizardShell.onMutate's one SessionStateResponse slot, and because a
    reload goes through GET, a field missing here is a field lost on reload --
    the user would find the fallback warning gone and the Move control missing,
    with nothing logged anywhere. Asserted so the next unit cannot drop them.
    """
    from app.models import SessionStateResponse

    fields = SessionStateResponse.model_fields
    assert "entries" in fields
    assert "grouping_failed" in fields


def test_session_state_exposes_entries_and_grouping_failed() -> None:
    from app.store import SessionState

    assert hasattr(SessionState, "entries")
    assert "grouping_failed" in SessionState.__dataclass_fields__
