"""Twilio SMS / WhatsApp adapter. Dry-run by default (no network, no keys)."""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from urllib import error, parse, request

Channel = Literal["sms", "whatsapp"]


@dataclass
class OutboundMessage:
    to: str
    body: str
    channel: Channel
    dry_run: bool
    sid: str | None = None
    status: str = "queued"
    meta: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "to": self.to,
            "body": self.body,
            "channel": self.channel,
            "dry_run": self.dry_run,
            "sid": self.sid,
            "status": self.status,
            "meta": self.meta,
            "created_at": self.created_at,
        }


class TwilioAdapter:
    """Send SMS or WhatsApp via Twilio REST API, or log a dry-run message."""

    API_BASE = "https://api.twilio.com/2010-04-01"

    def __init__(
        self,
        *,
        account_sid: str | None = None,
        auth_token: str | None = None,
        from_number: str | None = None,
        whatsapp_from: str | None = None,
        dry_run: bool | None = None,
        http_post=None,
    ) -> None:
        self.account_sid = account_sid or os.getenv("TWILIO_ACCOUNT_SID", "")
        self.auth_token = auth_token or os.getenv("TWILIO_AUTH_TOKEN", "")
        self.from_number = from_number or os.getenv("TWILIO_FROM_NUMBER", "")
        self.whatsapp_from = whatsapp_from or os.getenv(
            "TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886"
        )
        env_dry = os.getenv("TWILIO_DRY_RUN", "true").lower() in {"1", "true", "yes"}
        if dry_run is None:
            # Dry-run unless explicitly disabled AND credentials are present.
            self.dry_run = env_dry or not (self.account_sid and self.auth_token and self.from_number)
        else:
            self.dry_run = dry_run
        self._http_post = http_post or _twilio_form_post
        self.sent: list[OutboundMessage] = []

    def send(
        self,
        to: str,
        body: str,
        *,
        channel: Channel = "sms",
    ) -> OutboundMessage:
        to_addr = to if channel == "sms" else (to if to.startswith("whatsapp:") else f"whatsapp:{to}")
        from_addr = self.from_number if channel == "sms" else self.whatsapp_from
        if self.dry_run:
            msg = OutboundMessage(
                to=to_addr,
                body=body,
                channel=channel,
                dry_run=True,
                sid=f"DRY{len(self.sent) + 1:08d}",
                status="dry_run",
                meta={"from": from_addr or "DRY_RUN_FROM"},
            )
            self.sent.append(msg)
            return msg

        if not self.account_sid or not self.auth_token or not from_addr:
            raise RuntimeError("Twilio credentials incomplete for live send.")

        url = f"{self.API_BASE}/Accounts/{self.account_sid}/Messages.json"
        form = {"To": to_addr, "From": from_addr, "Body": body}
        payload = self._http_post(url, form, self.account_sid, self.auth_token)
        msg = OutboundMessage(
            to=to_addr,
            body=body,
            channel=channel,
            dry_run=False,
            sid=payload.get("sid"),
            status=payload.get("status", "queued"),
            meta={"from": from_addr, "raw": payload},
        )
        self.sent.append(msg)
        return msg


def _twilio_form_post(
    url: str,
    form: dict[str, str],
    account_sid: str,
    auth_token: str,
) -> dict[str, Any]:
    data = parse.urlencode(form).encode("utf-8")
    token = base64.b64encode(f"{account_sid}:{auth_token}".encode("utf-8")).decode("ascii")
    headers = {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    req = request.Request(url, data=data, headers=headers, method="POST")
    try:
        with request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Twilio HTTP {exc.code}: {detail}") from exc
