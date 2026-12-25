"""Markdown / JSON export for pipeline runs."""

from __future__ import annotations

import json
from pathlib import Path

from multi_agent_lead_researcher.models import PipelineState


def export_json(state: PipelineState, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    return path


def export_markdown(state: PipelineState, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_markdown(state), encoding="utf-8")
    return path


def to_markdown(state: PipelineState) -> str:
    lines = [
        f"# Lead research run `{state.run_id}`",
        "",
        f"- Status: **{state.status}**",
        f"- Approval: **{state.approval_state.value}**",
        f"- Lead: {state.lead.company} (`{state.lead.id}`) — example fixture",
        f"- Message: {state.message}",
        "",
        "## Budget",
        "",
        f"- Steps: {state.budget.steps_used}/{state.budget.steps_max}",
        f"- Tokens: {state.budget.tokens_used}/{state.budget.tokens_max}",
        f"- Cost USD: {state.budget.cost_usd_used:.4f}/{state.budget.cost_usd_max:.4f}",
        f"- Capped: {state.budget.capped}",
        "",
    ]
    if state.profile:
        lines.extend(
            [
                "## Research profile",
                "",
                f"- Industry: {state.profile.industry}",
                f"- Location: {state.profile.location}",
                f"- Channels: {', '.join(state.profile.channels)}",
                f"- Pain points: {', '.join(state.profile.pain_points)}",
                "",
            ]
        )
    if state.qualification:
        lines.extend(
            [
                "## Qualification",
                "",
                f"- Score: {state.qualification.score}/100 ({state.qualification.fit_label})",
                f"- Rubric: `{json.dumps(state.qualification.rubric)}`",
                f"- Rationale: {state.qualification.rationale}",
                "",
            ]
        )
    if state.draft:
        lines.extend(
            [
                "## Outreach draft (not sent)",
                "",
                f"**Subject:** {state.draft.subject}",
                "",
                state.draft.body,
                "",
            ]
        )
    if state.checkpoints:
        lines.extend(["## Checkpoints", "", *[f"- `{c}`" for c in state.checkpoints], ""])
    if state.audit_log:
        lines.extend(["## Audit log", ""])
        for ev in state.audit_log:
            lines.append(
                f"- `{ev.timestamp}` [{ev.stage}/{ev.event}] {ev.detail} "
                f"(tokens={ev.tokens}, cost={ev.cost_usd})"
            )
        lines.append("")
    lines.append(
        "_Human approval is required before any real send. This demo never auto-sends._\n"
    )
    return "\n".join(lines)
