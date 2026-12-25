"""OutreachDraftAgent — draft short personalised outreach (never sends)."""

from __future__ import annotations

import json

from multi_agent_lead_researcher.models import BusinessProfile, LeadInput, OutreachDraft, QualificationResult
from multi_agent_lead_researcher.providers import LLMProvider


class OutreachDraftAgent:
    name = "OutreachDraftAgent"

    def __init__(self, provider: LLMProvider, retries: int = 1) -> None:
        self.provider = provider
        self.retries = retries

    def run(
        self,
        lead: LeadInput,
        profile: BusinessProfile,
        qualification: QualificationResult,
        revision_notes: str = "",
    ) -> tuple[OutreachDraft, int, float]:
        prompt = (
            f"Company: {profile.name}\n"
            f"Industry: {profile.industry}\n"
            f"Location: {profile.location}\n"
            f"Contact: {lead.contact_name or 'there'}\n"
            f"Channels: {', '.join(profile.channels)}\n"
            f"Notes: {lead.raw_notes}\n"
            f"Fit score: {qualification.score}\n"
            f"Revision notes: {revision_notes or 'none'}\n"
            "Return JSON outreach draft. Do not send."
        )
        last_error: Exception | None = None
        for _ in range(self.retries + 1):
            try:
                text, tokens, cost = self.provider.complete(prompt, stage="outreach")
                data = json.loads(text)
                if revision_notes:
                    data["body"] = data.get("body", "") + f"\n\n[Revised per human note: {revision_notes}]"
                draft = OutreachDraft.model_validate(data)
                return draft, tokens, cost
            except Exception as exc:  # noqa: BLE001
                last_error = exc
        draft = OutreachDraft(
            subject=f"Idea for {profile.name}",
            body=(
                f"Hi {lead.contact_name or 'there'},\n\n"
                f"Sharing a short automation demo relevant to {profile.name}. "
                f"(Fallback draft after error: {last_error})\n\n— Waqas"
            ),
            channel="email",
            personalization_hooks=["fallback"],
        )
        return draft, 20, 0.0
