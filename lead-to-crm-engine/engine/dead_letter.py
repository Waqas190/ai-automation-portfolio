"""Dead-letter queue for failed CRM / Sheets pushes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class DeadLetterQueue:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.entries: list[dict[str, Any]] = []
        if path and path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                self.entries = raw

    def add(
        self,
        *,
        adapter: str,
        lead_id: str,
        reason: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = {
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "adapter": adapter,
            "lead_id": lead_id,
            "reason": reason,
            "payload": payload or {},
        }
        self.entries.append(entry)
        self._flush()
        return entry

    def _flush(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.entries, indent=2) + "\n", encoding="utf-8")
