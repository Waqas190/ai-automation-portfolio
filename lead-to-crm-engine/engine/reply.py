"""Draft a first-reply message for the assigned owner."""

from __future__ import annotations

from .models import Enquiry

BUSINESS_NAME = "Cedar & Key Home Services"

REGION_LABEL = {
    "uk": "the UK",
    "sg": "Singapore",
    "au": "Australia",
}


def draft_reply(enquiry: Enquiry, owner_name: str) -> str:
    first = enquiry.name.split()[0] if enquiry.name else "there"
    interest = enquiry.interest or "your enquiry"
    place = REGION_LABEL.get(enquiry.region, "your area")
    return (
        f"Hello {first}, thank you for contacting {BUSINESS_NAME} about {interest}. "
        f"I’m {owner_name}. I cover {place} and can confirm availability and a next step. "
        f"When would be a good time for a short call?"
    )
