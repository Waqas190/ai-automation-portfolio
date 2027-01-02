"""Shared adapter helpers."""

from __future__ import annotations

import os
from typing import Any


def env_flag(name: str, default: bool = True) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "dry-run", "dry_run"}


def dry_run_enabled() -> bool:
    """Dry-run is the safe default. Set LEAD_CRM_DRY_RUN=0 to attempt live calls."""
    raw = os.environ.get("LEAD_CRM_DRY_RUN")
    if raw is None:
        return True
    return raw.strip().lower() not in {"0", "false", "no", "off", "live"}


def require_env(*names: str) -> dict[str, str]:
    values: dict[str, str] = {}
    missing: list[str] = []
    for name in names:
        value = os.environ.get(name, "").strip()
        if not value:
            missing.append(name)
        else:
            values[name] = value
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    return values


def lead_row_for_export(lead: Any) -> dict[str, Any]:
    if hasattr(lead, "to_dict"):
        return lead.to_dict()
    return dict(lead)
