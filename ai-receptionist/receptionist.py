"""Intent / slot-filling AI receptionist for a trades call flow (stdlib only)."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from calendar_store import Booking, CalendarAdapter, InMemoryCalendar, new_booking_id

ROOT = Path(__file__).resolve().parent
SAMPLE_DIR = ROOT / "sample_data"
DEFAULT_BUSINESS = SAMPLE_DIR / "business.json"

PHONE_RE = re.compile(
    r"(?:\+|00)?(?:44|61)?[\s-]?(?:\(?0?\d\)?[\s-]?){8,12}\d"
)
POSTCODE_RE = re.compile(
    r"\b([A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}|[A-Z]{1,2}\d[A-Z\d]?)\b",
    re.IGNORECASE,
)
SLOT_ID_RE = re.compile(r"\b(?:slot|gcal)_[a-z0-9_]+\b", re.IGNORECASE)
CORRECTION_RE = re.compile(
    r"\b(?:actually|sorry|i meant|correction|change (?:that|it|my)|not \w+,? (?:it'?s|its))\b",
    re.IGNORECASE,
)

STEPS = (
    "greeting",
    "job_type",
    "name",
    "phone",
    "location",
    "description",
    "urgency",
    "offer_slots",
    "confirm",
    "done",
)


@dataclass
class TurnResult:
    text: str
    intent: str
    step: str
    slots: dict[str, Any]
    handoff: bool = False
    booking: dict[str, Any] | None = None
    summary: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_business(path: Path | None = None) -> dict[str, Any]:
    target = path or DEFAULT_BUSINESS
    return json.loads(target.read_text(encoding="utf-8"))


class ReceptionistEngine:
    """One-language slot-filling call flow with booking and human handover."""

    def __init__(
        self,
        business: dict[str, Any] | None = None,
        calendar: CalendarAdapter | None = None,
    ) -> None:
        self.business = business or load_business()
        self.calendar = calendar or InMemoryCalendar(
            duration_minutes=int(self.business.get("slot_duration_minutes", 90))
        )
        self._sessions: dict[str, dict[str, Any]] = {}

    def start_call(self, call_id: str | None = None) -> TurnResult:
        cid = call_id or f"call_{uuid.uuid4().hex[:8]}"
        session = self._new_session(cid)
        self._sessions[cid] = session
        disclosure = self.business["ai_disclosure"]
        recording = self.business.get("recording_notice", "")
        text = (
            f"Hello, thanks for calling {self.business['name']}. {disclosure} "
            f"{recording} Are you calling about an emergency, or a routine job?"
        ).strip()
        return TurnResult(
            text=text,
            intent="greeting",
            step="job_type",
            slots=dict(session["slots"]),
            meta={"call_id": cid, "ai_disclosed": True},
        )

    def handle(self, call_id: str, user_text: str) -> TurnResult:
        session = self._sessions.get(call_id)
        if session is None:
            started = self.start_call(call_id)
            session = self._sessions[call_id]
            # Continue into the same turn if the user already answered.
            if not (user_text or "").strip():
                return started

        session["turns"].append({"role": "user", "text": user_text})
        lower = (user_text or "").strip().lower()

        if self._wants_handover(lower):
            return self._handover(session, reason="caller_requested_human")

        # Allow mid-flow corrections to earlier slots.
        if CORRECTION_RE.search(user_text or "") or session.get("awaiting_correction"):
            corrected = self._apply_correction(session, user_text)
            if corrected:
                return corrected

        step = session["step"]
        if step == "job_type":
            return self._capture_job_type(session, user_text, lower)
        if step == "name":
            return self._capture_name(session, user_text)
        if step == "phone":
            return self._capture_phone(session, user_text)
        if step == "location":
            return self._capture_location(session, user_text)
        if step == "description":
            return self._capture_description(session, user_text)
        if step == "urgency":
            return self._capture_urgency(session, user_text, lower)
        if step == "offer_slots":
            return self._capture_slot_choice(session, user_text, lower)
        if step == "confirm":
            return self._confirm_booking(session, lower)
        if step == "done":
            return TurnResult(
                text="Your booking is already confirmed. Say 'human' if you need a person.",
                intent="already_done",
                step="done",
                slots=dict(session["slots"]),
                booking=session.get("booking"),
                summary=session.get("summary"),
            )
        return self._ask(session, "I am not sure where we are — emergency or routine job?", "job_type")

    def get_session(self, call_id: str) -> dict[str, Any] | None:
        return self._sessions.get(call_id)

    def owner_summary(self, call_id: str) -> str:
        session = self._sessions.get(call_id)
        if not session:
            return "No call found."
        return session.get("summary") or self._build_summary(session)

    # --- internals ---------------------------------------------------------

    def _new_session(self, call_id: str) -> dict[str, Any]:
        return {
            "call_id": call_id,
            "step": "job_type",
            "slots": {
                "job_type": None,
                "name": None,
                "phone": None,
                "postcode": None,
                "suburb": None,
                "in_service_area": None,
                "job_description": None,
                "urgency": None,
                "slot_id": None,
            },
            "turns": [],
            "handoff": False,
            "booking": None,
            "summary": None,
            "offered_slots": [],
        }

    def _ask(self, session: dict[str, Any], text: str, step: str, intent: str = "ask") -> TurnResult:
        session["step"] = step
        session["turns"].append({"role": "assistant", "text": text})
        return TurnResult(
            text=text,
            intent=intent,
            step=step,
            slots=dict(session["slots"]),
            handoff=session.get("handoff", False),
            booking=session.get("booking"),
            summary=session.get("summary"),
            meta={"call_id": session["call_id"]},
        )

    def _wants_handover(self, lower: str) -> bool:
        return any(k in lower for k in self.business.get("handover_keywords", []))

    def _is_emergency(self, lower: str) -> bool:
        return any(k in lower for k in self.business.get("emergency_keywords", []))

    def _handover(self, session: dict[str, Any], *, reason: str) -> TurnResult:
        session["handoff"] = True
        session["step"] = "done"
        session["summary"] = self._build_summary(session, handoff_reason=reason)
        text = (
            "I am connecting you with a person from our team now. "
            "If nobody is free immediately, someone will call you back shortly. "
            f"I have noted: {self._brief_slots(session)}."
        )
        session["turns"].append({"role": "assistant", "text": text})
        return TurnResult(
            text=text,
            intent="handoff",
            step="done",
            slots=dict(session["slots"]),
            handoff=True,
            summary=session["summary"],
            meta={"call_id": session["call_id"], "reason": reason},
        )

    def _capture_job_type(self, session: dict[str, Any], text: str, lower: str) -> TurnResult:
        if self._is_emergency(lower) or "emergency" in lower:
            session["slots"]["job_type"] = "emergency"
            session["slots"]["urgency"] = "emergency"
            # Emergency: still collect essentials, then escalate.
            return self._ask(
                session,
                "Understood — that sounds urgent. For safety: if you smell gas, "
                "leave the property and call the National Gas Emergency Service on 0800 111 999. "
                "Otherwise, what is your name?",
                "name",
                intent="emergency",
            )
        if any(w in lower for w in ("routine", "normal", "booking", "quote", "visit", "job", "boiler", "tap", "leak")):
            session["slots"]["job_type"] = "routine"
            return self._ask(session, "Happy to help. What is your name?", "name", intent="routine")
        return self._ask(
            session,
            "Sorry — is this an emergency (burst pipe, gas smell, no heating), or a routine job?",
            "job_type",
            intent="clarify_job_type",
        )

    def _capture_name(self, session: dict[str, Any], text: str) -> TurnResult:
        name = self._extract_name(text)
        if not name:
            return self._ask(session, "Sorry, I did not catch your name. Please say it again.", "name")
        session["slots"]["name"] = name
        return self._ask(
            session,
            f"Thanks, {name}. What is the best callback number for you?",
            "phone",
            intent="got_name",
        )

    def _capture_phone(self, session: dict[str, Any], text: str) -> TurnResult:
        phone = self._extract_phone(text)
        if not phone:
            return self._ask(
                session,
                "I need a phone number with at least eight digits. Please say or type it again.",
                "phone",
            )
        session["slots"]["phone"] = phone
        return self._ask(
            session,
            "Got it. What is your postcode (or suburb if you are in Australia)?",
            "location",
            intent="got_phone",
        )

    def _capture_location(self, session: dict[str, Any], text: str) -> TurnResult:
        area = self.business.get("service_area", {})
        postcode = self._extract_postcode(text)
        suburb = None
        in_area = False
        if postcode:
            compact = re.sub(r"\s+", "", postcode).upper()
            # Match outward code prefixes in the allow-list.
            for allowed in area.get("postcodes", []):
                if compact.startswith(allowed.upper()):
                    in_area = True
                    break
            # Pretty UK format: outward + space + inward when full.
            if len(compact) > 3:
                district = f"{compact[:-3]} {compact[-3:]}"
            else:
                district = compact
            session["slots"]["postcode"] = district
        else:
            # Suburb / free-text area (AU demo list + soft UK place names).
            cleaned = text.strip()
            for name in area.get("suburbs_au_demo", []):
                if name.lower() in cleaned.lower():
                    suburb = name
                    in_area = True
                    break
            if not suburb and len(cleaned) >= 3:
                suburb = cleaned.title()
            session["slots"]["suburb"] = suburb

        if not postcode and not suburb:
            return self._ask(
                session,
                "Please share a UK postcode like M14 5AB, or a suburb name.",
                "location",
            )

        session["slots"]["in_service_area"] = in_area
        if not in_area:
            session["summary"] = self._build_summary(session, handoff_reason="out_of_area")
            text_out = (
                "Thanks — that looks outside our usual service area. "
                "I will leave your details for the owner to advise, and hand you to a person if available."
            )
            session["handoff"] = True
            session["step"] = "done"
            session["turns"].append({"role": "assistant", "text": text_out})
            return TurnResult(
                text=text_out,
                intent="out_of_area",
                step="done",
                slots=dict(session["slots"]),
                handoff=True,
                summary=session["summary"],
                meta={"call_id": session["call_id"]},
            )

        where = session["slots"].get("postcode") or session["slots"].get("suburb")
        return self._ask(
            session,
            f"Great, we cover {where}. Briefly, what is the job?",
            "description",
            intent="in_area",
        )

    def _capture_description(self, session: dict[str, Any], text: str) -> TurnResult:
        desc = (text or "").strip()
        if len(desc) < 5:
            return self._ask(
                session,
                "Please describe the problem in a short sentence (for example: dripping kitchen tap).",
                "description",
            )
        session["slots"]["job_description"] = desc
        if session["slots"].get("job_type") == "emergency":
            # Skip urgency question; escalate after essentials.
            return self._handover(session, reason="emergency_escalation")
        return self._ask(
            session,
            "How urgent is this — today, this week, or flexible?",
            "urgency",
            intent="got_description",
        )

    def _capture_urgency(self, session: dict[str, Any], text: str, lower: str) -> TurnResult:
        if any(w in lower for w in ("today", "asap", "urgent", "emergency")):
            urgency = "today"
        elif any(w in lower for w in ("week", "soon", "couple of days")):
            urgency = "this_week"
        elif any(w in lower for w in ("flex", "whenever", "no rush", "anytime")):
            urgency = "flexible"
        else:
            urgency = "this_week"
        session["slots"]["urgency"] = urgency
        return self._offer_slots(session)

    def _offer_slots(self, session: dict[str, Any]) -> TurnResult:
        slots = self.calendar.list_open_slots(limit=3)
        session["offered_slots"] = [s.to_dict() for s in slots]
        if not slots:
            session["summary"] = self._build_summary(session, handoff_reason="no_slots")
            text = (
                "I do not have an open visit slot right now. "
                "I will ask the owner to call you back with the next availability."
            )
            session["handoff"] = True
            session["step"] = "done"
            session["turns"].append({"role": "assistant", "text": text})
            return TurnResult(
                text=text,
                intent="no_slots",
                step="done",
                slots=dict(session["slots"]),
                handoff=True,
                summary=session["summary"],
                meta={"call_id": session["call_id"]},
            )
        listing = "; ".join(f"{s.id} ({s.label})" for s in slots)
        return self._ask(
            session,
            f"I can offer: {listing}. Which slot would you like? You can say the slot id.",
            "offer_slots",
            intent="offer_slots",
        )

    def _capture_slot_choice(self, session: dict[str, Any], text: str, lower: str) -> TurnResult:
        slot_id = None
        match = SLOT_ID_RE.search(text or "")
        if match:
            slot_id = match.group(0).lower()
        else:
            # Allow choosing by label fragment or first/second/third.
            offered = session.get("offered_slots") or []
            if "first" in lower and offered:
                slot_id = offered[0]["id"]
            elif "second" in lower and len(offered) > 1:
                slot_id = offered[1]["id"]
            elif "third" in lower and len(offered) > 2:
                slot_id = offered[2]["id"]
            else:
                for item in offered:
                    if item["label"].lower() in lower or item["id"].lower() in lower:
                        slot_id = item["id"]
                        break
        if not slot_id:
            return self._ask(
                session,
                "Please choose one of the offered slots by saying its id, or first/second/third.",
                "offer_slots",
                intent="clarify_slot",
            )
        session["slots"]["slot_id"] = slot_id
        label = next(
            (s["label"] for s in session.get("offered_slots", []) if s["id"] == slot_id),
            slot_id,
        )
        return self._ask(
            session,
            f"Confirm booking {label} for {session['slots'].get('name')}? Please say yes or no.",
            "confirm",
            intent="confirm_prompt",
        )

    def _confirm_booking(self, session: dict[str, Any], lower: str) -> TurnResult:
        if any(w in lower for w in ("no", "cancel", "stop", "wait")):
            session["slots"]["slot_id"] = None
            return self._offer_slots(session)
        if not any(w in lower for w in ("yes", "yeah", "yep", "confirm", "ok", "please")):
            return self._ask(session, "Please say yes to confirm, or no to pick another slot.", "confirm")

        from datetime import datetime, timezone

        slot_id = session["slots"]["slot_id"]
        placeholder = datetime.now(timezone.utc)
        booking = Booking(
            id=new_booking_id(),
            slot_id=slot_id,
            name=session["slots"]["name"],
            phone=session["slots"]["phone"],
            postcode=session["slots"].get("postcode") or session["slots"].get("suburb") or "",
            job_description=session["slots"]["job_description"],
            urgency=session["slots"].get("urgency") or "this_week",
            start=placeholder,
            end=placeholder,
        )
        try:
            booked = self.calendar.book_slot(slot_id, booking)
        except ValueError as exc:
            return self._ask(
                session,
                f"That slot is no longer free ({exc}). Let me offer others.",
                "offer_slots",
                intent="booking_conflict",
            )
        except KeyError:
            return self._ask(
                session,
                "I could not find that slot. Let me offer the open times again.",
                "offer_slots",
                intent="unknown_slot",
            )

        session["booking"] = booked.to_dict()
        session["step"] = "done"
        session["summary"] = self._build_summary(session)
        text = (
            f"Booked. {booked.name}, we will visit at {booked.start.strftime('%a %d %b %H:%M')} "
            f"(booking {booked.id}). I have sent a summary to the owner. "
            "Anything else, or shall I end the call?"
        )
        session["turns"].append({"role": "assistant", "text": text})
        return TurnResult(
            text=text,
            intent="booked",
            step="done",
            slots=dict(session["slots"]),
            booking=session["booking"],
            summary=session["summary"],
            meta={"call_id": session["call_id"]},
        )

    def _apply_correction(self, session: dict[str, Any], text: str) -> TurnResult | None:
        lower = (text or "").lower()
        phone = self._extract_phone(text)
        if phone:
            session["slots"]["phone"] = phone
            session["awaiting_correction"] = False
            return self._ask(
                session,
                f"Updated your number to {phone}. Shall we continue from where we were?",
                session["step"] if session["step"] != "done" else "description",
                intent="corrected_phone",
            )
        postcode = self._extract_postcode(text)
        if postcode:
            session["step"] = "location"
            session["awaiting_correction"] = False
            return self._capture_location(session, postcode)
        if "name" in lower or CORRECTION_RE.search(text or ""):
            name = self._extract_name(re.sub(CORRECTION_RE, " ", text))
            if name and name.lower() not in {"actually", "sorry", "correction"}:
                session["slots"]["name"] = name
                session["awaiting_correction"] = False
                return self._ask(
                    session,
                    f"Got it — I will use {name}. Continuing.",
                    session["step"],
                    intent="corrected_name",
                )
        # Soft prompt if they said "actually" without a clear slot.
        if CORRECTION_RE.search(text or ""):
            session["awaiting_correction"] = True
            return self._ask(
                session,
                "No problem — what should I correct: name, phone, or postcode?",
                session["step"],
                intent="await_correction",
            )
        return None

    def _extract_name(self, text: str) -> str | None:
        cleaned = (text or "").strip()
        if not cleaned:
            return None
        cleaned = re.sub(
            r"(?i)^(my name is|i am|i'm|this is|it's|its)\s+",
            "",
            cleaned,
        ).strip(" .,!")
        if len(cleaned) < 2:
            return None
        # Reject pure phone / postcode answers.
        if self._extract_phone(cleaned) and len(re.sub(r"\d", "", cleaned)) < 2:
            return None
        if len(cleaned.split()) > 5:
            cleaned = " ".join(cleaned.split()[:4])
        return cleaned.title()

    def _extract_phone(self, text: str) -> str | None:
        match = PHONE_RE.search(text or "")
        if not match:
            digits = re.sub(r"\D", "", text or "")
            if len(digits) >= 8:
                return digits
            return None
        raw = re.sub(r"[^\d+]", "", match.group(0))
        if raw.startswith("00"):
            raw = "+" + raw[2:]
        if len(re.sub(r"\D", "", raw)) < 8:
            return None
        return raw

    def _extract_postcode(self, text: str) -> str | None:
        match = POSTCODE_RE.search(text or "")
        return match.group(1).upper() if match else None

    def _brief_slots(self, session: dict[str, Any]) -> str:
        s = session["slots"]
        parts = [f"{k}={v}" for k, v in s.items() if v]
        return ", ".join(parts) if parts else "no details yet"

    def _build_summary(self, session: dict[str, Any], handoff_reason: str | None = None) -> str:
        s = session["slots"]
        lines = [
            f"Call summary — {self.business['name']}",
            f"Call id: {session['call_id']}",
            f"Name: {s.get('name') or '—'}",
            f"Phone: {s.get('phone') or '—'}",
            f"Location: {s.get('postcode') or s.get('suburb') or '—'}",
            f"In area: {s.get('in_service_area')}",
            f"Job type: {s.get('job_type') or '—'}",
            f"Urgency: {s.get('urgency') or '—'}",
            f"Description: {s.get('job_description') or '—'}",
        ]
        if session.get("booking"):
            b = session["booking"]
            lines.append(f"Booking: {b.get('id')} at {b.get('start')} (slot {b.get('slot_id')})")
        if session.get("handoff") or handoff_reason:
            lines.append(f"Handover: yes ({handoff_reason or 'requested'})")
        return "\n".join(lines)


# Tool surface for voice platforms (Vapi / Retell function calling).
def tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "start_call",
            "description": "Start a new receptionist call session and return the greeting with AI disclosure.",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_id": {"type": "string", "description": "Optional call id from the voice platform."}
                },
            },
        },
        {
            "name": "handle_utterance",
            "description": "Process one caller utterance in the slot-filling booking flow.",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_id": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["call_id", "text"],
            },
        },
        {
            "name": "list_open_slots",
            "description": "List open visit slots from the calendar adapter.",
            "parameters": {"type": "object", "properties": {"limit": {"type": "integer"}}},
        },
        {
            "name": "get_call_summary",
            "description": "Return the owner-facing call summary for a call id.",
            "parameters": {
                "type": "object",
                "properties": {"call_id": {"type": "string"}},
                "required": ["call_id"],
            },
        },
    ]
