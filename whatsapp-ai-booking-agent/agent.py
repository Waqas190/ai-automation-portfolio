"""Deterministic offline lead & booking agent (no API keys)."""

from __future__ import annotations

import csv
import json
import re
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SAMPLE_DIR = ROOT / "sample_data"
DEFAULT_OUTPUT = ROOT / "output"

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SLOT_ID_RE = re.compile(r"slot_[0-9a-z_]+", re.IGNORECASE)


@dataclass
class AgentReply:
    text: str
    intent: str
    handoff: bool = False
    booking_id: str | None = None
    lead_captured: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


class BookingAgent:
    """Rule-based agent: FAQ, qualify, book slots, hand off, log leads."""

    def __init__(
        self,
        business: dict | None = None,
        slots: dict | None = None,
        output_dir: Path | None = None,
    ) -> None:
        self.business = business or load_json(SAMPLE_DIR / "business.json")
        slots_doc = slots or load_json(SAMPLE_DIR / "slots.json")
        self.slots: list[dict] = deepcopy(slots_doc.get("slots", slots_doc if isinstance(slots_doc, list) else []))
        for slot in self.slots:
            slot.setdefault("booked_count", 1 if slot.get("booked") else 0)
            slot.setdefault("capacity", 1)
        self.output_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.bookings: list[dict] = []
        self.leads: list[dict] = []
        self.transcripts: list[dict] = []
        self._sessions: dict[str, dict] = {}

    def session_key(self, channel: str, sender: str) -> str:
        return f"{channel}:{sender}"

    def handle(
        self,
        text: str,
        *,
        channel: str = "cli",
        sender: str = "local",
        name: str = "",
    ) -> AgentReply:
        message = (text or "").strip()
        key = self.session_key(channel, sender)
        session = self._sessions.setdefault(
            key,
            {"name": name, "email": "", "pending_service": "", "channel": channel, "sender": sender},
        )
        if name:
            session["name"] = name

        email_match = EMAIL_RE.search(message)
        if email_match:
            session["email"] = email_match.group(0).lower()

        # If the user only sent an email after we offered a slot, finish that booking.
        if (
            email_match
            and session.get("pending_slot_id")
            and not SLOT_ID_RE.search(message)
            and not self._looks_like_booking(message.lower())
            and not self._wants_handoff(message.lower())
        ):
            reply = self._handle_booking(
                message,
                message.lower(),
                session,
                session.get("pending_slot_id"),
            )
            self.transcripts.append(
                {
                    "channel": channel,
                    "sender": sender,
                    "name": session.get("name") or name,
                    "user": message,
                    "assistant": reply.text,
                    "intent": reply.intent,
                    "handoff": reply.handoff,
                    "at": utc_now(),
                }
            )
            if reply.lead_captured or reply.handoff or reply.booking_id:
                self._ensure_lead(session, reply)
            return reply

        reply = self._route(message, session)
        self.transcripts.append(
            {
                "channel": channel,
                "sender": sender,
                "name": session.get("name") or name,
                "user": message,
                "assistant": reply.text,
                "intent": reply.intent,
                "handoff": reply.handoff,
                "at": utc_now(),
            }
        )
        if reply.lead_captured or reply.handoff or reply.booking_id:
            self._ensure_lead(session, reply)
        return reply

    def _route(self, message: str, session: dict) -> AgentReply:
        lower = message.lower()

        if self._wants_handoff(lower):
            return AgentReply(
                text=(
                    f"I will pass this to a human on the {self.business['name']} team. "
                    "Someone will follow up on this chat shortly. "
                    "If you have not already, share your email so we can reach you."
                ),
                intent="handoff",
                handoff=True,
                lead_captured=True,
            )

        faq = self._match_faq(lower)
        if faq and not any(word in lower for word in ("book", "reserve", "appointment", "slot")):
            return AgentReply(text=faq["answer"], intent="faq", meta={"faq_id": faq["id"]})

        slot_id = self._extract_slot_id(message)
        if slot_id or self._looks_like_booking(lower):
            return self._handle_booking(message, lower, session, slot_id)

        if any(word in lower for word in ("service", "services", "class", "classes", "offer")):
            return AgentReply(text=self._services_blurb(), intent="services")

        if any(word in lower for word in ("slot", "available", "availability", "when can")):
            return AgentReply(text=self._availability_blurb(), intent="offer_slots")

        return AgentReply(
            text=(
                f"Welcome to {self.business['name']}. "
                "Ask about hours, prices, location, or say you want to book a class. "
                "For anything complex, ask to speak to a human."
            ),
            intent="greeting",
        )

    def _handle_booking(self, message: str, lower: str, session: dict, slot_id: str | None) -> AgentReply:
        service_id = self._match_service(lower) or session.get("pending_service") or ""
        if service_id:
            session["pending_service"] = service_id

        if not slot_id:
            # Try to match already-booked slot language for double-book demos.
            if "4 april" in lower or "april 4" in lower or "4 aprile" in lower:
                slot_id = "slot_2026_04_04_10"
            else:
                open_slots = self.available_slots(service_id or None)
                if not open_slots:
                    return AgentReply(
                        text="I do not have an open slot for that right now. Ask for a human if you need another time.",
                        intent="unavailable",
                    )
                lines = [self._format_slot(s) for s in open_slots[:5]]
                return AgentReply(
                    text=(
                        "Here are open slots"
                        + (f" for {self._service_name(service_id)}" if service_id else "")
                        + ":\n- "
                        + "\n- ".join(lines)
                        + "\nReply with a slot id (for example slot_2026_04_01_10) and your email to confirm."
                    ),
                    intent="offer_slots",
                    meta={"slots": [s["id"] for s in open_slots[:5]]},
                )

        slot = self._find_slot(slot_id)
        if slot is None:
            return AgentReply(text=f"I could not find slot {slot_id}. Ask for availability to see open times.", intent="unavailable")

        if not self._slot_is_open(slot):
            return AgentReply(
                text=f"Sorry, {slot_id} is not available — it is already booked. Pick another open slot.",
                intent="unavailable",
                meta={"slot_id": slot_id},
            )

        if not session.get("email"):
            session["pending_service"] = slot.get("service_id") or service_id
            session["pending_slot_id"] = slot["id"]
            return AgentReply(
                text=f"{slot_id} is free. Reply with your email address to confirm the booking.",
                intent="need_email",
                meta={"slot_id": slot_id},
            )

        session.pop("pending_slot_id", None)
        booking = self._book(slot, session)
        return AgentReply(
            text=(
                f"Booked {self._service_name(slot['service_id'])} on {slot['starts_at']} "
                f"(booking {booking['id']}, slot {slot['id']}). "
                f"A confirmation will go to {session['email']}."
            ),
            intent="booked",
            booking_id=booking["id"],
            lead_captured=True,
            meta={"slot_id": slot["id"], "booking": booking},
        )

    def _book(self, slot: dict, session: dict) -> dict:
        if not self._slot_is_open(slot):
            raise RuntimeError(f"Slot {slot['id']} is not open")
        slot["booked_count"] = int(slot.get("booked_count") or 0) + 1
        if slot["booked_count"] >= int(slot.get("capacity") or 1):
            slot["booked"] = True
        booking = {
            "id": f"bk_{len(self.bookings) + 1:04d}",
            "slot_id": slot["id"],
            "service_id": slot["service_id"],
            "starts_at": slot["starts_at"],
            "ends_at": slot["ends_at"],
            "name": session.get("name") or "Guest",
            "email": session["email"],
            "channel": session.get("channel"),
            "sender": session.get("sender"),
            "created_at": utc_now(),
        }
        self.bookings.append(booking)
        return booking

    def available_slots(self, service_id: str | None = None) -> list[dict]:
        result = []
        for slot in self.slots:
            if service_id and slot.get("service_id") != service_id:
                continue
            if self._slot_is_open(slot):
                result.append(slot)
        return result

    def _slot_is_open(self, slot: dict) -> bool:
        capacity = int(slot.get("capacity") or 1)
        booked_count = int(slot.get("booked_count") or (1 if slot.get("booked") else 0))
        return booked_count < capacity and not (slot.get("booked") and capacity <= 1)

    def _find_slot(self, slot_id: str) -> dict | None:
        needle = slot_id.lower()
        for slot in self.slots:
            if str(slot.get("id", "")).lower() == needle:
                return slot
        return None

    def _match_faq(self, lower: str) -> dict | None:
        for faq in self.business.get("faqs", []):
            for phrase in faq.get("questions", []):
                if phrase.lower() in lower:
                    return faq
        return None

    def _match_service(self, lower: str) -> str:
        aliases = {
            "wheel-intro": ["wheel", "throwing", "intro wheel", "pottery class"],
            "glaze-clinic": ["glaze", "glazing"],
            "membership-tour": ["membership", "tour", "studio tour"],
        }
        for service_id, words in aliases.items():
            if any(word in lower for word in words):
                return service_id
        for service in self.business.get("services", []):
            if service["name"].lower() in lower or service["id"] in lower:
                return service["id"]
        return ""

    def _wants_handoff(self, lower: str) -> bool:
        return any(k in lower for k in self.business.get("handoff_keywords", []))

    def _looks_like_booking(self, lower: str) -> bool:
        return any(word in lower for word in ("book", "reserve", "appointment", "schedule me"))

    def _extract_slot_id(self, message: str) -> str | None:
        match = SLOT_ID_RE.search(message)
        return match.group(0).lower() if match else None

    def _service_name(self, service_id: str) -> str:
        for service in self.business.get("services", []):
            if service["id"] == service_id:
                return service["name"]
        return service_id or "appointment"

    def _services_blurb(self) -> str:
        lines = []
        for service in self.business.get("services", []):
            price = "free" if not service.get("price_eur") else f"€{service['price_eur']}"
            lines.append(f"{service['name']} ({service['duration_minutes']} min, {price})")
        return "Our bookable services:\n- " + "\n- ".join(lines)

    def _availability_blurb(self) -> str:
        open_slots = self.available_slots()
        if not open_slots:
            return "No open slots right now. Ask to speak to a human for a waitlist."
        lines = [self._format_slot(s) for s in open_slots[:6]]
        return "Open slots:\n- " + "\n- ".join(lines)

    def _format_slot(self, slot: dict) -> str:
        return f"{slot['id']}: {self._service_name(slot['service_id'])} at {slot['starts_at']}"

    def _ensure_lead(self, session: dict, reply: AgentReply) -> None:
        email = session.get("email") or ""
        lead = {
            "captured_at": utc_now(),
            "name": session.get("name") or "Guest",
            "email": email,
            "channel": session.get("channel"),
            "sender": session.get("sender"),
            "intent": reply.intent,
            "handoff": reply.handoff,
            "booking_id": reply.booking_id or "",
        }
        # Update existing lead for same sender+channel, else append.
        for existing in self.leads:
            if existing["channel"] == lead["channel"] and existing["sender"] == lead["sender"]:
                existing.update({k: v for k, v in lead.items() if v or k == "handoff"})
                return
        self.leads.append(lead)

    def write_outputs(self) -> dict:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        bookings_path = self.output_dir / "bookings.json"
        leads_path = self.output_dir / "leads.csv"
        transcripts_path = self.output_dir / "transcripts.json"
        summary_path = self.output_dir / "summary.json"

        bookings_path.write_text(json.dumps(self.bookings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        transcripts_path.write_text(
            json.dumps(self.transcripts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

        fieldnames = ["captured_at", "name", "email", "channel", "sender", "intent", "handoff", "booking_id"]
        with leads_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for lead in self.leads:
                writer.writerow(lead)

        summary = {
            "business": self.business.get("name"),
            "mode": "offline_mock",
            "bookings": len(self.bookings),
            "leads": len(self.leads),
            "handoffs": sum(1 for t in self.transcripts if t.get("handoff")),
            "transcript_turns": len(self.transcripts),
            "open_slots_remaining": len(self.available_slots()),
            "generated_at": utc_now(),
        }
        summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return summary


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
