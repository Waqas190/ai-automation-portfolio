"""Validate the importable n8n workflow JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / "n8n" / "workflow.json"

REQUIRED_NODE_NAMES = {
    "Lead Webhook",
    "Validate Normalise Score",
    "Dedupe Lookup In Sheet",
    "Is Duplicate Email?",
    "Respond Duplicate Skipped",
    "Append Lead To Sheet",
    "Create HubSpot Contact",
    "Notify Slack Channel",
    "Send Email Alert",
    "Respond Lead Accepted",
    "On Workflow Error",
    "Alert Slack On Error",
    "Respond With Error",
}

REQUIRED_CONNECTIONS = {
    ("Lead Webhook", "Validate Normalise Score"),
    ("Validate Normalise Score", "Dedupe Lookup In Sheet"),
    ("Dedupe Lookup In Sheet", "Is Duplicate Email?"),
    ("Is Duplicate Email?", "Respond Duplicate Skipped"),
    ("Is Duplicate Email?", "Append Lead To Sheet"),
    ("Append Lead To Sheet", "Create HubSpot Contact"),
    ("Create HubSpot Contact", "Notify Slack Channel"),
    ("Notify Slack Channel", "Send Email Alert"),
    ("Send Email Alert", "Respond Lead Accepted"),
    ("On Workflow Error", "Alert Slack On Error"),
    ("Alert Slack On Error", "Respond With Error"),
}

PLACEHOLDER_TOKENS = (
    "YOUR_SPREADSHEET_ID",
    "YOUR_SHEET_NAME",
    "YOUR_SLACK_CHANNEL_ID",
    "YOUR_SHEETS_CREDENTIAL_ID",
    "YOUR_HUBSPOT_CREDENTIAL_ID",
    "YOUR_GMAIL_CREDENTIAL_ID",
    "YOUR_SLACK_CREDENTIAL_ID",
)

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
    re.compile(r"pat-[A-Za-z0-9\-]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
]


@pytest.fixture(scope="module")
def workflow() -> dict:
    return json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_workflow_is_valid_n8n_schema(workflow: dict) -> None:
    assert isinstance(workflow, dict)
    for key in ("name", "nodes", "connections", "settings"):
        assert key in workflow
    assert isinstance(workflow["nodes"], list)
    assert len(workflow["nodes"]) >= 10
    assert workflow["name"]


def test_every_node_connected_or_is_trigger(workflow: dict) -> None:
    names = {n["name"] for n in workflow["nodes"]}
    assert REQUIRED_NODE_NAMES <= names

    targets: set[str] = set()
    sources: set[str] = set()
    for source, outputs in workflow["connections"].items():
        sources.add(source)
        for branch in outputs.get("main", []):
            for link in branch:
                targets.add(link["node"])

    # Triggers may have no inbound edge
    triggers = {"Lead Webhook", "On Workflow Error"}
    unconnected = names - targets - triggers
    assert unconnected == set(), f"Unconnected nodes: {sorted(unconnected)}"

    # Every non-terminal node should appear as a connection source
    terminals = {
        "Respond Duplicate Skipped",
        "Respond Lead Accepted",
        "Respond With Error",
    }
    missing_sources = names - sources - terminals
    assert missing_sources == set(), f"Nodes with no outbound edges: {sorted(missing_sources)}"


def test_required_connections(workflow: dict) -> None:
    edges: set[tuple[str, str]] = set()
    for source, outputs in workflow["connections"].items():
        for branch in outputs.get("main", []):
            for link in branch:
                edges.add((source, link["node"]))
    missing = REQUIRED_CONNECTIONS - edges
    assert missing == set(), f"Missing connections: {sorted(missing)}"


def test_credentials_referenced_by_name_not_hardcoded_secrets(workflow: dict) -> None:
    dumped = json.dumps(workflow)
    for token in PLACEHOLDER_TOKENS:
        assert token in dumped, f"Expected placeholder {token}"

    for pattern in SECRET_PATTERNS:
        assert not pattern.search(dumped), f"Secret-like pattern matched: {pattern.pattern}"

    by_name = {n["name"]: n for n in workflow["nodes"]}
    sheets = by_name["Append Lead To Sheet"]["credentials"]["googleSheetsOAuth2Api"]
    assert sheets["name"] == "Google Sheets account"
    assert sheets["id"] == "YOUR_SHEETS_CREDENTIAL_ID"
    hs = by_name["Create HubSpot Contact"]["credentials"]["hubspotAppToken"]
    assert hs["name"] == "HubSpot App Token"
    assert hs["id"] == "YOUR_HUBSPOT_CREDENTIAL_ID"


def test_code_node_has_uk_sg_au_and_scoring(workflow: dict) -> None:
    code = next(n for n in workflow["nodes"] if n["name"] == "Validate Normalise Score")
    js = code["parameters"]["jsCode"]
    assert "+44" in js and "+65" in js and "+61" in js
    assert "Lead rejected" in js
    assert "score" in js
    assert "Cedar & Key Home Services" in js


def test_error_path_present(workflow: dict) -> None:
    by_name = {n["name"]: n for n in workflow["nodes"]}
    assert by_name["On Workflow Error"]["type"] == "n8n-nodes-base.errorTrigger"
    assert by_name["Alert Slack On Error"]["type"] == "n8n-nodes-base.slack"
    for name in (
        "Dedupe Lookup In Sheet",
        "Create HubSpot Contact",
        "Notify Slack Channel",
        "Send Email Alert",
    ):
        assert "onError" in by_name[name]
