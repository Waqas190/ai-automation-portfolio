"""ResearchAgent — extract a structured business profile."""

from __future__ import annotations

import json

from multi_agent_lead_researcher.models import BusinessProfile, LeadInput
from multi_agent_lead_researcher.providers import LLMProvider


class ResearchAgent:
    name = "ResearchAgent"

    def __init__(self, provider: LLMProvider, retries: int = 1) -> None:
        self.provider = provider
        self.retries = retries

    def run(self, lead: LeadInput) -> tuple[BusinessProfile, int, float]:
        prompt = (
            f"Company: {lead.company}\n"
            f"Industry: {lead.industry}\n"
            f"Location: {lead.location}\n"
            f"Website: {lead.website}\n"
            f"Contact: {lead.contact_name}\n"
            f"Channels: {', '.join(lead.channels_hint) or 'email'}\n"
            f"Notes: {lead.raw_notes}\n"
            "Return JSON business profile."
        )
        last_error: Exception | None = None
        for _ in range(self.retries + 1):
            try:
                text, tokens, cost = self.provider.complete(prompt, stage="research")
                data = json.loads(text)
                profile = BusinessProfile.model_validate(data)
                return profile, tokens, cost
            except Exception as exc:  # noqa: BLE001
                last_error = exc
        # Deterministic fallback without LLM parse
        profile = BusinessProfile(
            name=lead.company,
            industry=lead.industry,
            location=lead.location,
            website=lead.website,
            channels=lead.channels_hint or ["email"],
            pain_points=["Follow-up still manual (fallback profile)"],
            notes=f"Fallback profile after provider error: {last_error}",
            source="fallback",
        )
        return profile, 20, 0.0
