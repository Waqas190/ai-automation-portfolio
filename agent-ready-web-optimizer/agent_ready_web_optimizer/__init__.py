"""Agent-Ready Website Auditor & llms.txt Generator."""

from agent_ready_web_optimizer.auditor import audit_site
from agent_ready_web_optimizer.generator import generate_artifacts
from agent_ready_web_optimizer.models import AuditReport, GeneratedArtifacts

__all__ = ["audit_site", "generate_artifacts", "AuditReport", "GeneratedArtifacts"]
__version__ = "0.1.0"
