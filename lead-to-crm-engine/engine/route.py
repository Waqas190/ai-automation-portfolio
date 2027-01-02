"""Assign an owner based on region and service interest."""

from __future__ import annotations

from .models import Enquiry

OWNERS = (
    {
        "id": "owner_priya",
        "name": "Priya Chandran",
        "focus": "singapore",
        "regions": ("sg",),
        "services": ("cleaning", "maintenance", "inspection"),
    },
    {
        "id": "owner_james",
        "name": "James Whitaker",
        "focus": "uk_trades",
        "regions": ("uk",),
        "services": ("plumber", "plumbing", "electrician", "electrical", "leak", "power"),
    },
    {
        "id": "owner_mia",
        "name": "Mia Nguyen",
        "focus": "australia",
        "regions": ("au",),
        "services": ("renovation", "maintenance", "quote", "inspection"),
    },
    {
        "id": "owner_alex",
        "name": "Alex Morgan",
        "focus": "general",
        "regions": ("uk", "sg", "au"),
        "services": (),
    },
)


def choose_owner(enquiry: Enquiry, index: int) -> dict[str, str]:
    text = f"{enquiry.message} {enquiry.interest}".lower()
    region = (enquiry.region or "").lower()

    specialists = [o for o in OWNERS if o["focus"] != "general"]

    # 1) Region + matching service
    for owner in specialists:
        if region and region in owner["regions"] and any(s in text for s in owner["services"]):
            return {"id": owner["id"], "name": owner["name"], "focus": owner["focus"]}

    # 2) Stable region specialist (even without a service keyword)
    for owner in specialists:
        if region and region in owner["regions"]:
            return {"id": owner["id"], "name": owner["name"], "focus": owner["focus"]}

    # 3) Service keyword routing when region is unknown
    for owner in specialists:
        if any(s in text for s in owner["services"]):
            return {"id": owner["id"], "name": owner["name"], "focus": owner["focus"]}

    # 4) Round-robin fallback
    owner = OWNERS[index % len(OWNERS)]
    return {"id": owner["id"], "name": owner["name"], "focus": owner["focus"]}
