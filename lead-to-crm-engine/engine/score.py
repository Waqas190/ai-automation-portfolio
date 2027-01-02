"""Lead scoring and priority banding."""

from __future__ import annotations

from .models import Enquiry
from .normalise import is_valid_email

HOT_KEYWORDS = (
    "urgent",
    "asap",
    "today",
    "emergency",
    "leak",
    "flood",
    "no power",
    "ready to book",
    "quote today",
    "call me now",
)

WARM_KEYWORDS = (
    "interested",
    "looking",
    "quote",
    "estimate",
    "booking",
    "plumber",
    "electrician",
    "cleaning",
    "maintenance",
    "renovation",
    "inspection",
    "price",
    "available",
    "this week",
)

SOURCE_BONUS = {
    "website_form": 5,
    "email": 4,
    "whatsapp": 5,
    "meta_lead_ads": 6,
    "facebook_lead_ads": 6,
    "instagram_lead_ads": 5,
}


def score_enquiry(enquiry: Enquiry) -> tuple[int, str]:
    text = f"{enquiry.message} {enquiry.interest} {enquiry.company}".lower()
    score = 10

    if enquiry.email and is_valid_email(enquiry.email):
        score += 12
    elif enquiry.email:
        score += 3

    if enquiry.phone:
        score += 12
    if enquiry.name:
        score += 8
    if enquiry.region in {"uk", "sg", "au"}:
        score += 4
    if enquiry.interest:
        score += 4

    if any(k in text for k in HOT_KEYWORDS):
        score += 35
    elif any(k in text for k in WARM_KEYWORDS):
        score += 16

    score += SOURCE_BONUS.get(enquiry.source, 2)
    score = max(0, min(100, score))

    if score >= 75:
        priority = "hot"
    elif score >= 50:
        priority = "warm"
    else:
        priority = "cold"
    return score, priority
