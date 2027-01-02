"""Missed-call text-back with dedupe and quiet-hours handling."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from typing import Any, Literal
from zoneinfo import ZoneInfo

from messaging import Channel, OutboundMessage, TwilioAdapter

Decision = Literal["sent", "deduped", "quiet_hours", "invalid"]


@dataclass
class TextBackResult:
    decision: Decision
    message: OutboundMessage | None
    owner_notification: str | None
    reason: str
    call_id: str
    phone: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "message": self.message.to_dict() if self.message else None,
            "owner_notification": self.owner_notification,
            "reason": self.reason,
            "call_id": self.call_id,
            "phone": self.phone,
        }


@dataclass
class MissedCallTextBack:
    """When a call is missed, text the caller and notify the owner."""

    business: dict[str, Any]
    messenger: TwilioAdapter
    channel: Channel = "sms"
    dedupe_window_minutes: int = 120
    _recent: dict[str, datetime] = field(default_factory=dict)
    log: list[dict[str, Any]] = field(default_factory=list)

    def _tz(self) -> ZoneInfo:
        name = self.business.get("quiet_hours", {}).get("timezone") or self.business.get(
            "timezone", "Europe/London"
        )
        return ZoneInfo(name)

    def is_quiet_hours(self, when: datetime | None = None) -> bool:
        quiet = self.business.get("quiet_hours", {})
        start_h = int(quiet.get("start_hour", 21))
        end_h = int(quiet.get("end_hour", 8))
        local = (when or datetime.now(timezone.utc)).astimezone(self._tz())
        current = local.timetz().replace(tzinfo=None)
        start = time(start_h, 0)
        end = time(end_h, 0)
        if start_h > end_h:
            # Overnight window, e.g. 21:00–08:00.
            return current >= start or current < end
        return start <= current < end

    def _normalise_phone(self, phone: str) -> str:
        raw = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
        if raw.startswith("00"):
            raw = "+" + raw[2:]
        digits = "".join(ch for ch in raw if ch.isdigit())
        # UK national format 07… → +447…
        if digits.startswith("0") and len(digits) >= 10:
            digits = "44" + digits[1:]
        # AU national format 04… → +614…
        if digits.startswith("04") and len(digits) == 10:
            digits = "61" + digits[1:]
        if raw.startswith("+") or digits.startswith("44") or digits.startswith("61"):
            return "+" + digits if not digits.startswith("+") else digits
        return raw or digits

    def handle_missed_call(
        self,
        *,
        phone: str,
        call_id: str,
        when: datetime | None = None,
        force: bool = False,
        channel: Channel | None = None,
    ) -> TextBackResult:
        when = when or datetime.now(timezone.utc)
        phone_n = self._normalise_phone(phone)
        if not phone_n or len(phone_n) < 8:
            result = TextBackResult(
                decision="invalid",
                message=None,
                owner_notification=None,
                reason="Phone number missing or too short.",
                call_id=call_id,
                phone=phone,
            )
            self.log.append(result.to_dict())
            return result

        last = self._recent.get(phone_n)
        if last and not force:
            age_min = (when - last).total_seconds() / 60.0
            if age_min < self.dedupe_window_minutes:
                result = TextBackResult(
                    decision="deduped",
                    message=None,
                    owner_notification=(
                        f"Missed call from {phone_n} (call {call_id}) skipped text-back — "
                        f"already contacted {age_min:.0f} minutes ago."
                    ),
                    reason=f"Duplicate within {self.dedupe_window_minutes} minutes.",
                    call_id=call_id,
                    phone=phone_n,
                )
                self.log.append(result.to_dict())
                return result

        if self.is_quiet_hours(when) and not force:
            owner = (
                f"Missed call from {phone_n} during quiet hours "
                f"(call {call_id}). Text-back deferred — please review in the morning."
            )
            result = TextBackResult(
                decision="quiet_hours",
                message=None,
                owner_notification=owner,
                reason="Quiet hours — outbound text deferred.",
                call_id=call_id,
                phone=phone_n,
            )
            self.log.append(result.to_dict())
            return result

        template = self.business.get(
            "textback_template",
            "Sorry we missed your call. Reply or book here: {booking_link}",
        )
        body = template.format(
            booking_link=self.business.get("booking_link", "https://example.com/book")
        )
        msg = self.messenger.send(phone_n, body, channel=channel or self.channel)
        self._recent[phone_n] = when
        owner = (
            f"Missed call from {phone_n} (call {call_id}). "
            f"Text-back {'dry-run ' if msg.dry_run else ''}sent via {msg.channel} "
            f"(sid={msg.sid})."
        )
        result = TextBackResult(
            decision="sent",
            message=msg,
            owner_notification=owner,
            reason="Text-back sent.",
            call_id=call_id,
            phone=phone_n,
        )
        self.log.append(result.to_dict())
        return result
