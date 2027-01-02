"""Lead-to-CRM & Follow-Up Engine — core package."""

from .models import Enquiry, LeadRecord, PipelineResult
from .pipeline import process_enquiries, run_pipeline

__all__ = [
    "Enquiry",
    "LeadRecord",
    "PipelineResult",
    "process_enquiries",
    "run_pipeline",
]

__version__ = "1.0.0"
