"""End-to-end FastAPI tests: UI, swarm run, checkpoints, human pairing, guardrails."""

from __future__ import annotations

from fastapi.testclient import TestClient

from multi_agent_lead_researcher import api as api_module
from multi_agent_lead_researcher.pipeline import LeadResearchPipeline
from multi_agent_lead_researcher.providers import MockLLMProvider


def test_health_and_ui(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True

    ui = client.get("/")
    assert ui.status_code == 200
    assert "text/html" in ui.headers["content-type"]
    assert "Multi-Agent Lead Researcher" in ui.text
    assert "Human" in ui.text
    assert "Approve" in ui.text


def test_leads_are_labeled_fixtures(client: TestClient) -> None:
    res = client.get("/leads")
    assert res.status_code == 200
    data = res.json()
    assert len(data["leads"]) >= 3
    assert "example" in data["note"].lower() or "fixture" in data["note"].lower()
    for lead in data["leads"]:
        assert "example" in lead.get("note", "").lower() or "fixture" in lead.get("note", "").lower()


def test_run_checkpoint_human_edit_approve_flow(client: TestClient) -> None:
    started = client.post("/runs", json={"lead_id": "lead_dental_01"})
    assert started.status_code == 200
    state = started.json()["state"]
    run_id = state["run_id"]
    assert state["status"] == "awaiting_human"
    assert state["draft"]["body"]
    assert state["budget"]["steps_used"] >= 3

    cps = client.get(f"/runs/{run_id}/checkpoints")
    assert cps.status_code == 200
    assert len(cps.json()["checkpoints"]) >= 1
    # Resume from the latest checkpoint (includes outreach draft + human gate).
    checkpoint_id = cps.json()["checkpoints"][-1]["checkpoint_id"]

    resumed = client.post(f"/checkpoints/{checkpoint_id}/resume")
    assert resumed.status_code == 200
    assert resumed.json()["state"]["run_id"] == run_id
    assert resumed.json()["state"]["draft"] is not None

    edited = client.post(
        f"/runs/{run_id}/decide",
        json={
            "action": "edit_draft",
            "edited_subject": "Human subject",
            "edited_body": "Human paired edit for Northbridge Dental.",
        },
    )
    assert edited.status_code == 200
    assert edited.json()["state"]["draft"]["body"].startswith("Human paired edit")
    assert edited.json()["state"]["approval_state"] == "pending_review"

    revised = client.post(
        f"/runs/{run_id}/decide",
        json={"action": "request_revision", "revision_notes": "Shorter please"},
    )
    assert revised.status_code == 200
    assert revised.json()["state"]["status"] == "awaiting_human"

    approved = client.post(f"/runs/{run_id}/decide", json={"action": "approve"})
    assert approved.status_code == 200
    final = approved.json()["state"]
    assert final["approval_state"] == "approved"
    assert final["status"] == "completed"
    assert "automatically" in final["message"].lower() or "not" in final["message"].lower()

    md = client.get(f"/runs/{run_id}/export.md")
    assert md.status_code == 200
    assert "Northbridge Dental" in md.text


def test_reject_never_sends(client: TestClient) -> None:
    started = client.post("/runs", json={"lead_id": "lead_salon_02"})
    run_id = started.json()["state"]["run_id"]
    rejected = client.post(f"/runs/{run_id}/decide", json={"action": "reject"})
    assert rejected.status_code == 200
    assert rejected.json()["state"]["approval_state"] == "rejected"
    assert "no message" in rejected.json()["state"]["message"].lower()


def test_cost_step_guardrail_via_api(tmp_path, client: TestClient) -> None:
    # Replace process pipeline with tiny step budget.
    api_module.pipeline = LeadResearchPipeline(
        provider=MockLLMProvider(),
        checkpoint_dir=tmp_path / "tiny",
        steps_max=1,
    )
    capped = client.post("/runs", json={"lead_id": "lead_agency_03", "steps_max": 1})
    # start_run rebuilds pipeline when steps_max set — either way should cap
    assert capped.status_code == 200
    state = capped.json()["state"]
    assert state["status"] == "capped"
    assert state["budget"]["capped"] is True
