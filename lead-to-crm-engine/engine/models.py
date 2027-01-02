"""Shared data models for the Lead-to-CRM engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Enquiry:
    """A raw multi-channel enquiry before scoring and CRM push."""

    source: str
    raw_id: str
    name: str
    email: str
    phone: str
    message: str
    received_at: str
    interest: str = ""
    company: str = ""
    region: str = ""  # uk | sg | au | ""
    channel_meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class LeadRecord:
    """A normalised, scored, assigned lead ready for CRM / Sheets."""

    lead_id: str
    idempotency_key: str
    name: str
    email: str
    phone: str
    source: str
    sources_merged: str
    interest: str
    company: str
    region: str
    message: str
    received_at: str
    score: int
    priority: str
    assigned_owner_id: str
    assigned_owner_name: str
    draft_reply: str
    followup_day0: str
    followup_day2: str
    followup_day5: str
    overdue_alerts: str
    duplicate_of: str = ""
    status: str = "new"
    notes: str = ""
    sheets_push: str = "pending"
    hubspot_push: str = "pending"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PushResult:
    """Outcome of a CRM / Sheets adapter call."""

    ok: bool
    adapter: str
    lead_id: str
    mode: str  # dry_run | live
    detail: str = ""
    external_id: str = ""
    idempotent_replay: bool = False


@dataclass
class PipelineResult:
    """Full pipeline output including dead-letter and push summaries."""

    leads: list[LeadRecord] = field(default_factory=list)
    duplicates_skipped: int = 0
    source_counts: dict[str, int] = field(default_factory=dict)
    priority_counts: dict[str, int] = field(default_factory=dict)
    push_results: list[PushResult] = field(default_factory=list)
    dead_letters: list[dict[str, Any]] = field(default_factory=list)
    alerts: list[str] = field(default_factory=list)
