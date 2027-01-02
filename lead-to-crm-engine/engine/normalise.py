"""Normalise emails and phone numbers (E.164 for UK, Singapore, Australia)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NON_DIGIT_PLUS = re.compile(r"[^\d+]")
DIGITS_ONLY = re.compile(r"\D")

# Country calling codes and local mobile / landline heuristics
UK_CC = "44"
SG_CC = "65"
AU_CC = "61"


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def normalise_email(value: Any) -> str:
    email = clean_text(value).lower()
    return email


def is_valid_email(email: str) -> bool:
    return bool(email) and bool(EMAIL_RE.match(email))


def _strip_phone(raw: str) -> str:
    text = clean_text(raw)
    if not text:
        return ""
    digits = NON_DIGIT_PLUS.sub("", text)
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    return digits


def detect_region_from_phone(phone: str) -> str:
    """Return uk | sg | au | '' from an already partly cleaned phone."""
    p = phone.lstrip("+")
    if p.startswith(UK_CC):
        return "uk"
    if p.startswith(SG_CC):
        return "sg"
    if p.startswith(AU_CC):
        return "au"
    return ""


def normalise_phone(value: Any, region_hint: str = "") -> str:
    """Normalise to E.164 for UK (+44), Singapore (+65), Australia (+61).

    Local formats handled:
    - UK: 07xxx… → +447xxx… ; 44… without + → +44…
    - SG: 8/9-digit mobiles starting 8/9 → +65…
    - AU: 04xx… → +614… ; 61… without + → +61…
    """
    digits = _strip_phone(str(value) if value is not None else "")
    if not digits:
        return ""

    hint = (region_hint or "").strip().lower()
    bare = DIGITS_ONLY.sub("", digits)

    # Already international with +
    if digits.startswith("+"):
        return "+" + bare

    # Explicit country codes without +
    if bare.startswith(UK_CC) and len(bare) >= 11:
        return "+" + bare
    if bare.startswith(SG_CC) and len(bare) >= 10:
        return "+" + bare
    if bare.startswith(AU_CC) and len(bare) >= 11:
        return "+" + bare

    # Local UK mobile / national
    if hint == "uk" or (bare.startswith("07") and len(bare) == 11):
        if bare.startswith("0"):
            return "+" + UK_CC + bare[1:]
        return "+" + UK_CC + bare

    # Local AU mobile
    if hint == "au" or (bare.startswith("04") and len(bare) == 10):
        if bare.startswith("0"):
            return "+" + AU_CC + bare[1:]
        return "+" + AU_CC + bare

    # Local SG (8 digits, typically starting 6/8/9)
    if hint == "sg" or (len(bare) == 8 and bare[0] in "689"):
        return "+" + SG_CC + bare

    # Hint-driven fallback when length is ambiguous
    if hint == "uk" and bare:
        return "+" + UK_CC + bare.lstrip("0")
    if hint == "au" and bare:
        return "+" + AU_CC + bare.lstrip("0")
    if hint == "sg" and bare:
        return "+" + SG_CC + bare

    # Last resort: return digits with a leading + if they look international
    if len(bare) >= 10:
        return "+" + bare
    return bare


def parse_timestamp(value: Any, fallback: datetime | None = None) -> datetime:
    text = clean_text(value)
    default = fallback or datetime(2026, 6, 15, 9, 0, tzinfo=timezone.utc)
    if not text:
        return default
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
        "%Y-%m-%dT%H:%M:%S%z",
    ):
        try:
            normalised = text.replace("Z", "+0000") if text.endswith("Z") and "%z" in fmt else text
            if text.endswith("Z") and fmt.endswith("Z"):
                return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
            dt = datetime.strptime(normalised.replace("+00:00", "+0000"), fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return default


def infer_region(phone: str, explicit: str = "", source_hint: str = "") -> str:
    explicit = clean_text(explicit).lower()
    if explicit in {"uk", "sg", "au"}:
        return explicit
    from_phone = detect_region_from_phone(phone)
    if from_phone:
        return from_phone
    hint = clean_text(source_hint).lower()
    for code in ("uk", "sg", "au"):
        if code in hint:
            return code
    return ""
