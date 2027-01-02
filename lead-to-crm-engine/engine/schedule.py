"""Follow-up schedule (day 0 / 2 / 5) with overdue alerts."""

from __future__ import annotations

from datetime import date, timedelta

from .normalise import parse_timestamp


def followup_dates(received_at: str, as_of: date | None = None) -> tuple[str, str, str, str]:
    received = parse_timestamp(received_at).date()
    day0 = received
    day2 = received + timedelta(days=2)
    day5 = received + timedelta(days=5)
    today = as_of or date.today()
    alerts: list[str] = []
    if today > day0:
        alerts.append("day0_overdue")
    if today > day2:
        alerts.append("day2_overdue")
    if today > day5:
        alerts.append("day5_overdue")
    return day0.isoformat(), day2.isoformat(), day5.isoformat(), "|".join(alerts)
