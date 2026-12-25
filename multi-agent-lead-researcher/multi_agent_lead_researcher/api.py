"""FastAPI app: Human-AI pairing workspace for the multi-agent lead swarm."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from multi_agent_lead_researcher.export import to_markdown
from multi_agent_lead_researcher.models import HumanDecision, LeadInput
from multi_agent_lead_researcher.pipeline import LeadResearchPipeline
from multi_agent_lead_researcher.providers import MockLLMProvider

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"
SAMPLE_LEADS = ROOT / "sample_data" / "leads.json"
CHECKPOINT_DIR = ROOT / "output" / "checkpoints"

app = FastAPI(
    title="Multi-Agent Lead Researcher",
    version="0.1.0",
    description=(
        "AI-native agent swarm with long-horizon checkpoints and human-AI pairing "
        "for small-business lead research."
    ),
)
pipeline = LeadResearchPipeline(
    provider=MockLLMProvider(),
    checkpoint_dir=CHECKPOINT_DIR,
)


class StartBody(BaseModel):
    lead_id: str | None = None
    lead: LeadInput | None = None
    steps_max: int | None = None
    tokens_max: int | None = None
    cost_usd_max: float | None = None


class DecideBody(BaseModel):
    action: str = Field(pattern="^(approve|reject|request_revision|edit_draft)$")
    edited_body: str | None = None
    edited_subject: str | None = None
    revision_notes: str = ""


def _load_leads() -> list[dict[str, Any]]:
    return json.loads(SAMPLE_LEADS.read_text(encoding="utf-8"))


def _find_lead(lead_id: str) -> LeadInput:
    for row in _load_leads():
        if row["id"] == lead_id:
            return LeadInput.model_validate(row)
    raise HTTPException(status_code=404, detail=f"Unknown sample lead '{lead_id}'.")


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "multi-agent-lead-researcher",
        "provider": pipeline.provider.name,
        "runs": len(pipeline.runs),
    }


@app.get("/", response_class=HTMLResponse)
def ui() -> FileResponse:
    path = STATIC / "index.html"
    if not path.is_file():
        raise HTTPException(status_code=500, detail="UI file missing.")
    return FileResponse(path, media_type="text/html; charset=utf-8")


@app.get("/leads")
def list_leads() -> dict[str, Any]:
    return {
        "leads": _load_leads(),
        "note": "Example fixture leads for fictional small businesses — not real prospects.",
    }


@app.post("/runs")
def start_run(body: StartBody) -> dict[str, Any]:
    if body.steps_max or body.tokens_max or body.cost_usd_max is not None:
        # Rebuild pipeline with tighter caps for this process (demo control).
        global pipeline
        pipeline = LeadResearchPipeline(
            provider=MockLLMProvider(),
            checkpoint_dir=CHECKPOINT_DIR,
            steps_max=body.steps_max or 12,
            tokens_max=body.tokens_max or 4000,
            cost_usd_max=body.cost_usd_max if body.cost_usd_max is not None else 0.25,
        )
    if body.lead is not None:
        lead = body.lead
    elif body.lead_id:
        lead = _find_lead(body.lead_id)
    else:
        lead = _find_lead(_load_leads()[0]["id"])
    state = pipeline.start(lead)
    return {"state": state.model_dump(), "markdown": to_markdown(state)}


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    try:
        state = pipeline.get(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"state": state.model_dump(), "markdown": to_markdown(state)}


@app.get("/runs/{run_id}/export.md", response_class=PlainTextResponse)
def export_md(run_id: str) -> str:
    try:
        state = pipeline.get(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return to_markdown(state)


@app.post("/runs/{run_id}/decide")
def decide(run_id: str, body: DecideBody) -> dict[str, Any]:
    try:
        state = pipeline.human_decide(
            run_id,
            HumanDecision(
                action=body.action,  # type: ignore[arg-type]
                edited_body=body.edited_body,
                edited_subject=body.edited_subject,
                revision_notes=body.revision_notes,
            ),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (PermissionError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"state": state.model_dump(), "markdown": to_markdown(state)}


@app.get("/runs/{run_id}/checkpoints")
def list_checkpoints(run_id: str) -> dict[str, Any]:
    return {"run_id": run_id, "checkpoints": pipeline.checkpoints.list_for_run(run_id)}


@app.post("/checkpoints/{checkpoint_id}/resume")
def resume(checkpoint_id: str) -> dict[str, Any]:
    try:
        state = pipeline.resume_from_checkpoint(checkpoint_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"state": state.model_dump(), "markdown": to_markdown(state)}
