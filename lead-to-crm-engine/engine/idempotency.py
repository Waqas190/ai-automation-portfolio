"""Simple file-backed idempotency store for CRM / Sheets pushes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class IdempotencyStore:
    """Remember successful push keys so retries do not create duplicates."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._seen: dict[str, dict[str, Any]] = {}
        if path and path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._seen = raw

    def has(self, key: str) -> bool:
        return key in self._seen

    def get(self, key: str) -> dict[str, Any] | None:
        return self._seen.get(key)

    def remember(self, key: str, payload: dict[str, Any]) -> None:
        self._seen[key] = payload
        self._flush()

    def _flush(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._seen, indent=2) + "\n", encoding="utf-8")
