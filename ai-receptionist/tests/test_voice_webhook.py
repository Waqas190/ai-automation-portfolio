"""Voice platform webhook / tool dispatch tests (no paid accounts)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from calendar_store import InMemoryCalendar
from messaging import TwilioAdapter
from receptionist import ReceptionistEngine, load_business, tool_definitions
from textback import MissedCallTextBack
from voice_webhook import VoiceApp, verify_secret


def _app() -> VoiceApp:
    business = load_business()
    engine = ReceptionistEngine(
        business=business,
        calendar=InMemoryCalendar(now=datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc)),
    )
    textback = MissedCallTextBack(business=business, messenger=TwilioAdapter(dry_run=True))
    return VoiceApp(engine=engine, textback=textback, webhook_secret="secret123")


def test_tool_definitions_cover_booking_engine() -> None:
    names = {t["name"] for t in tool_definitions()}
    assert {"start_call", "handle_utterance", "list_open_slots", "get_call_summary"} <= names


def test_vapi_tool_calls_payload() -> None:
    app = _app()
    payload = {
        "message": {
            "type": "tool-calls",
            "toolCalls": [
                {
                    "id": "call_1",
                    "function": {
                        "name": "start_call",
                        "arguments": {"call_id": "vapi_call_9"},
                    },
                }
            ],
        }
    }
    out = app.handle_platform_payload("vapi", payload)
    assert out["results"][0]["toolCallId"] == "call_1"
    assert out["results"][0]["result"]["intent"] == "greeting"
    assert "AI" in out["results"][0]["result"]["text"]


def test_retell_handle_utterance_books() -> None:
    app = _app()
    app.dispatch_tool("start_call", {"call_id": "retell_1"})
    # Drive the flow through tool dispatch.
    steps = [
        "routine",
        "Sam Taylor",
        "07700900123",
        "M14 5AB",
        "Dripping tap in the bathroom",
        "this week",
    ]
    last = None
    for text in steps:
        last = app.dispatch_tool(
            "handle_utterance", {"call_id": "retell_1", "text": text}
        )
    assert last["intent"] == "offer_slots"
    slot_id = last["slots"].get("slot_id") or app.engine.get_session("retell_1")["offered_slots"][0][
        "id"
    ]
    app.dispatch_tool("handle_utterance", {"call_id": "retell_1", "text": slot_id})
    booked = app.handle_platform_payload(
        "retell",
        {
            "name": "handle_utterance",
            "args": {"call_id": "retell_1", "text": "yes"},
            "call": {"call_id": "retell_1"},
        },
    )
    assert booked["result"]["intent"] == "booked"
    summary = app.dispatch_tool("get_call_summary", {"call_id": "retell_1"})
    assert "Sam Taylor" in summary["summary"]


def test_missed_call_tool() -> None:
    app = _app()
    result = app.dispatch_tool(
        "missed_call_textback",
        {
            "phone": "+447700900555",
            "call_id": "CA123",
        },
    )
    # Quiet-hours depend on "now"; force path via service for determinism in textback tests.
    # Here we only assert the tool is reachable and returns a decision key.
    assert "decision" in result


def test_verify_secret() -> None:
    assert verify_secret("secret123", "secret123") is True
    assert verify_secret("nope", "secret123") is False
    assert verify_secret(None, "") is True


def test_integration_json_files_are_valid() -> None:
    from pathlib import Path

    base = Path(__file__).resolve().parents[1] / "integrations"
    for name in ("vapi_assistant.json", "retell_agent.json"):
        data = json.loads((base / name).read_text(encoding="utf-8"))
        assert isinstance(data, dict)
        dumped = json.dumps(data)
        assert "YOUR_" in dumped or "REPLACE_" in dumped
        assert "whirlpool" not in dumped.lower()
