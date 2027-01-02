"""Adapter dry-run, failure → dead-letter, and idempotency behaviour."""

from __future__ import annotations

from pathlib import Path

from engine.adapters.alerts import AlertAdapter
from engine.adapters.hubspot import HubSpotAdapter
from engine.adapters.sheets import GoogleSheetsAdapter
from engine.dead_letter import DeadLetterQueue
from engine.idempotency import IdempotencyStore
from engine.models import LeadRecord


def _lead(lead_id: str = "lead_0001") -> LeadRecord:
    return LeadRecord(
        lead_id=lead_id,
        idempotency_key=f"idem_{lead_id}",
        name="Helen Cartwright",
        email="helen.cartwright@example.com",
        phone="+447700900123",
        source="website_form",
        sources_merged="website_form",
        interest="Emergency plumbing",
        company="",
        region="uk",
        message="Urgent leak",
        received_at="2026-06-14T08:20:00+00:00",
        score=90,
        priority="hot",
        assigned_owner_id="owner_james",
        assigned_owner_name="James Whitaker",
        draft_reply="Hello Helen…",
        followup_day0="2026-06-14",
        followup_day2="2026-06-16",
        followup_day5="2026-06-19",
        overdue_alerts="",
    )


def test_sheets_dry_run_stages_row_and_is_idempotent(tmp_path: Path) -> None:
    store = IdempotencyStore(tmp_path / "idem.json")
    sheets = GoogleSheetsAdapter(dry_run=True, idempotency=store)
    lead = _lead()
    first = sheets.push(lead)
    second = sheets.push(lead)
    assert first.ok and first.mode == "dry_run"
    assert second.idempotent_replay is True
    assert len(sheets.mock_rows) == 1


def test_hubspot_dry_run_and_missing_contact_fields() -> None:
    hs = HubSpotAdapter(dry_run=True)
    ok = hs.push(_lead())
    assert ok.ok and ok.mode == "dry_run"
    bare = _lead("lead_bare")
    bare.email = ""
    bare.phone = ""
    failed = hs.push(bare)
    assert not failed.ok


def test_dead_letter_and_alert_on_forced_failure(tmp_path: Path) -> None:
    dlq = DeadLetterQueue(tmp_path / "dlq.json")
    alerts = AlertAdapter(dry_run=True)

    class BoomSheets(GoogleSheetsAdapter):
        def push(self, lead):  # type: ignore[override]
            from engine.models import PushResult

            return PushResult(
                ok=False,
                adapter="google_sheets",
                lead_id=lead.lead_id,
                mode="live",
                detail="simulated failure",
            )

    sheets = BoomSheets(dry_run=False)
    lead = _lead()
    result = sheets.push(lead)
    assert not result.ok
    entry = dlq.add(
        adapter="google_sheets",
        lead_id=lead.lead_id,
        reason=result.detail,
        payload=lead.to_dict(),
    )
    alerts.send(f"Sheets push failed for {lead.lead_id}: {result.detail}")
    assert entry["reason"] == "simulated failure"
    assert len(dlq.entries) == 1
    assert alerts.sent
    assert (tmp_path / "dlq.json").exists()


def test_hubspot_live_path_uses_transport(monkeypatch) -> None:
    class FakeResp:
        def __init__(self, payload: bytes):
            self._payload = payload

        def read(self):
            return self._payload

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    calls: list[str] = []

    def fake_urlopen(req, timeout=30):  # noqa: ANN001
        calls.append(req.full_url if hasattr(req, "full_url") else str(req))
        return FakeResp(b'{"id":"hs_99"}')

    monkeypatch.setenv("HUBSPOT_ACCESS_TOKEN", "pat-demo-token-not-real")
    monkeypatch.setenv("LEAD_CRM_DRY_RUN", "0")
    hs = HubSpotAdapter(dry_run=False, transport=fake_urlopen)
    result = hs.push(_lead("lead_live"))
    assert result.ok
    assert result.external_id == "hs_99"
    assert result.mode == "live"
    assert calls
