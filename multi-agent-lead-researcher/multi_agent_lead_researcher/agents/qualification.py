"""QualificationAgent — transparent 0–100 fit score."""

from __future__ import annotations

import json

from multi_agent_lead_researcher.models import BusinessProfile, LeadInput, QualificationResult
from multi_agent_lead_researcher.providers import LLMProvider


class QualificationAgent:
    name = "QualificationAgent"

    def __init__(self, provider: LLMProvider, retries: int = 1) -> None:
        self.provider = provider
        self.retries = retries

    def run(self, lead: LeadInput, profile: BusinessProfile) -> tuple[QualificationResult, int, float]:
        prompt = (
            f"Company: {profile.name}\n"
            f"Industry: {profile.industry}\n"
            f"Location: {profile.location}\n"
            f"Contact: {lead.contact_name}\n"
            f"Channels: {', '.join(profile.channels)}\n"
            f"Notes: {lead.raw_notes}; pain={', '.join(profile.pain_points)}\n"
            "Return JSON qualification."
        )
        last_error: Exception | None = None
        for _ in range(self.retries + 1):
            try:
                text, tokens, cost = self.provider.complete(prompt, stage="qualification")
                data = json.loads(text)
                result = QualificationResult.model_validate(data)
                return result, tokens, cost
            except Exception as exc:  # noqa: BLE001
                last_error = exc
        result = QualificationResult(
            score=40,
            rubric={"fallback": 40},
            rationale=f"Fallback qualification after error: {last_error}",
            fit_label="moderate",
        )
        return result, 20, 0.0
