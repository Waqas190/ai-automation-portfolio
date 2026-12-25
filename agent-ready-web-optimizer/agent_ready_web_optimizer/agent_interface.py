"""Agent-Native Dual Interface: scoped identity, permissions, and provenance log.

Demonstrates 2027 "Agent Identity & Permissions" for a fictional small-business
booking surface. Agents present a token; the host allows only the scopes that
token holds. Forbidden actions return 403 and are still recorded.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

# Example tokens for the portfolio demo only — not production secrets.
AGENT_TOKENS: dict[str, dict[str, Any]] = {
    "agent_booking_reader": {
        "name": "Booking Reader Agent",
        "scopes": ["check_availability"],
        "description": "May only check open slots.",
    },
    "agent_booking_writer": {
        "name": "Booking Writer Agent",
        "scopes": ["check_availability", "create_booking"],
        "description": "May check availability and create bookings; cannot cancel or refund.",
    },
    "agent_admin_denied": {
        "name": "Over-scoped Attempt Agent",
        "scopes": ["check_availability"],
        "description": "Intentionally under-scoped to demonstrate denials.",
    },
}

CAPABILITIES: list[dict[str, Any]] = [
    {
        "name": "check_availability",
        "description": "List open appointment slots for a fictional dental clinic sample.",
        "risk": "low",
        "input_schema": {"type": "object", "properties": {"date": {"type": "string"}}},
    },
    {
        "name": "create_booking",
        "description": "Create a booking for an open slot (example data only).",
        "risk": "medium",
        "input_schema": {
            "type": "object",
            "properties": {
                "slot_id": {"type": "string"},
                "guest_name": {"type": "string"},
                "guest_email": {"type": "string"},
            },
            "required": ["slot_id", "guest_name", "guest_email"],
        },
    },
    {
        "name": "cancel_booking",
        "description": "Cancel an existing booking. Denied for demo writer tokens.",
        "risk": "high",
        "input_schema": {
            "type": "object",
            "properties": {"booking_id": {"type": "string"}},
            "required": ["booking_id"],
        },
    },
    {
        "name": "issue_refund",
        "description": "Issue a refund. Always denied for non-admin demo tokens.",
        "risk": "critical",
        "input_schema": {
            "type": "object",
            "properties": {"booking_id": {"type": "string"}, "amount": {"type": "number"}},
            "required": ["booking_id", "amount"],
        },
    },
]


class AgentExecuteRequest(BaseModel):
    action: str = Field(min_length=1, max_length=64)
    token: str = Field(min_length=1, max_length=128)
    params: dict[str, Any] = Field(default_factory=dict)


class ProvenanceEntry(BaseModel):
    id: str
    timestamp: str
    agent_token: str
    agent_name: str
    action: str
    allowed: bool
    status: str
    detail: str
    params: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None


class AgentHost:
    """In-memory host for scoped agent actions + provenance audit log."""

    def __init__(self) -> None:
        self.provenance: list[ProvenanceEntry] = []
        self.slots = [
            {"slot_id": "slot_tue_0900", "label": "Tue 09:00 — hygiene check", "open": True},
            {"slot_id": "slot_tue_1100", "label": "Tue 11:00 — consult", "open": True},
            {"slot_id": "slot_wed_1400", "label": "Wed 14:00 — whitening", "open": True},
        ]
        self.bookings: list[dict[str, Any]] = []

    def manifest(self) -> dict[str, Any]:
        return {
            "name": "Northbridge Dental — Agent Dual Interface (example)",
            "version": "0.1.0",
            "note": "Example small-business agent surface for portfolio demos only.",
            "identity": {
                "scheme": "bearer-token",
                "header_or_field": "token",
                "demo_tokens": [
                    {
                        "token": token,
                        "name": meta["name"],
                        "scopes": meta["scopes"],
                        "description": meta["description"],
                    }
                    for token, meta in AGENT_TOKENS.items()
                ],
            },
            "capabilities": CAPABILITIES,
            "permission_model": (
                "Each agent token lists allowed scopes. Actions outside those scopes "
                "return HTTP 403 and are recorded in the provenance log."
            ),
        }

    def execute(self, request: AgentExecuteRequest) -> tuple[int, dict[str, Any]]:
        identity = AGENT_TOKENS.get(request.token)
        now = datetime.now(timezone.utc).isoformat()
        entry_id = f"prov_{uuid4().hex[:10]}"

        if identity is None:
            entry = ProvenanceEntry(
                id=entry_id,
                timestamp=now,
                agent_token=request.token,
                agent_name="unknown",
                action=request.action,
                allowed=False,
                status="unauthorized",
                detail="Unknown agent token.",
                params=request.params,
            )
            self.provenance.append(entry)
            return 401, {"ok": False, "error": "Unknown agent token.", "provenance_id": entry_id}

        scopes = set(identity["scopes"])
        known = {c["name"] for c in CAPABILITIES}
        if request.action not in known:
            entry = ProvenanceEntry(
                id=entry_id,
                timestamp=now,
                agent_token=request.token,
                agent_name=identity["name"],
                action=request.action,
                allowed=False,
                status="unknown_action",
                detail=f"Action '{request.action}' is not published in the manifest.",
                params=request.params,
            )
            self.provenance.append(entry)
            return 404, {
                "ok": False,
                "error": f"Unknown action '{request.action}'.",
                "provenance_id": entry_id,
            }

        if request.action not in scopes:
            entry = ProvenanceEntry(
                id=entry_id,
                timestamp=now,
                agent_token=request.token,
                agent_name=identity["name"],
                action=request.action,
                allowed=False,
                status="forbidden",
                detail=(
                    f"Token scopes {sorted(scopes)} do not include '{request.action}'. "
                    "Permission denied."
                ),
                params=request.params,
            )
            self.provenance.append(entry)
            return 403, {
                "ok": False,
                "error": f"Permission denied for action '{request.action}'.",
                "required_scope": request.action,
                "token_scopes": sorted(scopes),
                "provenance_id": entry_id,
            }

        result = self._run_action(request.action, request.params)
        entry = ProvenanceEntry(
            id=entry_id,
            timestamp=now,
            agent_token=request.token,
            agent_name=identity["name"],
            action=request.action,
            allowed=True,
            status="ok",
            detail="Action executed within scoped permissions.",
            params=request.params,
            result=result,
        )
        self.provenance.append(entry)
        return 200, {"ok": True, "result": result, "provenance_id": entry_id}

    def _run_action(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        if action == "check_availability":
            open_slots = [s for s in self.slots if s["open"]]
            return {
                "date": params.get("date") or "any",
                "open_slots": open_slots,
                "note": "Example fixture slots for Northbridge Dental (fictional).",
            }
        if action == "create_booking":
            slot_id = str(params.get("slot_id") or "")
            slot = next((s for s in self.slots if s["slot_id"] == slot_id and s["open"]), None)
            if slot is None:
                return {"created": False, "reason": "Slot not available.", "slot_id": slot_id}
            slot["open"] = False
            booking = {
                "booking_id": f"bk_{uuid4().hex[:8]}",
                "slot_id": slot_id,
                "guest_name": str(params.get("guest_name") or "Guest"),
                "guest_email": str(params.get("guest_email") or "guest@example.com"),
                "status": "confirmed",
                "note": "Example booking — not a real appointment.",
            }
            self.bookings.append(booking)
            return {"created": True, "booking": booking}
        if action == "cancel_booking":
            return {"cancelled": True, "booking_id": params.get("booking_id")}
        if action == "issue_refund":
            return {
                "refunded": True,
                "booking_id": params.get("booking_id"),
                "amount": params.get("amount"),
            }
        return {}

    def provenance_list(self) -> list[dict[str, Any]]:
        return [e.model_dump() for e in self.provenance]
