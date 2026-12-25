"""Step / token / cost budget caps for production-style guardrails."""

from __future__ import annotations

from multi_agent_lead_researcher.models import BudgetStatus


class BudgetGuard:
    def __init__(
        self,
        *,
        steps_max: int = 12,
        tokens_max: int = 4000,
        cost_usd_max: float = 0.25,
    ) -> None:
        self.status = BudgetStatus(
            steps_max=steps_max,
            tokens_max=tokens_max,
            cost_usd_max=cost_usd_max,
        )

    def charge(self, *, tokens: int, cost_usd: float) -> BudgetStatus:
        if self.status.capped:
            return self.status
        self.status.steps_used += 1
        self.status.tokens_used += max(0, tokens)
        self.status.cost_usd_used = round(self.status.cost_usd_used + max(0.0, cost_usd), 6)
        reason = ""
        if self.status.steps_used > self.status.steps_max:
            reason = f"Step budget exceeded ({self.status.steps_used}/{self.status.steps_max})."
        elif self.status.tokens_used > self.status.tokens_max:
            reason = f"Token budget exceeded ({self.status.tokens_used}/{self.status.tokens_max})."
        elif self.status.cost_usd_used > self.status.cost_usd_max:
            reason = (
                f"Cost budget exceeded "
                f"(${self.status.cost_usd_used:.4f}/${self.status.cost_usd_max:.4f})."
            )
        if reason:
            self.status.capped = True
            self.status.cap_reason = reason
        return self.status

    def ensure_allowed(self) -> None:
        if self.status.capped:
            raise BudgetExceeded(self.status.cap_reason or "Budget capped.")


class BudgetExceeded(RuntimeError):
    pass
