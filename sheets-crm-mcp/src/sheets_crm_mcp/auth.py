"""Optional shared-secret auth for the streamable HTTP endpoint.

This is a pure ASGI middleware. Starlette's BaseHTTPMiddleware buffers
request bodies and can break the MCP streaming responses, so this wrapper
only inspects headers and then forwards the original receive/send channels.
"""

from __future__ import annotations

import secrets

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


def extract_bearer(header: str | None) -> str | None:
    if not header:
        return None
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer":
        return None
    token = token.strip()
    return token or None


class BearerAuthMiddleware:
    """Require Authorization: Bearer <MCP_BEARER_TOKEN> on every route except /health.

    When the token is empty, auth is off. That is convenient for a local mock
    and unsafe on a public URL. The server logs a warning in that case.
    """

    def __init__(self, app: ASGIApp, token: str) -> None:
        self.app = app
        self.token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if path == "/health" or not self.token:
            await self.app(scope, receive, send)
            return
        provided = extract_bearer(Headers(scope=scope).get("authorization"))
        if provided is None or not secrets.compare_digest(provided, self.token):
            response = JSONResponse({"error": "unauthorized"}, status_code=401)
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
