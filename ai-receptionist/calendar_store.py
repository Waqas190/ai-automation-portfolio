"""Calendar adapters: in-memory (default/tests) and Google Calendar (env credentials)."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol
from urllib import error, request


@dataclass
class TimeSlot:
    id: str
    start: datetime
    end: datetime
    label: str
    booked: bool = False
    booking_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "label": self.label,
            "booked": self.booked,
            "booking_id": self.booking_id,
        }


@dataclass
class Booking:
    id: str
    slot_id: str
    name: str
    phone: str
    postcode: str
    job_description: str
    urgency: str
    start: datetime
    end: datetime
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["start"] = self.start.isoformat()
        data["end"] = self.end.isoformat()
        return data


class CalendarAdapter(Protocol):
    def list_open_slots(self, *, limit: int = 5) -> list[TimeSlot]: ...

    def book_slot(self, slot_id: str, booking: Booking) -> Booking: ...

    def get_booking(self, booking_id: str) -> Booking | None: ...

    def list_bookings(self) -> list[Booking]: ...


def _parse_dt(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class InMemoryCalendar:
    """Deterministic calendar used by demos and tests."""

    def __init__(
        self,
        *,
        now: datetime | None = None,
        slot_hours: list[int] | None = None,
        days_ahead: int = 5,
        duration_minutes: int = 90,
        seed_slots: list[dict[str, Any]] | None = None,
    ) -> None:
        self.now = now or datetime(2026, 4, 7, 9, 0, tzinfo=timezone.utc)
        self.duration = timedelta(minutes=duration_minutes)
        self._slots: dict[str, TimeSlot] = {}
        self._bookings: dict[str, Booking] = {}
        if seed_slots:
            for raw in seed_slots:
                slot = TimeSlot(
                    id=raw["id"],
                    start=_parse_dt(raw["start"]),
                    end=_parse_dt(raw["end"]),
                    label=raw.get("label") or raw["id"],
                    booked=bool(raw.get("booked")),
                    booking_id=raw.get("booking_id"),
                )
                self._slots[slot.id] = slot
        else:
            hours = slot_hours or [9, 11, 14]
            day = self.now.date()
            added = 0
            while added < days_ahead:
                # Skip Sundays in the sample diary.
                if day.weekday() != 6:
                    for hour in hours:
                        start = datetime(
                            day.year, day.month, day.day, hour, 0, tzinfo=timezone.utc
                        )
                        if start <= self.now:
                            continue
                        slot_id = f"slot_{start.strftime('%Y_%m_%d_%H')}"
                        self._slots[slot_id] = TimeSlot(
                            id=slot_id,
                            start=start,
                            end=start + self.duration,
                            label=start.strftime("%a %d %b %H:%M"),
                        )
                    added += 1
                day += timedelta(days=1)

    def list_open_slots(self, *, limit: int = 5) -> list[TimeSlot]:
        open_slots = [s for s in self._slots.values() if not s.booked and s.start > self.now]
        open_slots.sort(key=lambda s: s.start)
        return open_slots[:limit]

    def book_slot(self, slot_id: str, booking: Booking) -> Booking:
        slot = self._slots.get(slot_id)
        if slot is None:
            raise KeyError(f"Unknown slot: {slot_id}")
        if slot.booked:
            raise ValueError(f"Slot already booked: {slot_id}")
        # Conflict: overlapping booked slots.
        for other in self._slots.values():
            if other.booked and other.id != slot_id:
                if other.start < slot.end and slot.start < other.end:
                    raise ValueError(f"Booking conflicts with {other.id}")
        slot.booked = True
        slot.booking_id = booking.id
        booking.slot_id = slot_id
        booking.start = slot.start
        booking.end = slot.end
        self._bookings[booking.id] = booking
        return booking

    def get_booking(self, booking_id: str) -> Booking | None:
        return self._bookings.get(booking_id)

    def list_bookings(self) -> list[Booking]:
        return list(self._bookings.values())

    def mark_booked(self, slot_id: str) -> None:
        slot = self._slots[slot_id]
        slot.booked = True


class GoogleCalendarAdapter:
    """Google Calendar API adapter.

    Uses a service-account JSON path (`GOOGLE_SERVICE_ACCOUNT_JSON`) or a bearer
    token (`GOOGLE_ACCESS_TOKEN`). Without credentials, construction raises so
    callers can fall back to InMemoryCalendar.
    """

    API_BASE = "https://www.googleapis.com/calendar/v3"

    def __init__(
        self,
        *,
        calendar_id: str | None = None,
        access_token: str | None = None,
        service_account_json: str | Path | None = None,
        now: datetime | None = None,
        duration_minutes: int = 90,
        http_post=None,
        http_get=None,
    ) -> None:
        self.calendar_id = calendar_id or os.getenv("GOOGLE_CALENDAR_ID", "primary")
        self.now = now or datetime.now(timezone.utc)
        self.duration = timedelta(minutes=duration_minutes)
        self._bookings: dict[str, Booking] = {}
        self._slots: dict[str, TimeSlot] = {}
        self._http_post = http_post or _http_json_request
        self._http_get = http_get or _http_json_request

        token = access_token or os.getenv("GOOGLE_ACCESS_TOKEN")
        sa_path = service_account_json or os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
        if token:
            self.access_token = token
        elif sa_path:
            # Real deployments exchange the service-account JWT for an access token.
            # Here we load the file to prove the path works, then require a token
            # helper or GOOGLE_ACCESS_TOKEN for live calls.
            path = Path(sa_path)
            if not path.is_file():
                raise FileNotFoundError(f"Service account JSON not found: {path}")
            self.service_account = json.loads(path.read_text(encoding="utf-8"))
            self.access_token = os.getenv("GOOGLE_ACCESS_TOKEN")
            if not self.access_token:
                raise RuntimeError(
                    "Service account file loaded; set GOOGLE_ACCESS_TOKEN "
                    "(or inject an access token) to call the Calendar API."
                )
        else:
            raise RuntimeError(
                "Google Calendar credentials missing. Set GOOGLE_ACCESS_TOKEN "
                "or GOOGLE_SERVICE_ACCOUNT_JSON."
            )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def list_open_slots(self, *, limit: int = 5) -> list[TimeSlot]:
        # FreeBusy query — real API path.
        time_min = self.now.isoformat().replace("+00:00", "Z")
        time_max = (self.now + timedelta(days=7)).isoformat().replace("+00:00", "Z")
        body = {
            "timeMin": time_min,
            "timeMax": time_max,
            "items": [{"id": self.calendar_id}],
        }
        url = f"{self.API_BASE}/freeBusy"
        payload = self._http_post(url, body, self._headers())
        busy = payload.get("calendars", {}).get(self.calendar_id, {}).get("busy", [])
        busy_ranges = [(_parse_dt(b["start"]), _parse_dt(b["end"])) for b in busy]

        slots: list[TimeSlot] = []
        cursor = self.now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        while len(slots) < limit and cursor < self.now + timedelta(days=7):
            if cursor.weekday() != 6 and cursor.hour in (9, 11, 14):
                end = cursor + self.duration
                conflict = any(b0 < end and cursor < b1 for b0, b1 in busy_ranges)
                if not conflict and cursor > self.now:
                    slot_id = f"gcal_{cursor.strftime('%Y%m%d%H%M')}"
                    slot = TimeSlot(
                        id=slot_id,
                        start=cursor,
                        end=end,
                        label=cursor.strftime("%a %d %b %H:%M"),
                    )
                    self._slots[slot_id] = slot
                    slots.append(slot)
            cursor += timedelta(hours=1)
        return slots

    def book_slot(self, slot_id: str, booking: Booking) -> Booking:
        slot = self._slots.get(slot_id)
        if slot is None:
            raise KeyError(f"Unknown slot: {slot_id}")
        if slot.booked:
            raise ValueError(f"Slot already booked: {slot_id}")
        event = {
            "summary": f"Job visit — {booking.name}",
            "description": (
                f"Phone: {booking.phone}\nPostcode: {booking.postcode}\n"
                f"Urgency: {booking.urgency}\n{booking.job_description}"
            ),
            "start": {"dateTime": slot.start.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": slot.end.isoformat(), "timeZone": "UTC"},
        }
        url = f"{self.API_BASE}/calendars/{self.calendar_id}/events"
        created = self._http_post(url, event, self._headers())
        booking.meta["google_event_id"] = created.get("id")
        slot.booked = True
        slot.booking_id = booking.id
        booking.slot_id = slot_id
        booking.start = slot.start
        booking.end = slot.end
        self._bookings[booking.id] = booking
        return booking

    def get_booking(self, booking_id: str) -> Booking | None:
        return self._bookings.get(booking_id)

    def list_bookings(self) -> list[Booking]:
        return list(self._bookings.values())


def _http_json_request(
    url: str,
    body: dict[str, Any] | None,
    headers: dict[str, str],
    method: str | None = None,
) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = request.Request(url, data=data, headers=headers, method=method or ("GET" if data is None else "POST"))
    try:
        with request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Google Calendar HTTP {exc.code}: {detail}") from exc


def build_calendar_from_env(**kwargs: Any) -> CalendarAdapter:
    """Prefer Google when credentials exist; otherwise in-memory."""
    if os.getenv("GOOGLE_ACCESS_TOKEN") or os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON"):
        try:
            return GoogleCalendarAdapter(**kwargs)
        except Exception:
            # Live credentials misconfigured — fall back for local demos.
            pass
    return InMemoryCalendar(**kwargs)


def new_booking_id() -> str:
    return f"bk_{uuid.uuid4().hex[:10]}"
