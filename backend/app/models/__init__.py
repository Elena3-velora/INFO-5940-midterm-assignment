"""Pydantic models - the single source of truth for every structured type."""

from app.models.api import (
    CreateSessionResponse,
    ErrorBody,
    ErrorEnvelope,
    RequirementEdit,
    ResumeItemEdit,
    SessionStateResponse,
    SetStepRequest,
    StaleFlags,
)
from app.models.export import ExportContent
from app.models.matching import ConfirmedFact, FollowUpQuestion, MatchStatus, RequirementMatch
from app.models.resume import ContactInfo, EntryRef, ItemKind, ResumeItem, Section
from app.models.suggestions import (
    StyleChoice,
    Suggestion,
    SuggestionBatch,
    SuggestionStatus,
)

__all__ = [
    "ConfirmedFact",
    "ContactInfo",
    "EntryRef",
    "CreateSessionResponse",
    "ErrorBody",
    "ErrorEnvelope",
    "ExportContent",
    "FollowUpQuestion",
    "ItemKind",
    "MatchStatus",
    "RequirementEdit",
    "RequirementMatch",
    "ResumeItem",
    "ResumeItemEdit",
    "Section",
    "SessionStateResponse",
    "SetStepRequest",
    "StaleFlags",
    "StyleChoice",
    "Suggestion",
    "SuggestionBatch",
    "SuggestionStatus",
]
