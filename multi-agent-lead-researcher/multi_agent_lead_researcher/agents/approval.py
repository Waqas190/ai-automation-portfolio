"""HumanApprovalGate — explicit approval state machine; never auto-sends."""

from __future__ import annotations

from multi_agent_lead_researcher.models import (
    ApprovalState,
    HumanDecision,
    OutreachDraft,
    PipelineState,
)


class HumanApprovalGate:
    name = "HumanApprovalGate"

    ALLOWED = {
        ApprovalState.pending_review: {
            "approve",
            "reject",
            "request_revision",
            "edit_draft",
        },
        ApprovalState.revision_requested: {
            "approve",
            "reject",
            "request_revision",
            "edit_draft",
        },
        ApprovalState.approved: set(),
        ApprovalState.rejected: set(),
    }

    def apply(self, state: PipelineState, decision: HumanDecision) -> PipelineState:
        if state.draft is None:
            raise ValueError("No outreach draft to review.")
        allowed = self.ALLOWED.get(state.approval_state, set())
        if decision.action not in allowed:
            raise PermissionError(
                f"Cannot '{decision.action}' from state '{state.approval_state.value}'."
            )

        if decision.action == "edit_draft":
            body = decision.edited_body if decision.edited_body is not None else state.draft.body
            subject = (
                decision.edited_subject
                if decision.edited_subject is not None
                else state.draft.subject
            )
            state.draft = OutreachDraft(
                subject=subject,
                body=body,
                channel=state.draft.channel,
                personalization_hooks=state.draft.personalization_hooks,
            )
            state.human_edits = body
            state.approval_state = ApprovalState.pending_review
            state.status = "awaiting_human"
            state.message = "Draft edited by human; still pending review. Nothing was sent."
            return state

        if decision.action == "approve":
            if decision.edited_body is not None or decision.edited_subject is not None:
                state.draft = OutreachDraft(
                    subject=decision.edited_subject or state.draft.subject,
                    body=decision.edited_body or state.draft.body,
                    channel=state.draft.channel,
                    personalization_hooks=state.draft.personalization_hooks,
                )
                state.human_edits = state.draft.body
            state.approval_state = ApprovalState.approved
            state.status = "completed"
            state.message = (
                "Approved by human. Demo stops here — no message is sent automatically."
            )
            return state

        if decision.action == "reject":
            state.approval_state = ApprovalState.rejected
            state.status = "completed"
            state.message = "Rejected by human. No message will be sent."
            return state

        if decision.action == "request_revision":
            state.approval_state = ApprovalState.revision_requested
            state.revision_notes = decision.revision_notes or "Please revise tone."
            state.status = "running"
            state.message = "Revision requested. OutreachDraftAgent will regenerate."
            return state

        raise ValueError(f"Unknown action {decision.action}")

    @staticmethod
    def assert_never_auto_sent(state: PipelineState) -> None:
        """Guardrail helper for tests and exports."""
        if state.approval_state != ApprovalState.approved and state.status == "completed":
            return
        # Regardless of approval, this demo never performs a send side-effect.
        if getattr(state, "_sent", False):  # pragma: no cover - defensive
            raise AssertionError("Message was sent without an explicit send adapter — forbidden.")
