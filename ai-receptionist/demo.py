#!/usr/bin/env python3
"""Replay a sample call script and a missed-call text-back (offline)."""

from __future__ import annotations

from datetime import datetime, timezone

from calendar_store import InMemoryCalendar
from messaging import TwilioAdapter
from receptionist import ReceptionistEngine, load_business
from textback import MissedCallTextBack


def main() -> None:
    business = load_business()
    engine = ReceptionistEngine(
        business=business,
        calendar=InMemoryCalendar(now=datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc)),
    )
    call_id = "demo_call"
    print("=== Call flow ===")
    turn = engine.start_call(call_id)
    print("AI:", turn.text)
    script = [
        "Routine job please",
        "Sam Taylor",
        "07700900123",
        "M14 5AB",
        "Kitchen tap dripping",
        "this week",
    ]
    for line in script:
        print("Caller:", line)
        turn = engine.handle(call_id, line)
        print("AI:", turn.text)
    session = engine.get_session(call_id)
    assert session is not None
    slot_id = session["offered_slots"][0]["id"]
    print("Caller:", slot_id)
    print("AI:", engine.handle(call_id, slot_id).text)
    print("Caller: yes")
    booked = engine.handle(call_id, "yes")
    print("AI:", booked.text)
    print()
    print("=== Owner summary ===")
    print(engine.owner_summary(call_id))
    print()
    print("=== Missed-call text-back (dry-run) ===")
    tb = MissedCallTextBack(business=business, messenger=TwilioAdapter(dry_run=True))
    result = tb.handle_missed_call(
        phone="+447700900555",
        call_id="CA_demo",
        when=datetime(2026, 4, 7, 12, 0, tzinfo=timezone.utc),
    )
    print(result.to_dict())


if __name__ == "__main__":
    main()
