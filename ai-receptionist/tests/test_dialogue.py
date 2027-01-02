"""Dialogue path tests: happy path, emergency, out-of-area, corrections, handover."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from calendar_store import InMemoryCalendar
from receptionist import ReceptionistEngine, load_business


@pytest.fixture
def engine() -> ReceptionistEngine:
    cal = InMemoryCalendar(now=datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc))
    return ReceptionistEngine(business=load_business(), calendar=cal)


def _book_happy_path(engine: ReceptionistEngine, call_id: str = "c1") -> object:
    start = engine.start_call(call_id)
    assert start.intent == "greeting"
    assert "AI" in start.text or "ai" in start.text.lower()
    engine.handle(call_id, "Routine job please")
    engine.handle(call_id, "My name is Sam Taylor")
    engine.handle(call_id, "07700900123")
    engine.handle(call_id, "M14 5AB")
    engine.handle(call_id, "Kitchen tap is dripping constantly")
    offer = engine.handle(call_id, "This week is fine")
    assert offer.intent == "offer_slots"
    slot_id = engine.get_session(call_id)["offered_slots"][0]["id"]
    engine.handle(call_id, f"I will take {slot_id}")
    booked = engine.handle(call_id, "yes confirm")
    return booked


def test_greeting_includes_ai_disclosure(engine: ReceptionistEngine) -> None:
    turn = engine.start_call("g1")
    assert turn.meta["ai_disclosed"] is True
    assert "AI receptionist" in turn.text
    assert turn.step == "job_type"


def test_happy_path_books_slot(engine: ReceptionistEngine) -> None:
    booked = _book_happy_path(engine, "happy")
    assert booked.intent == "booked"
    assert booked.booking is not None
    assert booked.booking["name"] == "Sam Taylor"
    assert "M14" in booked.booking["postcode"]
    summary = engine.owner_summary("happy")
    assert "Sam Taylor" in summary
    assert "Booking:" in summary


def test_emergency_escalates_to_handover(engine: ReceptionistEngine) -> None:
    engine.start_call("em1")
    r1 = engine.handle("em1", "Emergency — burst pipe flooding the kitchen")
    assert r1.intent == "emergency"
    assert "0800 111 999" in r1.text or "gas" in r1.text.lower()
    engine.handle("em1", "Jordan Lee")
    engine.handle("em1", "+447700900999")
    engine.handle("em1", "M20 2RN")
    final = engine.handle("em1", "Water pouring from under the sink")
    assert final.handoff is True
    assert final.intent == "handoff"
    assert "emergency" in (final.summary or "").lower() or "Handover" in (final.summary or "")


def test_out_of_area_postcode(engine: ReceptionistEngine) -> None:
    engine.start_call("ooa")
    engine.handle("ooa", "routine")
    engine.handle("ooa", "Priya Shah")
    engine.handle("ooa", "07700900444")
    result = engine.handle("ooa", "SW1A 1AA")
    assert result.intent == "out_of_area"
    assert result.handoff is True
    assert result.slots["in_service_area"] is False


def test_in_area_suburb_australia_demo_list(engine: ReceptionistEngine) -> None:
    engine.start_call("au1")
    engine.handle("au1", "routine booking")
    engine.handle("au1", "Chris Ng")
    engine.handle("au1", "+61415000111")
    result = engine.handle("au1", "We are in Parramatta")
    assert result.intent == "in_area"
    assert result.slots["in_service_area"] is True


def test_no_slots_triggers_handover() -> None:
    empty = InMemoryCalendar(
        now=datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc),
        seed_slots=[
            {
                "id": "slot_taken",
                "start": "2026-04-08T09:00:00+00:00",
                "end": "2026-04-08T10:30:00+00:00",
                "label": "taken",
                "booked": True,
            }
        ],
    )
    engine = ReceptionistEngine(calendar=empty)
    engine.start_call("noslot")
    engine.handle("noslot", "routine")
    engine.handle("noslot", "Alex")
    engine.handle("noslot", "07700900111")
    engine.handle("noslot", "M1 1AE")
    engine.handle("noslot", "Boiler service needed")
    result = engine.handle("noslot", "flexible")
    assert result.intent == "no_slots"
    assert result.handoff is True


def test_interruption_correction_of_phone(engine: ReceptionistEngine) -> None:
    engine.start_call("fix")
    engine.handle("fix", "routine")
    engine.handle("fix", "Morgan Reid")
    engine.handle("fix", "07700900111")
    engine.handle("fix", "M14 5AB")
    engine.handle("fix", "Radiator not heating")
    engine.handle("fix", "this week")
    # Mid-flow correction before choosing a slot.
    fixed = engine.handle("fix", "Actually my number is 07700900999")
    assert fixed.intent == "corrected_phone"
    assert engine.get_session("fix")["slots"]["phone"].endswith("999")


def test_explicit_human_handover(engine: ReceptionistEngine) -> None:
    engine.start_call("hum")
    engine.handle("hum", "routine")
    result = engine.handle("hum", "Can I speak to a real person please")
    assert result.intent == "handoff"
    assert result.handoff is True


def test_name_and_postcode_correction_prompt(engine: ReceptionistEngine) -> None:
    engine.start_call("corr")
    engine.handle("corr", "routine")
    engine.handle("corr", "Jamie")
    prompted = engine.handle("corr", "Actually, sorry — correction")
    assert prompted.intent == "await_correction"
    renamed = engine.handle("corr", "My name is Jamie Cole")
    assert renamed.intent == "corrected_name"
    assert engine.get_session("corr")["slots"]["name"] == "Jamie Cole"
