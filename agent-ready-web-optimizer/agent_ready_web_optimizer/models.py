"""Typed models for audit reports and generated agent-discovery artifacts."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"


class Finding(BaseModel):
    category: str
    code: str
    title: str
    detail: str
    severity: Severity
    points_possible: int = 0
    points_earned: int = 0
    fix: str = ""


class CategoryScore(BaseModel):
    category: str
    score: int = Field(ge=0, le=100)
    weight: float
    findings: list[Finding] = Field(default_factory=list)


class AuditReport(BaseModel):
    """Deterministic 0–100 agent-readiness audit."""

    score: int = Field(ge=0, le=100)
    grade: str
    summary: str
    categories: list[CategoryScore]
    prioritized_fixes: list[Finding]
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_markdown(self) -> str:
        lines = [
            f"# Agent-readiness audit — score {self.score}/100 ({self.grade})",
            "",
            self.summary,
            "",
            "## Category breakdown",
            "",
        ]
        for cat in self.categories:
            lines.append(f"- **{cat.category}**: {cat.score}/100 (weight {cat.weight:.0%})")
        if self.prioritized_fixes:
            lines.extend(["", "## Prioritized fixes", ""])
            for i, fix in enumerate(self.prioritized_fixes, 1):
                lines.append(
                    f"{i}. **[{fix.severity.value}] {fix.title}** — {fix.fix or fix.detail}"
                )
        return "\n".join(lines) + "\n"


class GenerateRequestMeta(BaseModel):
    site_name: str = "Example Site"
    site_url: str = "https://example.com"
    description: str = ""
    contact_email: str = "hello@example.com"
    optional_sections: list[str] = Field(default_factory=list)


class GeneratedArtifacts(BaseModel):
    llms_txt: str
    llms_full_txt: str
    json_ld: dict[str, Any]
    notes: list[str] = Field(default_factory=list)


class AuditInput(BaseModel):
    """Offline-friendly audit payload. Prefer fixtures over live URLs in CI."""

    html: str = ""
    robots_txt: str = ""
    llms_txt: str = ""
    llms_full_txt: str = ""
    sitemap_xml: str = ""
    url: str | None = None
    base_url: str = "https://example.com"
