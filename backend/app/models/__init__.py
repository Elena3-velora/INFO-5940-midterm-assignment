"""Pydantic models - the single source of truth for every structured type."""

from app.models.api import (
    AnswerInput,
    CreateSessionResponse,
    ErrorBody,
    ErrorEnvelope,
    JDInput,
    RequirementEdit,
    ResumeItemEdit,
    SessionStateResponse,
    SetStepRequest,
    StaleFlags,
    SuggestionDecision,
)
from app.models.export import ExportContent
from app.models.jd import (
    ProposedMatch,
    ProposedMatches,
    ProposedQuestion,
    ProposedQuestions,
    ProposedRequirements,
)
from app.models.matching import (
    ConfirmedFact,
    FollowUpQuestion,
    MatchStatus,
    QuestionState,
    RequirementMatch,
)
from app.models.parsing import ParsedGrouping, ProposedItem
from app.models.resume import (
    ContactInfo,
    ContactUpdate,
    EntryRef,
    ItemKind,
    ResumeItem,
    ResumeUpload,
    Section,
)
from app.models.suggestions import (
    ProposedRewrite,
    ProposedRewrites,
    Suggestion,
    SuggestionBatch,
    SuggestionGroup,
    SuggestionStatus,
)

__all__ = [
    "AnswerInput",
    "ConfirmedFact",
    "ContactInfo",
    "ResumeUpload",
    "ProposedItem",
    "ParsedGrouping",
    "ProposedMatch",
    "ProposedMatches",
    "ProposedQuestion",
    "ProposedQuestions",
    "ProposedRequirements",
    "ContactUpdate",
    "EntryRef",
    "CreateSessionResponse",
    "ErrorBody",
    "ErrorEnvelope",
    "ExportContent",
    "FollowUpQuestion",
    "ItemKind",
    "JDInput",
    "MatchStatus",
    "QuestionState",
    "RequirementEdit",
    "RequirementMatch",
    "ResumeItem",
    "ResumeItemEdit",
    "Section",
    "SessionStateResponse",
    "SetStepRequest",
    "StaleFlags",
    "ProposedRewrite",
    "ProposedRewrites",
    "Suggestion",
    "SuggestionBatch",
    "SuggestionDecision",
    "SuggestionGroup",
    "SuggestionStatus",
]
