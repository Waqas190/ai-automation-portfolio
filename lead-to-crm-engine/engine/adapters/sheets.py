"""Google Sheets adapter — real API path with dry-run / mock default."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from ..idempotency import IdempotencyStore
from ..models import LeadRecord, PushResult
from .base import dry_run_enabled


class GoogleSheetsAdapter:
    """Append a lead row to Google Sheets via the Sheets API v4.

    Credentials (live mode only):
      GOOGLE_SERVICE_ACCOUNT_JSON  — full service-account JSON, or
      GOOGLE_APPLICATION_CREDENTIALS — path to the JSON key file
      GOOGLE_SHEETS_SPREADSHEET_ID
      GOOGLE_SHEETS_RANGE  — e.g. Leads!A:Z (default)
    """

    name = "google_sheets"

    def __init__(
        self,
        *,
        dry_run: bool | None = None,
        idempotency: IdempotencyStore | None = None,
        transport: Any | None = None,
    ) -> None:
        self.dry_run = dry_run_enabled() if dry_run is None else dry_run
        self.idempotency = idempotency or IdempotencyStore()
        self.transport = transport  # injectable for tests
        self.mock_rows: list[dict[str, Any]] = []

    def _store_key(self, lead: LeadRecord) -> str:
        return f"sheets:{lead.idempotency_key}"

    def push(self, lead: LeadRecord) -> PushResult:
        key = self._store_key(lead)
        prior = self.idempotency.get(key)
        if prior:
            return PushResult(
                ok=True,
                adapter=self.name,
                lead_id=lead.lead_id,
                mode=prior.get("mode", "dry_run"),
                detail="Idempotent replay — row already pushed",
                external_id=prior.get("external_id", ""),
                idempotent_replay=True,
            )

        row = [
            lead.lead_id,
            lead.name,
            lead.email,
            lead.phone,
            lead.source,
            lead.interest,
            lead.region,
            str(lead.score),
            lead.priority,
            lead.assigned_owner_name,
            lead.followup_day0,
            lead.followup_day2,
            lead.followup_day5,
            lead.overdue_alerts,
            lead.draft_reply,
            lead.status,
            lead.idempotency_key,
        ]

        if self.dry_run:
            self.mock_rows.append({"lead_id": lead.lead_id, "row": row})
            result = PushResult(
                ok=True,
                adapter=self.name,
                lead_id=lead.lead_id,
                mode="dry_run",
                detail="Dry-run: row staged locally (no Google API call)",
                external_id=f"mock_sheet_row_{len(self.mock_rows)}",
            )
            self.idempotency.remember(
                key,
                {"mode": "dry_run", "external_id": result.external_id, "lead_id": lead.lead_id},
            )
            return result

        try:
            external_id = self._append_live(row)
        except Exception as exc:  # noqa: BLE001 — surface adapter failures to DLQ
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
            detail="Appended to Google Sheets",
            external_id=external_id,
        )
        self.idempotency.remember(
            key,
            {"mode": "live", "external_id": external_id, "lead_id": lead.lead_id},
        )
        return result

    def _load_service_account(self) -> dict[str, Any]:
        raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
        if raw:
            return json.loads(raw)
        path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
        if path:
            return json.loads(open(path, encoding="utf-8").read())
        raise RuntimeError(
            "Live Sheets mode needs GOOGLE_SERVICE_ACCOUNT_JSON or GOOGLE_APPLICATION_CREDENTIALS"
        )

    def _access_token(self, sa: dict[str, Any]) -> str:
        """Mint a short-lived access token using a service account JWT.

        Uses only the Python standard library plus an optional cryptography-free
        path via urllib to Google's OAuth token endpoint. For portfolio dry-runs
        this method is never called.
        """
        import base64
        import time

        try:
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import padding
        except ImportError as exc:  # pragma: no cover - exercised only in live installs
            raise RuntimeError(
                "Live Google Sheets pushes need the 'cryptography' package, "
                "or stay in dry-run mode (LEAD_CRM_DRY_RUN=1)."
            ) from exc

        now = int(time.time())
        header = {"alg": "RS256", "typ": "JWT"}
        claim = {
            "iss": sa["client_email"],
            "scope": "https://www.googleapis.com/auth/spreadsheets",
            "aud": "https://oauth2.googleapis.com/token",
            "iat": now,
            "exp": now + 3600,
        }

        def b64(data: bytes) -> str:
            return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

        signing_input = f"{b64(json.dumps(header, separators=(',', ':')).encode())}."
        signing_input += b64(json.dumps(claim, separators=(',', ':')).encode())
        key = serialization.load_pem_private_key(sa["private_key"].encode("utf-8"), password=None)
        signature = key.sign(signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
        assertion = signing_input + "." + b64(signature)

        body = urllib.parse.urlencode(
            {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}
        ).encode()
        req = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        opener = self.transport or urllib.request.urlopen
        with opener(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        token = payload.get("access_token")
        if not token:
            raise RuntimeError("Google token endpoint did not return access_token")
        return token

    def _append_live(self, row: list[str]) -> str:
        spreadsheet_id = os.environ.get("GOOGLE_SHEETS_SPREADSHEET_ID", "").strip()
        sheet_range = os.environ.get("GOOGLE_SHEETS_RANGE", "Leads!A:Z").strip()
        if not spreadsheet_id:
            raise RuntimeError("GOOGLE_SHEETS_SPREADSHEET_ID is required for live Sheets pushes")

        sa = self._load_service_account()
        token = self._access_token(sa)
        url = (
            f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/"
            f"{urllib.parse.quote(sheet_range)}:append?valueInputOption=USER_ENTERED"
        )
        payload = json.dumps({"values": [row]}).encode("utf-8")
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
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Sheets API HTTP {exc.code}: {detail}") from exc
        return str(data.get("updates", {}).get("updatedRange") or data.get("spreadsheetId") or "ok")
