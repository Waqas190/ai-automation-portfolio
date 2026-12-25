"""4-stage multi-agent pipeline with checkpoints and human-in-the-loop."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from multi_agent_lead_researcher.agents import (
    HumanApprovalGate,
    OutreachDraftAgent,
    QualificationAgent,
    ResearchAgent,
)
from multi_agent_lead_researcher.budget import BudgetExceeded, BudgetGuard
from multi_agent_lead_researcher.checkpoints import CheckpointStore
from multi_agent_lead_researcher.models import (
    ApprovalState,
    AuditEvent,
    HumanDecision,
    LeadInput,
    PipelineState,
    StageName,
)
from multi_agent_lead_researcher.providers import LLMProvider, MockLLMProvider


class LeadResearchPipeline:
    def __init__(
        self,
        provider: LLMProvider | None = None,
        checkpoint_dir: Path | None = None,
        *,
        steps_max: int = 12,
        tokens_max: int = 4000,
        cost_usd_max: float = 0.25,
    ) -> None:
        self.provider = provider or MockLLMProvider()
        self.research = ResearchAgent(self.provider)
        self.qualification = QualificationAgent(self.provider)
        self.outreach = OutreachDraftAgent(self.provider)
        self.gate = HumanApprovalGate()
        self.checkpoints = CheckpointStore(
            checkpoint_dir or Path(__file__).resolve().parents[1] / "output" / "checkpoints"
        )
        self.steps_max = steps_max
        self.tokens_max = tokens_max
        self.cost_usd_max = cost_usd_max
        self.runs: dict[str, PipelineState] = {}

    def start(self, lead: LeadInput) -> PipelineState:
        run_id = f"run_{uuid4().hex[:10]}"
        guard = BudgetGuard(
            steps_max=self.steps_max,
            tokens_max=self.tokens_max,
            cost_usd_max=self.cost_usd_max,
        )
        state = PipelineState(run_id=run_id, lead=lead, budget=guard.status)
        self._log(state, "pipeline", "started", f"Lead {lead.id} / {lead.company}")
        try:
            state = self._run_research(state, guard)
            state = self._run_qualification(state, guard)
            state = self._run_outreach(state, guard)
            state.stage = StageName.approval
            state.approval_state = ApprovalState.pending_review
            state.status = "awaiting_human"
            state.message = (
                "Draft ready for human review. Approve, reject, edit, or request revision. "
                "Nothing is sent automatically."
            )
            self._log(state, "approval", "awaiting_human", "Human-AI pairing gate open")
            self.checkpoints.save(state, StageName.approval)
        except BudgetExceeded as exc:
            state.status = "capped"
            state.message = str(exc)
            state.budget = guard.status
            self._log(state, "budget", "capped", str(exc))
        self.runs[run_id] = state
        return state

    def resume_from_checkpoint(self, checkpoint_id: str) -> PipelineState:
        record = self.checkpoints.load(checkpoint_id)
        state = record.state.model_copy(deep=True)
        self.runs[state.run_id] = state
        self._log(state, "pipeline", "resumed", f"From checkpoint {checkpoint_id}")
        return state

    def human_decide(self, run_id: str, decision: HumanDecision) -> PipelineState:
        state = self._get(run_id)
        if state.status == "capped":
            raise RuntimeError("Run is budget-capped; cannot continue.")
        state = self.gate.apply(state, decision)
        self._log(
            state,
            "approval",
            decision.action,
            state.message,
        )
        if decision.action == "request_revision":
            guard = BudgetGuard(
                steps_max=state.budget.steps_max,
                tokens_max=state.budget.tokens_max,
                cost_usd_max=state.budget.cost_usd_max,
            )
            guard.status = state.budget.model_copy(deep=True)
            guard.status.capped = False
            guard.status.cap_reason = ""
            try:
                state = self._run_outreach(state, guard, revision_notes=state.revision_notes)
                state.stage = StageName.approval
                state.approval_state = ApprovalState.pending_review
                state.status = "awaiting_human"
                state.message = "Revised draft ready for human review. Still not sent."
                self.checkpoints.save(state, StageName.outreach)
            except BudgetExceeded as exc:
                state.status = "capped"
                state.message = str(exc)
                state.budget = guard.status
        self.gate.assert_never_auto_sent(state)
        self.runs[run_id] = state
        self.checkpoints.save(state, StageName.approval)
        return state

    def get(self, run_id: str) -> PipelineState:
        return self._get(run_id)

    def _get(self, run_id: str) -> PipelineState:
        if run_id not in self.runs:
            raise KeyError(f"Unknown run_id '{run_id}'.")
        return self.runs[run_id]

    def _run_research(self, state: PipelineState, guard: BudgetGuard) -> PipelineState:
        guard.ensure_allowed()
        state.stage = StageName.research
        profile, tokens, cost = self.research.run(state.lead)
        state.budget = guard.charge(tokens=tokens, cost_usd=cost)
        state.profile = profile
        self._log(state, "research", "completed", profile.name, tokens, cost)
        self.checkpoints.save(state, StageName.research)
        if state.budget.capped:
            raise BudgetExceeded(state.budget.cap_reason)
        return state

    def _run_qualification(self, state: PipelineState, guard: BudgetGuard) -> PipelineState:
        guard.ensure_allowed()
        state.stage = StageName.qualification
        assert state.profile is not None
        result, tokens, cost = self.qualification.run(state.lead, state.profile)
        state.budget = guard.charge(tokens=tokens, cost_usd=cost)
        state.qualification = result
        self._log(
            state,
            "qualification",
            "completed",
            f"score={result.score} ({result.fit_label})",
            tokens,
            cost,
        )
        self.checkpoints.save(state, StageName.qualification)
        if state.budget.capped:
            raise BudgetExceeded(state.budget.cap_reason)
        return state

    def _run_outreach(
        self,
        state: PipelineState,
        guard: BudgetGuard,
        revision_notes: str = "",
    ) -> PipelineState:
        guard.ensure_allowed()
        state.stage = StageName.outreach
        assert state.profile is not None and state.qualification is not None
        draft, tokens, cost = self.outreach.run(
            state.lead,
            state.profile,
            state.qualification,
            revision_notes=revision_notes,
        )
        state.budget = guard.charge(tokens=tokens, cost_usd=cost)
        state.draft = draft
        self._log(state, "outreach", "completed", draft.subject, tokens, cost)
        self.checkpoints.save(state, StageName.outreach)
        if state.budget.capped:
            raise BudgetExceeded(state.budget.cap_reason)
        return state

    def _log(
        self,
        state: PipelineState,
        stage: str,
        event: str,
        detail: str = "",
        tokens: int = 0,
        cost: float = 0.0,
    ) -> None:
        state.audit_log.append(
            AuditEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                stage=stage,
                event=event,
                detail=detail,
                tokens=tokens,
                cost_usd=cost,
            )
        )
