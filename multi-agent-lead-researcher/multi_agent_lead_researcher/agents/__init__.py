"""Stage agents for the lead research swarm."""

from multi_agent_lead_researcher.agents.approval import HumanApprovalGate
from multi_agent_lead_researcher.agents.outreach import OutreachDraftAgent
from multi_agent_lead_researcher.agents.qualification import QualificationAgent
from multi_agent_lead_researcher.agents.research import ResearchAgent

__all__ = [
    "ResearchAgent",
    "QualificationAgent",
    "OutreachDraftAgent",
    "HumanApprovalGate",
]
