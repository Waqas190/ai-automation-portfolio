"""Typed models for the multi-agent lead research swarm."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ApprovalState(str, Enum):
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"
    revision_requested = "revision_requested"


class StageName(str, Enum):
    research = "research"
    qualification = "qualification"
    outreach = "outreach"
    approval = "approval"


class BusinessProfile(BaseModel):
    name: str
    industry: str = ""
    location: str = ""
    website: str = ""
    channels: list[str] = Field(default_factory=list)
    pain_points: list[str] = Field(default_factory=list)
    notes: str = ""
    source: str = "example_fixture"


class QualificationResult(BaseModel):
    score: int = Field(ge=0, le=100)
    rubric: dict[str, int] = Field(default_factory=dict)
    rationale: str = ""
    fit_label: str = ""


class OutreachDraft(BaseModel):
    subject: str
    body: str
    channel: str = "email"
    personalization_hooks: list[str] = Field(default_factory=list)


class BudgetStatus(BaseModel):
    steps_used: int = 0
    steps_max: int = 12
    tokens_used: int = 0
    tokens_max: int = 4000
    cost_usd_used: float = 0.0
    cost_usd_max: float = 0.25
    capped: bool = False
    cap_reason: str = ""


class AuditEvent(BaseModel):
    timestamp: str
    stage: str
    event: str
    detail: str = ""
    tokens: int = 0
    cost_usd: float = 0.0


class LeadInput(BaseModel):
    id: str
    company: str
    contact_name: str = ""
    contact_email: str = ""
    industry: str = ""
    location: str = ""
    website: str = ""
    raw_notes: str = ""
    channels_hint: list[str] = Field(default_factory=list)
    note: str = "Example fixture lead — not a real prospect."


class PipelineState(BaseModel):
    run_id: str
    lead: LeadInput
    stage: StageName = StageName.research
    profile: BusinessProfile | None = None
    qualification: QualificationResult | None = None
    draft: OutreachDraft | None = None
    approval_state: ApprovalState = ApprovalState.pending_review
    human_edits: str = ""
    revision_notes: str = ""
    budget: BudgetStatus = Field(default_factory=BudgetStatus)
    audit_log: list[AuditEvent] = Field(default_factory=list)
    checkpoints: list[str] = Field(default_factory=list)
    status: Literal["running", "awaiting_human", "completed", "capped", "failed"] = "running"
    message: str = ""


class CheckpointRecord(BaseModel):
    checkpoint_id: str
    run_id: str
    stage_completed: StageName
    created_at: str
    state: PipelineState


class HumanDecision(BaseModel):
    action: Literal["approve", "reject", "request_revision", "edit_draft"]
    edited_body: str | None = None
    edited_subject: str | None = None
    revision_notes: str = ""
