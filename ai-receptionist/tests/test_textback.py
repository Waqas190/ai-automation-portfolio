"""Missed-call text-back: send, dedupe, quiet hours, Twilio dry-run."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from messaging import TwilioAdapter
from receptionist import load_business
from textback import MissedCallTextBack


@pytest.fixture
def service() -> MissedCallTextBack:
    return MissedCallTextBack(
        business=load_business(),
        messenger=TwilioAdapter(dry_run=True),
        channel="sms",
    )


def test_textback_dry_run_sends_and_notifies_owner(service: MissedCallTextBack) -> None:
    when = datetime(2026, 4, 7, 12, 0, tzinfo=timezone.utc)
    result = service.handle_missed_call(
        phone="+447700900555",
        call_id="CA_missed_1",
        when=when,
    )
    assert result.decision == "sent"
    assert result.message is not None
    assert result.message.dry_run is True
    assert "Sorry we missed" in result.message.body
    assert "Riverside" in result.message.body
    assert result.owner_notification is not None
    assert "CA_missed_1" in result.owner_notification
    assert len(service.messenger.sent) == 1


def test_textback_dedupe_within_window(service: MissedCallTextBack) -> None:
    when = datetime(2026, 4, 7, 12, 0, tzinfo=timezone.utc)
    first = service.handle_missed_call(phone="07700900555", call_id="CA1", when=when)
    assert first.decision == "sent"
    second = service.handle_missed_call(
        phone="+447700900555",
        call_id="CA2",
        when=when.replace(minute=30),
    )
    assert second.decision == "deduped"
    assert len(service.messenger.sent) == 1


def test_quiet_hours_defers_outbound(service: MissedCallTextBack) -> None:
    # 22:30 London in winter is UTC+0.
    when = datetime(2026, 1, 7, 22, 30, tzinfo=ZoneInfo("Europe/London")).astimezone(
        timezone.utc
    )
    result = service.handle_missed_call(
        phone="+447700900777",
        call_id="CA_quiet",
        when=when,
    )
    assert result.decision == "quiet_hours"
    assert result.message is None
    assert "quiet hours" in (result.owner_notification or "").lower()
    assert service.messenger.sent == []


def test_invalid_phone_rejected(service: MissedCallTextBack) -> None:
    result = service.handle_missed_call(phone="123", call_id="CA_bad")
    assert result.decision == "invalid"


def test_whatsapp_channel_prefix(service: MissedCallTextBack) -> None:
    when = datetime(2026, 4, 7, 12, 0, tzinfo=timezone.utc)
    result = service.handle_missed_call(
        phone="+447700900888",
        call_id="CA_wa",
        when=when,
        channel="whatsapp",
    )
    assert result.decision == "sent"
    assert result.message is not None
    assert result.message.to.startswith("whatsapp:")


def test_twilio_live_path_uses_injected_http() -> None:
    def fake_post(url, form, account_sid, auth_token):
        assert "Messages.json" in url
        assert form["To"] == "+447700900001"
        return {"sid": "SM123", "status": "queued"}

    adapter = TwilioAdapter(
        account_sid="ACaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        auth_token="token",
        from_number="+447700900000",
        dry_run=False,
        http_post=fake_post,
    )
    msg = adapter.send("+447700900001", "Hello", channel="sms")
    assert msg.sid == "SM123"
    assert msg.dry_run is False
