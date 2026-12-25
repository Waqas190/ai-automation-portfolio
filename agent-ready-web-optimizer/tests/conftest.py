"""Shared fixtures for offline and FastAPI end-to-end tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent_ready_web_optimizer.agent_interface import AgentHost
from agent_ready_web_optimizer.api import app
from agent_ready_web_optimizer import api as api_module

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


@pytest.fixture()
def fixtures_root() -> Path:
    return FIXTURES


@pytest.fixture()
def client() -> TestClient:
    # Fresh agent host per test so provenance stays deterministic.
    api_module.agent_host = AgentHost()
    with TestClient(app) as test_client:
        yield test_client
