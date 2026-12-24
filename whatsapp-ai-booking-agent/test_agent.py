"""Offline tests for the booking agent, channels, and demo outputs."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from agent import SAMPLE_DIR, BookingAgent, load_json
from channels import MockChannelRouter, parse_telegram_webhook, parse_whatsapp_webhook
from demo import run_scripted, run_webhook_smoke

ROOT = Path(__file__).resolve().parent


@pytest.fixture
def agent(tmp_path: Path) -> BookingAgent:
    return BookingAgent(output_dir=tmp_path / "output")


def test_faq_hours_and_prices(agent: BookingAgent) -> None:
    hours = agent.handle("Hi, what are your opening hours?", sender="u1")
    assert hours.intent == "faq"
    assert "Monday" in hours.text
    assert "Saturday" in hours.text

    prices = agent.handle("How much do classes cost?", sender="u2")
    assert prices.intent == "faq"
    assert "€55" in prices.text or "55" in prices.text


def test_offer_slots_and_book(agent: BookingAgent) -> None:
    offer = agent.handle("I want to book an intro wheel class", channel="cli", sender="booker", name="Marco Conti")
    assert offer.intent == "offer_slots"
    assert "slot_" in offer.text.lower()

    need_email = agent.handle("Book slot_2026_04_01_10 please", channel="cli", sender="booker")
    assert need_email.intent == "need_email"

    booked = agent.handle(
        "marco.conti@example.com",
        channel="cli",
        sender="booker",
        name="Marco Conti",
    )
    assert booked.intent == "booked"
    assert booked.booking_id
    assert "slot_2026_04_01_10" in booked.text
    assert len(agent.bookings) == 1
    assert agent.bookings[0]["email"] == "marco.conti@example.com"


def test_double_booking_prevented(agent: BookingAgent) -> None:
    # Pre-booked slot in sample data.
    reply = agent.handle(
        "Book slot_2026_04_04_10 for alex.guest@example.com",
        channel="web",
        sender="alex",
        name="Alex Guest",
    )
    assert reply.intent == "unavailable"
    assert "already" in reply.text.lower() or "not available" in reply.text.lower()
    assert agent.bookings == []

    # Book an open slot, then refuse a second book of the same id.
    first = agent.handle(
        "Book slot_2026_04_01_14 please. I am sam@example.com",
        channel="web",
        sender="sam",
        name="Sam",
    )
    assert first.intent == "booked"
    second = agent.handle(
        "Book slot_2026_04_01_14 again for other@example.com",
        channel="web",
        sender="other",
        name="Other",
    )
    assert second.intent == "unavailable"
    assert len(agent.bookings) == 1


def test_human_handoff(agent: BookingAgent) -> None:
    reply = agent.handle(
        "I need a wholesale invoice and to speak to a manager",
        channel="whatsapp",
        sender="+393330000707",
        name="Giulia Ferri",
    )
    assert reply.intent == "handoff"
    assert reply.handoff is True
    assert "human" in reply.text.lower() or "team" in reply.text.lower()
    summary = agent.write_outputs()
    assert summary["handoffs"] >= 1
    assert summary["leads"] >= 1


def test_lead_logging_csv(agent: BookingAgent, tmp_path: Path) -> None:
    agent.handle(
        "Book slot_2026_04_02_11. lead.demo@example.com",
        channel="telegram",
        sender="tg_1",
        name="Lead Demo",
    )
    agent.write_outputs()
    leads_path = tmp_path / "output" / "leads.csv"
    with leads_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows
    assert rows[0]["email"] == "lead.demo@example.com"
    assert rows[0]["channel"] == "telegram"
    assert (tmp_path / "output" / "bookings.json").is_file()
    assert (tmp_path / "output" / "transcripts.json").is_file()
    assert (tmp_path / "output" / "summary.json").is_file()


def test_parse_whatsapp_and_telegram_webhooks() -> None:
    wa = parse_whatsapp_webhook(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "contacts": [{"wa_id": "393330000606", "profile": {"name": "Elena Rossi"}}],
                                "messages": [
                                    {
                                        "from": "393330000606",
                                        "id": "wamid.1",
                                        "type": "text",
                                        "text": {"body": "What are your opening hours?"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ]
        }
    )
    assert wa["channel"] == "whatsapp"
    assert wa["sender"] == "393330000606"
    assert "hours" in wa["text"]

    tg = parse_telegram_webhook(
        {
            "message": {
                "message_id": 9,
                "text": "Where are you?",
                "chat": {"id": 42},
                "from": {"id": 42, "first_name": "Ada", "last_name": "Lovelace"},
            }
        }
    )
    assert tg["channel"] == "telegram"
    assert tg["sender"] == "tg_42"
    assert tg["name"] == "Ada Lovelace"


def test_mock_channel_router(agent: BookingAgent) -> None:
    router = MockChannelRouter(agent)
    wa = router.handle_whatsapp(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "contacts": [{"profile": {"name": "Elena"}}],
                                "messages": [
                                    {
                                        "from": "393330000606",
                                        "id": "wamid.2",
                                        "text": {"body": "parking options?"},
                                        "type": "text",
                                    }
                                ],
                            }
                        }
                    ]
                }
            ]
        }
    )
    assert wa["ok"] is True
    assert wa["intent"] == "faq"
    assert wa["outbound"]["messaging_product"] == "whatsapp"

    tg = router.handle_telegram(
        {
            "message": {
                "message_id": 3,
                "text": "I need to speak to a human about a complaint",
                "chat": {"id": 77},
                "from": {"id": 77, "first_name": "Taylor"},
            }
        }
    )
    assert tg["intent"] == "handoff"
    assert tg["handoff"] is True


def test_invalid_webhooks_raise() -> None:
    with pytest.raises(ValueError):
        parse_whatsapp_webhook({"entry": []})
    with pytest.raises(ValueError):
        parse_telegram_webhook({"update_id": 1})


def test_demo_scripted_conversations(tmp_path: Path) -> None:
    agent = BookingAgent(output_dir=tmp_path / "output")
    conversations = load_json(SAMPLE_DIR / "conversations.json")["conversations"]
    results = run_scripted(agent, conversations)
    assert len(results) == len(conversations)
    by_id = {row["id"]: row for row in results}
    assert by_id["conv_faq_hours"]["turns"][0]["intent"] == "faq"
    assert by_id["conv_book_wheel"]["turns"][-1]["intent"] == "booked"
    assert by_id["conv_handoff"]["turns"][0]["intent"] == "handoff"
    assert by_id["conv_double_book"]["turns"][0]["intent"] == "unavailable"
    smoke = run_webhook_smoke(agent)
    assert smoke["whatsapp_intent"] == "faq"
    assert smoke["telegram_intent"] == "faq"
    summary = agent.write_outputs()
    assert summary["bookings"] >= 1
    assert summary["leads"] >= 1


def test_sample_data_is_fictional() -> None:
    for name in ("business.json", "slots.json", "conversations.json"):
        text = (SAMPLE_DIR / name).read_text(encoding="utf-8").lower()
        assert "whirlpool" not in text
        assert "fabriano" not in text
        assert "sk-" not in text
    business = load_json(SAMPLE_DIR / "business.json")
    assert "example" in business["email"]
