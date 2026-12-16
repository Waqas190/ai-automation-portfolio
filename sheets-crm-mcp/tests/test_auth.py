"""HTTP auth around the streamable MCP endpoint. Tool behaviour is covered in test_tools.py."""

from __future__ import annotations

import shutil
from pathlib import Path

from starlette.testclient import TestClient

from sheets_crm_mcp.config import load_settings
from sheets_crm_mcp.server import create_app

SAMPLE = Path(__file__).resolve().parents[1] / "sample" / "contacts.csv"


def _settings(tmp_path: Path, monkeypatch, token: str) -> None:
    csv_path = tmp_path / "contacts.csv"
    shutil.copy(SAMPLE, csv_path)
    monkeypatch.setenv("CRM_MODE", "mock")
    monkeypatch.setenv("CRM_CSV_PATH", str(csv_path))
    monkeypatch.setenv("MCP_BEARER_TOKEN", token)
    monkeypatch.delenv("MCP_ALLOWED_HOSTS", raising=False)


def test_health_is_open_and_mcp_requires_the_bearer_token(tmp_path: Path, monkeypatch) -> None:
    _settings(tmp_path, monkeypatch, "test-token")
    app = create_app(load_settings())
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "ok"
        assert body["mode"] == "mock"
        assert body["auth_required"] is True
        assert body["deletes"] == "blocked"
        assert body["tools"] == ["search_contacts", "add_contact"]

        denied = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert denied.status_code == 401
        assert denied.json()["error"] == "unauthorized"

        wrong = client.post(
            "/mcp",
            headers={"Authorization": "Bearer wrong-token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        )
        assert wrong.status_code == 401

        allowed = client.post(
            "/mcp",
            headers={"Authorization": "Bearer test-token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        )
        assert allowed.status_code != 401


def test_auth_is_off_when_the_token_is_empty(tmp_path: Path, monkeypatch) -> None:
    _settings(tmp_path, monkeypatch, "")
    app = create_app(load_settings())
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["auth_required"] is False
        open_endpoint = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert open_endpoint.status_code != 401
