"""Lead de-duplication and idempotency key helpers."""

from __future__ import annotations

import hashlib

from .models import Enquiry
from .normalise import is_valid_email


def dedupe_key(enquiry: Enquiry) -> str:
    """Stable identity across channels: prefer email, then phone, then name+message."""
    if enquiry.email and is_valid_email(enquiry.email):
        return f"email:{enquiry.email}"
    if enquiry.phone:
        return f"phone:{enquiry.phone}"
    name = (enquiry.name or "").lower().strip()
    snippet = (enquiry.message or "")[:48].lower().strip()
    return f"name:{name}|{snippet}"


def idempotency_key(enquiry: Enquiry) -> str:
    """Hash used to make CRM / Sheets pushes safe to retry."""
    material = "|".join(
        [
            dedupe_key(enquiry),
            enquiry.source,
            enquiry.raw_id,
            enquiry.received_at,
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:24]
