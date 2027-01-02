"""Error / overdue alert adapter (Slack webhook or stdout dry-run)."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from .base import dry_run_enabled


class AlertAdapter:
    """Post operational alerts. Dry-run records messages locally."""

    name = "alerts"

    def __init__(self, *, dry_run: bool | None = None, transport: Any | None = None) -> None:
        self.dry_run = dry_run_enabled() if dry_run is None else dry_run
        self.transport = transport
        self.sent: list[str] = []

    def send(self, message: str) -> str:
        self.sent.append(message)
        if self.dry_run:
            return f"dry_run:{len(self.sent)}"

        webhook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
        if not webhook:
            # Fall back to stderr-style detail without failing the pipeline
            return "live_no_webhook:alert_recorded_locally"

        payload = json.dumps({"text": message}).encode("utf-8")
        req = urllib.request.Request(
            webhook,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        opener = self.transport or urllib.request.urlopen
        with opener(req, timeout=15) as resp:
            resp.read()
        return "slack_ok"
