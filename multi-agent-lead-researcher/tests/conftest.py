"""Fixtures for pipeline and FastAPI end-to-end tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from multi_agent_lead_researcher import api as api_module
from multi_agent_lead_researcher.models import LeadInput
from multi_agent_lead_researcher.pipeline import LeadResearchPipeline
from multi_agent_lead_researcher.providers import MockLLMProvider

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample_data" / "leads.json"


@pytest.fixture()
def sample_leads() -> list[LeadInput]:
    return [LeadInput.model_validate(row) for row in json.loads(SAMPLE.read_text())]


@pytest.fixture()
def pipeline(tmp_path: Path) -> LeadResearchPipeline:
    return LeadResearchPipeline(
        provider=MockLLMProvider(),
        checkpoint_dir=tmp_path / "checkpoints",
    )


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    api_module.pipeline = LeadResearchPipeline(
        provider=MockLLMProvider(),
        checkpoint_dir=tmp_path / "checkpoints",
    )
    api_module.CHECKPOINT_DIR = tmp_path / "checkpoints"
    with TestClient(api_module.app) as test_client:
        yield test_client
