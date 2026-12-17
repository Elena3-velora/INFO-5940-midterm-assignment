"""The StorywellError hierarchy (Functional Design section 6, NFR Design P4).

One global handler maps any StorywellError to {"error": {"code", "message"}};
anything else becomes a bare 500 with no detail (NFR-209).

Slices add their own SCREAMING_SNAKE codes by subclassing.
"""

from __future__ import annotations


class StorywellError(Exception):
    """Base for every error the API reports deliberately."""

    code: str = "INTERNAL_ERROR"
    http_status: int = 500
    public_message: str = "Something went wrong."

    def __init__(self, message: str | None = None) -> None:
        # `message` overrides public_message only where a requirement says the
        # server's own text must reach the user (NFR-804).
        self.public_message = message or type(self).public_message
        super().__init__(self.public_message)


class SessionNotFound(StorywellError):
    code = "SESSION_NOT_FOUND"
    http_status = 404
    public_message = "Your session has ended. Please start over."


class LLMError(StorywellError):
    """NFR-303: one uniform message, fixed in exactly one place.

    This is what makes US-FOUNDATION-04's "identical regardless of which step
    triggered it" guarantee true by construction rather than by five developers
    remembering to phrase it the same way.
    """

    code = "LLM_UNAVAILABLE"
    http_status = 502
    public_message = "We could not generate that. Please retry."

    def __init__(self, message: str | None = None) -> None:
        # Deliberately ignores `message`: the public text never varies. A caller
        # may pass detail for logging; it must not reach the client.
        super().__init__(None)
        self.detail = message


class InvalidInputError(StorywellError):
    """NFR-804: the server's own message IS shown to the user.

    Messages are authored as user-facing text ("That file is not a PDF or DOCX")
    and remain bound by NFR-209: no paths, no framework internals.
    """

    code = "INVALID_INPUT"
    http_status = 422
    public_message = "That input could not be used."


class StaleResultError(StorywellError):
    code = "STALE_RESULT"
    http_status = 409
    public_message = "Please regenerate the out-of-date results first."


class ExportBlockedError(StorywellError):
    """Unit 6 decision 6 (FR-810): export refused, message = the exact reasons.

    Its own code, so the screen shows the server's text; it shares 409 with
    STALE_RESULT and SESSION_BUSY, which is why the client branches on `code`.
    """

    code = "EXPORT_BLOCKED"
    http_status = 409
    public_message = "You cannot export yet."

    def __init__(self, reasons: list[str]) -> None:
        self.reasons = list(reasons)
        super().__init__(" ".join(self.reasons))


class SessionBusyError(StorywellError):
    """NFR-310. Shares 409 with StaleResultError, which is exactly why the
    frontend branches on `code` rather than on HTTP status."""

    code = "SESSION_BUSY"
    http_status = 409
    public_message = "Your last request is still running. Please wait a moment and try again."
