"""HubSpot CRM adapter — real API path with dry-run / mock default."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from ..idempotency import IdempotencyStore
from ..models import LeadRecord, PushResult
from .base import dry_run_enabled


class HubSpotAdapter:
    """Create or update a HubSpot contact from a scored lead.

    Credentials (live mode only):
      HUBSPOT_ACCESS_TOKEN — private app token with crm.objects.contacts.write
    """

    name = "hubspot"
    API_BASE = "https://api.hubapi.com"

    def __init__(
        self,
        *,
        dry_run: bool | None = None,
        idempotency: IdempotencyStore | None = None,
        transport: Any | None = None,
    ) -> None:
        self.dry_run = dry_run_enabled() if dry_run is None else dry_run
        self.idempotency = idempotency or IdempotencyStore()
        self.transport = transport
        self.mock_contacts: list[dict[str, Any]] = []

    def _store_key(self, lead: LeadRecord) -> str:
        return f"hubspot:{lead.idempotency_key}"

    def _properties(self, lead: LeadRecord) -> dict[str, str]:
        props = {
            "email": lead.email,
            "firstname": lead.name.split()[0] if lead.name else "",
            "lastname": " ".join(lead.name.split()[1:]) if lead.name and " " in lead.name else "",
            "phone": lead.phone,
            "company": lead.company,
            "hs_lead_status": "NEW",
            "message": lead.message[:65536],
        }
        # Custom-friendly note fields as standard where possible
        props = {k: v for k, v in props.items() if v}
        return props

    def push(self, lead: LeadRecord) -> PushResult:
        key = self._store_key(lead)
        prior = self.idempotency.get(key)
        if prior:
            return PushResult(
                ok=True,
                adapter=self.name,
                lead_id=lead.lead_id,
                mode=prior.get("mode", "dry_run"),
                detail="Idempotent replay — contact already pushed",
                external_id=prior.get("external_id", ""),
                idempotent_replay=True,
            )

        props = self._properties(lead)
        if not props.get("email") and not props.get("phone"):
            return PushResult(
                ok=False,
                adapter=self.name,
                lead_id=lead.lead_id,
                mode="dry_run" if self.dry_run else "live",
                detail="HubSpot push needs an email or phone",
            )

        if self.dry_run:
            external_id = f"mock_hs_{len(self.mock_contacts) + 1}"
            self.mock_contacts.append({"id": external_id, "properties": props, "lead_id": lead.lead_id})
            result = PushResult(
                ok=True,
                adapter=self.name,
                lead_id=lead.lead_id,
                mode="dry_run",
                detail="Dry-run: contact staged locally (no HubSpot API call)",
                external_id=external_id,
            )
            self.idempotency.remember(
                key,
                {"mode": "dry_run", "external_id": external_id, "lead_id": lead.lead_id},
            )
            return result

        try:
            external_id = self._upsert_live(props)
        except Exception as exc:  # noqa: BLE001
            return PushResult(
                ok=False,
                adapter=self.name,
                lead_id=lead.lead_id,
                mode="live",
                detail=str(exc),
            )

        result = PushResult(
            ok=True,
            adapter=self.name,
            lead_id=lead.lead_id,
            mode="live",
            detail="Upserted HubSpot contact",
            external_id=external_id,
        )
        self.idempotency.remember(
            key,
            {"mode": "live", "external_id": external_id, "lead_id": lead.lead_id},
        )
        return result

    def _upsert_live(self, props: dict[str, str]) -> str:
        token = os.environ.get("HUBSPOT_ACCESS_TOKEN", "").strip()
        if not token:
            raise RuntimeError("HUBSPOT_ACCESS_TOKEN is required for live HubSpot pushes")

        # Prefer email-based upsert via the CRM contacts batch/create or search+create.
        # Simple create; HubSpot returns 409 on conflict — then we PATCH.
        url = f"{self.API_BASE}/crm/v3/objects/contacts"
        payload = json.dumps({"properties": props}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        opener = self.transport or urllib.request.urlopen
        try:
            with opener(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return str(data.get("id") or "")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code == 409 and props.get("email"):
                return self._update_by_email(token, props, opener)
            raise RuntimeError(f"HubSpot API HTTP {exc.code}: {body}") from exc

    def _update_by_email(self, token: str, props: dict[str, str], opener: Any) -> str:
        search_url = f"{self.API_BASE}/crm/v3/objects/contacts/search"
        search_body = json.dumps(
            {
                "filterGroups": [
                    {
                        "filters": [
                            {
                                "propertyName": "email",
                                "operator": "EQ",
                                "value": props["email"],
                            }
                        ]
                    }
                ],
                "properties": ["email"],
                "limit": 1,
            }
        ).encode("utf-8")
        search_req = urllib.request.Request(
            search_url,
            data=search_body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with opener(search_req, timeout=30) as resp:
            found = json.loads(resp.read().decode("utf-8"))
        results = found.get("results") or []
        if not results:
            raise RuntimeError("HubSpot conflict but contact search returned no results")
        contact_id = str(results[0]["id"])
        patch_url = f"{self.API_BASE}/crm/v3/objects/contacts/{contact_id}"
        patch_req = urllib.request.Request(
            patch_url,
            data=json.dumps({"properties": props}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="PATCH",
        )
        with opener(patch_req, timeout=30) as resp:
            resp.read()
        return contact_id
