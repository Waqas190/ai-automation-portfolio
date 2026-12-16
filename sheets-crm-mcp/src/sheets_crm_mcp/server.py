"""Build the MCP server and the ASGI app that hosts it."""

from __future__ import annotations

import logging
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.requests import Request
from starlette.responses import JSONResponse

from sheets_crm_mcp import __version__
from sheets_crm_mcp.auth import BearerAuthMiddleware
from sheets_crm_mcp.config import Settings, load_settings
from sheets_crm_mcp.safety import DELETES_BLOCKED, INSTRUCTIONS
from sheets_crm_mcp.service import ContactService
from sheets_crm_mcp.store import build_store

logger = logging.getLogger(__name__)

SEARCH_DESCRIPTION = (
    "Search CRM contacts by name, email, or company. "
    "The query is a case-insensitive substring against those three fields only, not against notes. "
    "The tool returns matching rows and does not change the sheet. "
    + DELETES_BLOCKED
)
ADD_DESCRIPTION = (
    "Append one new CRM contact. Required: name and email. Optional: company, phone, and notes. "
    "Rejects a malformed email and rejects an email that is already stored. "
    "This tool only appends a row. "
    + DELETES_BLOCKED
)


def build_mcp(service: ContactService) -> MCPServer:
    """Register exactly two tools. Do not add update or delete tools here."""
    mcp = MCPServer(
        name="Sheets CRM",
        title="Sheets CRM",
        instructions=INSTRUCTIONS,
        version=__version__,
    )

    @mcp.tool(
        description=SEARCH_DESCRIPTION,
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        structured_output=False,
    )
    def search_contacts(query: str, limit: int = 10) -> dict[str, Any]:
        """Search contacts by name, email, or company. Deletes are blocked on purpose."""
        return service.search(query, limit)

    @mcp.tool(
        description=ADD_DESCRIPTION,
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
        structured_output=False,
    )
    def add_contact(
        name: str,
        email: str,
        company: str = "",
        phone: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        """Add a contact. Duplicate emails are rejected. Deletes are blocked on purpose."""
        return service.add(name, email, company, phone, notes)

    return mcp


def create_app(settings: Settings | None = None) -> BearerAuthMiddleware:
    """ASGI app: GET /health, and streamable HTTP MCP at /mcp.

    stateless_http is on so a small host does not need session affinity.
    DNS-rebinding checks are off unless MCP_ALLOWED_HOSTS is set, because
    Render, Railway, and Fly send their own public Host header.
    """
    resolved = settings if settings is not None else load_settings()
    if not resolved.auth_required:
        logger.warning(
            "MCP_BEARER_TOKEN is not set, so /mcp is open. "
            "Set a long random token before putting this server on the internet."
        )
    service = ContactService(build_store(resolved))
    mcp = build_mcp(service)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "mode": resolved.mode,
                "auth_required": resolved.auth_required,
                "tools": ["search_contacts", "add_contact"],
                "deletes": "blocked",
            }
        )

    if resolved.allowed_hosts:
        security = TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=list(resolved.allowed_hosts),
            allowed_origins=[],
        )
    else:
        security = TransportSecuritySettings(enable_dns_rebinding_protection=False)

    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=resolved.json_response,
        stateless_http=True,
        # 0.0.0.0 keeps the SDK from turning DNS-rebinding protection on by default.
        host="0.0.0.0",
        transport_security=security,
    )
    return BearerAuthMiddleware(app, resolved.bearer_token)
