#!/usr/bin/env python3
"""Run sample conversations offline and write bookings/leads/transcripts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from agent import SAMPLE_DIR, BookingAgent, load_json
from channels import MockChannelRouter

ROOT = Path(__file__).resolve().parent


def run_scripted(agent: BookingAgent, conversations: list[dict]) -> list[dict]:
    results = []
    for conv in conversations:
        channel = conv.get("channel") or "cli"
        sender = conv.get("from") or conv.get("id")
        name = conv.get("name") or ""
        turns_out = []
        for turn in conv.get("turns", []):
            if turn.get("role") != "user":
                continue
            reply = agent.handle(turn["text"], channel=channel, sender=sender, name=name)
            turns_out.append(
                {
                    "user": turn["text"],
                    "assistant": reply.text,
                    "intent": reply.intent,
                    "handoff": reply.handoff,
                    "booking_id": reply.booking_id,
                    "expect": turn.get("expect"),
                }
            )
        results.append({"id": conv.get("id"), "channel": channel, "turns": turns_out})
    return results


def run_webhook_smoke(agent: BookingAgent) -> dict:
    router = MockChannelRouter(agent)
    wa = router.handle_whatsapp(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "contacts": [{"wa_id": "393330000808", "profile": {"name": "Demo WhatsApp"}}],
                                "messages": [
                                    {
                                        "from": "393330000808",
                                        "id": "wamid.demo1",
                                        "text": {"body": "What are your prices?"},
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
    tg = router.handle_telegram(
        {
            "message": {
                "message_id": 1,
                "text": "Where are you located?",
                "chat": {"id": 9001},
                "from": {"id": 9001, "first_name": "Demo", "last_name": "Telegram"},
            }
        }
    )
    return {"whatsapp_intent": wa["intent"], "telegram_intent": tg["intent"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline booking-agent demo runner")
    parser.add_argument("--outdir", type=Path, default=ROOT / "output")
    parser.add_argument(
        "--conversations",
        type=Path,
        default=SAMPLE_DIR / "conversations.json",
        help="Sample multi-turn conversations JSON",
    )
    args = parser.parse_args(argv)

    agent = BookingAgent(output_dir=args.outdir)
    conversations = load_json(args.conversations).get("conversations", [])
    scripted = run_scripted(agent, conversations)
    smoke = run_webhook_smoke(agent)
    summary = agent.write_outputs()
    summary["scripted_conversations"] = len(scripted)
    summary["webhook_smoke"] = smoke
    (args.outdir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Demo complete: {summary['bookings']} bookings, "
        f"{summary['leads']} leads, {summary['transcript_turns']} turns → {args.outdir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
