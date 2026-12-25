"""LLM providers: deterministic offline mock + pluggable OpenAI-compatible stub."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    def complete(self, prompt: str, *, stage: str) -> tuple[str, int, float]:
        """Return (text, tokens_used, cost_usd)."""


class MockLLMProvider(LLMProvider):
    """Zero-key deterministic provider for CI and portfolio demos."""

    name = "mock"

    def complete(self, prompt: str, *, stage: str) -> tuple[str, int, float]:
        company = _extract(prompt, r"Company:\s*(.+)") or "Example Co"
        industry = _extract(prompt, r"Industry:\s*(.+)") or "services"
        location = _extract(prompt, r"Location:\s*(.+)") or "Example City"
        contact = _extract(prompt, r"Contact:\s*(.+)") or "Owner"
        notes = _extract(prompt, r"Notes:\s*(.+)") or ""
        channels = _extract(prompt, r"Channels:\s*(.+)") or "email, website"

        if stage == "research":
            payload = {
                "name": company.strip(),
                "industry": industry.strip(),
                "location": location.strip(),
                "website": _extract(prompt, r"Website:\s*(.+)") or "",
                "channels": [c.strip() for c in channels.split(",") if c.strip()],
                "pain_points": _pain_points(industry, notes),
                "notes": f"Researched offline for {company.strip()} (example fixture).",
                "source": "mock_llm",
            }
            text = json.dumps(payload)
        elif stage == "qualification":
            score = _score(industry, notes, channels)
            payload = {
                "score": score,
                "rubric": {
                    "channel_fit": 25 if "whatsapp" in channels.lower() or "email" in channels.lower() else 12,
                    "automation_pain": 30 if any(k in notes.lower() for k in ("manual", "booking", "lead", "follow")) else 15,
                    "size_fit": 20 if "local" in notes.lower() or "small" in industry.lower() else 14,
                    "clarity": 20 if contact else 10,
                },
                "rationale": (
                    f"{company} looks like a small-business fit for agentic outreach "
                    f"in {industry}. Score reflects channel and pain clarity from fixture notes."
                ),
                "fit_label": "strong" if score >= 70 else ("moderate" if score >= 45 else "weak"),
            }
            # Normalise rubric to sum near score
            total = sum(payload["rubric"].values())
            if total:
                scale = score / total
                payload["rubric"] = {k: max(0, min(40, int(round(v * scale)))) for k, v in payload["rubric"].items()}
                # Re-clamp score to 0-100 after rounding
                payload["score"] = max(0, min(100, sum(payload["rubric"].values())))
            text = json.dumps(payload)
        elif stage == "outreach":
            hooks = []
            if "booking" in notes.lower():
                hooks.append("booking follow-ups")
            if "whatsapp" in channels.lower():
                hooks.append("WhatsApp channel")
            if not hooks:
                hooks.append("local customer follow-up")
            greeting = _greeting_name(contact)
            body = (
                f"Hi {greeting},\n\n"
                f"I help small {industry} businesses cut manual lead follow-up with a short "
                f"agent workflow you approve before anything sends. "
                f"For {company} in {location}, that usually starts with {hooks[0]}.\n\n"
                f"Worth a 15-minute look at a working demo?\n\n"
                f"— Waqas"
            )
            payload = {
                "subject": f"Quick idea for {company}'s lead follow-up",
                "body": body,
                "channel": "email",
                "personalization_hooks": hooks,
            }
            text = json.dumps(payload)
        else:
            text = json.dumps({"ok": True})

        tokens = max(40, len(prompt) // 4 + len(text) // 4)
        cost = round(tokens * 0.00002, 6)
        return text, tokens, cost


class OpenAICompatibleProvider(LLMProvider):
    """Pluggable live provider. Not used in tests; requires OPENAI_API_KEY."""

    name = "openai_compatible"

    def __init__(self, api_key: str, base_url: str = "https://api.openai.com/v1", model: str = "gpt-4o-mini") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def complete(self, prompt: str, *, stage: str) -> tuple[str, int, float]:
        import httpx

        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": f"You are the {stage} agent. Reply with JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0,
            },
            timeout=60.0,
        )
        response.raise_for_status()
        data = response.json()
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage") or {}
        tokens = int(usage.get("total_tokens") or max(1, len(text) // 4))
        cost = round(tokens * 0.00015, 6)
        return text, tokens, cost


def get_provider(name: str = "mock", **kwargs: Any) -> LLMProvider:
    if name == "mock":
        return MockLLMProvider()
    if name in {"openai", "openai_compatible"}:
        key = kwargs.get("api_key") or ""
        if not key:
            raise ValueError("OpenAI-compatible provider requires api_key.")
        return OpenAICompatibleProvider(api_key=key, base_url=kwargs.get("base_url", "https://api.openai.com/v1"), model=kwargs.get("model", "gpt-4o-mini"))
    raise ValueError(f"Unknown provider '{name}'.")


def _extract(text: str, pattern: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1).strip() if match else ""


def _greeting_name(contact: str) -> str:
    """Prefer a given name; skip bare titles like Dr./Mr./Ms."""
    parts = [p for p in (contact or "").replace(",", " ").split() if p]
    titles = {"dr", "dr.", "mr", "mr.", "mrs", "mrs.", "ms", "ms.", "mx", "mx."}
    if not parts:
        return "there"
    if parts[0].lower().rstrip(".") in {t.rstrip(".") for t in titles} or parts[0].lower() in titles:
        if len(parts) >= 2:
            return parts[1]
        return parts[0]
    return parts[0]


def _pain_points(industry: str, notes: str) -> list[str]:
    points: list[str] = []
    lower = f"{industry} {notes}".lower()
    if "book" in lower:
        points.append("Manual appointment booking and no-show follow-up")
    if "lead" in lower or "inquiry" in lower:
        points.append("Slow lead response after web or WhatsApp inquiries")
    if "review" in lower:
        points.append("Inconsistent review request follow-ups")
    if not points:
        points.append("General admin load on owner-operated follow-up")
    points.append("No human-approved outreach guardrail yet")
    return points[:4]


def _score(industry: str, notes: str, channels: str) -> int:
    score = 40
    blob = f"{industry} {notes} {channels}".lower()
    for token, pts in (
        ("whatsapp", 12),
        ("email", 8),
        ("booking", 14),
        ("lead", 10),
        ("manual", 10),
        ("local", 8),
        ("dental", 6),
        ("salon", 6),
        ("agency", 5),
    ):
        if token in blob:
            score += pts
    return max(0, min(100, score))
