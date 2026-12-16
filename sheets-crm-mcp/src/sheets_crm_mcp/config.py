"""Runtime settings. Secrets are read from the environment and never logged."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# src/sheets_crm_mcp/config.py -> project root is parents[2]
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    mode: str
    csv_path: Path
    spreadsheet_id: str
    sheet_name: str
    bearer_token: str
    json_response: bool
    allowed_hosts: tuple[str, ...]

    @property
    def auth_required(self) -> bool:
        return bool(self.bearer_token)


def load_settings() -> Settings:
    mode = os.environ.get("CRM_MODE", "mock").strip().lower() or "mock"
    if mode not in {"mock", "sheets"}:
        raise RuntimeError("CRM_MODE must be 'mock' or 'sheets'.")

    csv_raw = os.environ.get("CRM_CSV_PATH", "").strip()
    csv_path = Path(csv_raw) if csv_raw else PROJECT_ROOT / "sample" / "contacts.csv"
    if not csv_path.is_absolute():
        csv_path = (Path.cwd() / csv_path).resolve()

    hosts = tuple(
        host.strip()
        for host in os.environ.get("MCP_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    )
    return Settings(
        mode=mode,
        csv_path=csv_path,
        spreadsheet_id=os.environ.get("SPREADSHEET_ID", "").strip(),
        sheet_name=os.environ.get("SHEET_NAME", "Contacts").strip() or "Contacts",
        bearer_token=os.environ.get("MCP_BEARER_TOKEN", "").strip(),
        # SSE responses are the widely compatible streamable-HTTP default.
        # Set MCP_JSON_RESPONSE=true for a single JSON body, which is easier to curl.
        json_response=_flag("MCP_JSON_RESPONSE", False),
        allowed_hosts=hosts,
    )
