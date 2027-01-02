"""Calendar booking and conflict tests."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from calendar_store import Booking, GoogleCalendarAdapter, InMemoryCalendar, new_booking_id
from receptionist import ReceptionistEngine


def test_double_booking_conflict() -> None:
    cal = InMemoryCalendar(now=datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc))
    open_slots = cal.list_open_slots(limit=1)
    assert open_slots
    slot = open_slots[0]
    first = Booking(
        id=new_booking_id(),
        slot_id=slot.id,
        name="A",
        phone="07700900111",
        postcode="M1",
        job_description="Tap",
        urgency="this_week",
        start=slot.start,
        end=slot.end,
    )
    cal.book_slot(slot.id, first)
    second = Booking(
        id=new_booking_id(),
        slot_id=slot.id,
        name="B",
        phone="07700900222",
        postcode="M1",
        job_description="Tap",
        urgency="this_week",
        start=slot.start,
        end=slot.end,
    )
    with pytest.raises(ValueError, match="already booked"):
        cal.book_slot(slot.id, second)


def test_engine_surfaces_booking_conflict() -> None:
    cal = InMemoryCalendar(now=datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc))
    engine = ReceptionistEngine(calendar=cal)
    engine.start_call("b1")
    engine.handle("b1", "routine")
    engine.handle("b1", "Pat")
    engine.handle("b1", "07700900333")
    engine.handle("b1", "SK1 1AA")
    engine.handle("b1", "Replace stopcock")
    offer = engine.handle("b1", "this week")
    slot_id = offer.slots.get("slot_id") or engine.get_session("b1")["offered_slots"][0]["id"]
    # Pre-book the chosen slot underneath the engine.
    chosen = next(s for s in cal.list_open_slots(limit=5) if s.id == slot_id)
    # After offer, slots are still open; book directly then ask engine to confirm.
    engine.handle("b1", slot_id)
    cal.book_slot(
        slot_id,
        Booking(
            id="bk_external",
            slot_id=slot_id,
            name="Other",
            phone="1",
            postcode="M1",
            job_description="x",
            urgency="today",
            start=chosen.start,
            end=chosen.end,
        ),
    )
    conflict = engine.handle("b1", "yes")
    assert conflict.intent == "booking_conflict"
    assert conflict.step == "offer_slots"


def test_google_adapter_freebusy_and_create_with_fake_http() -> None:
    calls: list[tuple[str, dict]] = []

    def fake_http(url: str, body: dict, headers: dict, method: str | None = None) -> dict:
        calls.append((url, body))
        if "freeBusy" in url:
            return {
                "calendars": {
                    "primary": {
                        "busy": [
                            {
                                "start": "2026-04-08T09:00:00Z",
                                "end": "2026-04-08T10:30:00Z",
                            }
                        ]
                    }
                }
            }
        return {"id": "evt_123"}

    gcal = GoogleCalendarAdapter(
        access_token="test-token",
        now=datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc),
        http_post=fake_http,
        http_get=fake_http,
    )
    slots = gcal.list_open_slots(limit=3)
    assert slots
    assert all(s.start.isoformat() for s in slots)
    # Busy 09:00 on 8 Apr should not appear.
    assert all(not (s.start.day == 8 and s.start.hour == 9) for s in slots)

    booking = Booking(
        id="bk_g1",
        slot_id=slots[0].id,
        name="Sam",
        phone="07700900123",
        postcode="M14",
        job_description="Leak",
        urgency="today",
        start=slots[0].start,
        end=slots[0].end,
    )
    booked = gcal.book_slot(slots[0].id, booking)
    assert booked.meta["google_event_id"] == "evt_123"
    assert any("events" in url for url, _ in calls)


def test_google_adapter_requires_credentials() -> None:
    with pytest.raises(RuntimeError, match="credentials missing"):
        GoogleCalendarAdapter(access_token=None, service_account_json=None)
