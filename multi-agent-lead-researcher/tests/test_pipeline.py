"""Unit tests for stage transitions, budgets, approval, and export."""

from __future__ import annotations

from pathlib import Path

import pytest

from multi_agent_lead_researcher.export import to_markdown
from multi_agent_lead_researcher.models import ApprovalState, HumanDecision, LeadInput
from multi_agent_lead_researcher.pipeline import LeadResearchPipeline
from multi_agent_lead_researcher.providers import MockLLMProvider


def test_full_swarm_reaches_human_gate(pipeline: LeadResearchPipeline, sample_leads: list[LeadInput]) -> None:
    state = pipeline.start(sample_leads[0])
    assert state.status == "awaiting_human"
    assert state.approval_state == ApprovalState.pending_review
    assert state.profile is not None
    assert state.qualification is not None
    assert 0 <= state.qualification.score <= 100
    assert state.draft is not None
    assert state.budget.steps_used >= 3
    assert len(state.checkpoints) >= 3
    assert "never" in state.message.lower() or "not" in state.message.lower()


def test_approval_state_machine(pipeline: LeadResearchPipeline, sample_leads: list[LeadInput]) -> None:
    state = pipeline.start(sample_leads[1])
    edited = pipeline.human_decide(
        state.run_id,
        HumanDecision(
            action="edit_draft",
            edited_subject="Edited subject",
            edited_body="Human edited body for Harbour Comb Salon.",
        ),
    )
    assert edited.approval_state == ApprovalState.pending_review
    assert "Human edited body" in edited.draft.body

    revised = pipeline.human_decide(
        state.run_id,
        HumanDecision(action="request_revision", revision_notes="Make it shorter"),
    )
    assert revised.approval_state == ApprovalState.pending_review
    assert "Revised per human note" in revised.draft.body or revised.revision_notes

    approved = pipeline.human_decide(state.run_id, HumanDecision(action="approve"))
    assert approved.approval_state == ApprovalState.approved
    assert approved.status == "completed"
    assert "sent automatically" in approved.message.lower() or "not" in approved.message.lower()

    with pytest.raises(PermissionError):
        pipeline.human_decide(state.run_id, HumanDecision(action="reject"))


def test_reject_path(pipeline: LeadResearchPipeline, sample_leads: list[LeadInput]) -> None:
    state = pipeline.start(sample_leads[2])
    rejected = pipeline.human_decide(state.run_id, HumanDecision(action="reject"))
    assert rejected.approval_state == ApprovalState.rejected
    assert rejected.status == "completed"


def test_budget_cap_enforced(tmp_path: Path, sample_leads: list[LeadInput]) -> None:
    pipe = LeadResearchPipeline(
        provider=MockLLMProvider(),
        checkpoint_dir=tmp_path / "cp",
        steps_max=1,
        tokens_max=4000,
        cost_usd_max=0.25,
    )
    state = pipe.start(sample_leads[0])
    assert state.status == "capped"
    assert state.budget.capped is True
    assert state.draft is None


def test_checkpoint_resume(pipeline: LeadResearchPipeline, sample_leads: list[LeadInput]) -> None:
    state = pipeline.start(sample_leads[0])
    cp_id = state.checkpoints[0]
    resumed = pipeline.resume_from_checkpoint(cp_id)
    assert resumed.run_id == state.run_id
    assert resumed.lead.id == state.lead.id


def test_markdown_export_mentions_fixture_and_no_send(
    pipeline: LeadResearchPipeline, sample_leads: list[LeadInput]
) -> None:
    state = pipeline.start(sample_leads[0])
    md = to_markdown(state)
    assert "example fixture" in md.lower() or "Example fixture" in md
    assert "not sent" in md.lower() or "never auto-sends" in md.lower()
    assert state.lead.company in md
    assert "Hi Maya," in state.draft.body
