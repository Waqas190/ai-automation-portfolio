"""Mock WhatsApp and Telegram webhook handlers (offline, no API keys)."""

from __future__ import annotations

import json
from typing import Any

from agent import AgentReply, BookingAgent


def parse_whatsapp_webhook(payload: dict) -> dict[str, str]:
    """Extract sender/text from a Meta-style WhatsApp Cloud API webhook (fictional)."""
    try:
        entry = payload["entry"][0]
        change = entry["changes"][0]
        value = change["value"]
        message = value["messages"][0]
        contact = (value.get("contacts") or [{}])[0]
        return {
            "channel": "whatsapp",
            "sender": str(message.get("from") or contact.get("wa_id") or "unknown"),
            "name": str((contact.get("profile") or {}).get("name") or ""),
            "text": str((message.get("text") or {}).get("body") or ""),
            "message_id": str(message.get("id") or ""),
        }
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError(f"Invalid WhatsApp webhook payload: {exc}") from exc


def parse_telegram_webhook(payload: dict) -> dict[str, str]:
    """Extract sender/text from a Telegram Bot API update (fictional)."""
    try:
        message = payload.get("message") or payload.get("edited_message")
        if not message:
            raise KeyError("message")
        chat = message.get("chat") or {}
        user = message.get("from") or {}
        sender = str(user.get("id") or chat.get("id") or "unknown")
        name = " ".join(
            part for part in [user.get("first_name"), user.get("last_name")] if part
        ).strip()
        return {
            "channel": "telegram",
            "sender": f"tg_{sender}",
            "name": name,
            "text": str(message.get("text") or ""),
            "message_id": str(message.get("message_id") or ""),
        }
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid Telegram webhook payload: {exc}") from exc


def whatsapp_response_envelope(reply: AgentReply, to: str) -> dict[str, Any]:
    """Shape a mock WhatsApp outbound message (never sent in offline mode)."""
    return {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": reply.text},
        "meta": {
            "intent": reply.intent,
            "handoff": reply.handoff,
            "booking_id": reply.booking_id,
        },
    }


def telegram_response_envelope(reply: AgentReply, chat_id: str) -> dict[str, Any]:
    return {
        "method": "sendMessage",
        "chat_id": chat_id.removeprefix("tg_"),
        "text": reply.text,
        "meta": {
            "intent": reply.intent,
            "handoff": reply.handoff,
            "booking_id": reply.booking_id,
        },
    }


class MockChannelRouter:
    """Dispatch mock channel webhooks to the booking agent."""

    def __init__(self, agent: BookingAgent) -> None:
        self.agent = agent

    def handle_whatsapp(self, payload: dict) -> dict[str, Any]:
        parsed = parse_whatsapp_webhook(payload)
        reply = self.agent.handle(
            parsed["text"],
            channel="whatsapp",
            sender=parsed["sender"],
            name=parsed["name"],
        )
        return {
            "ok": True,
            "parsed": parsed,
            "reply": reply.text,
            "intent": reply.intent,
            "handoff": reply.handoff,
            "booking_id": reply.booking_id,
            "outbound": whatsapp_response_envelope(reply, parsed["sender"]),
        }

    def handle_telegram(self, payload: dict) -> dict[str, Any]:
        parsed = parse_telegram_webhook(payload)
        reply = self.agent.handle(
            parsed["text"],
            channel="telegram",
            sender=parsed["sender"],
            name=parsed["name"],
        )
        return {
            "ok": True,
            "parsed": parsed,
            "reply": reply.text,
            "intent": reply.intent,
            "handoff": reply.handoff,
            "booking_id": reply.booking_id,
            "outbound": telegram_response_envelope(reply, parsed["sender"]),
        }

    def handle_raw(self, channel: str, payload: dict | str) -> dict[str, Any]:
        if isinstance(payload, str):
            payload = json.loads(payload)
        if channel == "whatsapp":
            return self.handle_whatsapp(payload)
        if channel == "telegram":
            return self.handle_telegram(payload)
        raise ValueError(f"Unsupported channel: {channel}")
