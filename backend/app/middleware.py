"""Security headers (SECURITY-04, NFR Design component C8).

SECURITY-04 is Enforced per requirements.md section 8.1. Stated honestly: the
backend serves JSON, and the rule scopes headers to "HTML-serving endpoints", so
X-Content-Type-Options and X-Frame-Options carry real weight here while CSP on a
JSON response is close to inert. They are set anyway because section 8.1 records
the rule as Enforced, the frontend is same-origin through the Vite proxy, and the
cost is four lines.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Final

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

#: Strict-Transport-Security is deliberately ABSENT: the HSTS sub-bullet is N/A
#: per section 8.1 because the local server has no TLS, and sending HSTS over
#: plain HTTP is both ignored and wrong.
SECURITY_HEADERS: Final[dict[str, str]] = {
    # The rule's stated minimum. No unsafe-inline and no unsafe-eval, so no
    # documented justification is owed.
    "Content-Security-Policy": "default-src 'self'",
    # The one with real effect on a JSON API: it stops a browser re-interpreting
    # an API response as HTML.
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Set SECURITY-04's headers on every response, errors included."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            response.headers[header] = value
        return response
