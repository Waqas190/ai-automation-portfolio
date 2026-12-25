"""Deterministic scoring helpers for agent-readiness audits."""

from __future__ import annotations

from agent_ready_web_optimizer.models import CategoryScore, Finding, Severity

# Category weights must sum to 1.0
CATEGORY_WEIGHTS: dict[str, float] = {
    "llms_txt": 0.20,
    "robots_ai": 0.15,
    "structured_data": 0.15,
    "semantic_html": 0.20,
    "text_quality": 0.15,
    "discovery": 0.15,
}

SEVERITY_ORDER = {
    Severity.critical: 0,
    Severity.high: 1,
    Severity.medium: 2,
    Severity.low: 3,
    Severity.info: 4,
}

AI_CRAWLERS = (
    "GPTBot",
    "OAI-SearchBot",
    "ClaudeBot",
    "PerplexityBot",
    "Google-Extended",
)


def grade_for_score(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 55:
        return "D"
    return "F"


def category_score_from_findings(
    category: str,
    findings: list[Finding],
    weight: float | None = None,
) -> CategoryScore:
    possible = sum(f.points_possible for f in findings) or 1
    earned = sum(f.points_earned for f in findings)
    pct = int(round(100 * earned / possible))
    pct = max(0, min(100, pct))
    return CategoryScore(
        category=category,
        score=pct,
        weight=weight if weight is not None else CATEGORY_WEIGHTS.get(category, 0.0),
        findings=findings,
    )


def weighted_total(categories: list[CategoryScore]) -> int:
    if not categories:
        return 0
    total_weight = sum(c.weight for c in categories) or 1.0
    raw = sum(c.score * c.weight for c in categories) / total_weight
    return int(round(max(0, min(100, raw))))


def prioritize_fixes(categories: list[CategoryScore], limit: int = 8) -> list[Finding]:
    candidates: list[Finding] = []
    for cat in categories:
        for finding in cat.findings:
            if finding.points_earned < finding.points_possible and finding.fix:
                candidates.append(finding)
    candidates.sort(
        key=lambda f: (
            SEVERITY_ORDER.get(f.severity, 99),
            -(f.points_possible - f.points_earned),
            f.code,
        )
    )
    return candidates[:limit]
