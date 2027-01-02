"""Validate the importable n8n missed-call text-back workflow JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / "n8n" / "missed-call-textback.json"

REQUIRED_NODE_NAMES = {
    "Twilio Missed Call Webhook",
    "Normalise Missed Call",
    "Is Missed Call?",
    "Respond Not Missed",
    "Lookup Recent Text-Back",
    "Dedupe Within Window",
    "Is Duplicate Text-Back?",
    "Respond Duplicate Skipped",
    "Send Text-Back SMS",
    "Log Text-Back To Sheet",
    "Notify Owner Slack",
    "Respond Text-Back Sent",
    "On Workflow Error",
    "Respond With Error",
}

REQUIRED_CONNECTIONS = {
    ("Twilio Missed Call Webhook", "Normalise Missed Call"),
    ("Normalise Missed Call", "Is Missed Call?"),
    ("Is Missed Call?", "Lookup Recent Text-Back"),
    ("Is Missed Call?", "Respond Not Missed"),
    ("Lookup Recent Text-Back", "Dedupe Within Window"),
    ("Dedupe Within Window", "Is Duplicate Text-Back?"),
    ("Is Duplicate Text-Back?", "Respond Duplicate Skipped"),
    ("Is Duplicate Text-Back?", "Send Text-Back SMS"),
    ("Send Text-Back SMS", "Log Text-Back To Sheet"),
    ("Log Text-Back To Sheet", "Notify Owner Slack"),
    ("Notify Owner Slack", "Respond Text-Back Sent"),
    ("On Workflow Error", "Respond With Error"),
}

PLACEHOLDER_TOKENS = (
    "YOUR_SPREADSHEET_ID",
    "YOUR_TEXTBACK_SHEET_NAME",
    "YOUR_SHEETS_CREDENTIAL_ID",
    "YOUR_TWILIO_CREDENTIAL_ID",
    "YOUR_TWILIO_FROM_NUMBER",
    "YOUR_SLACK_CHANNEL_ID",
    "YOUR_SLACK_CREDENTIAL_ID",
)

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
    re.compile(r"AC[a-f0-9]{32}"),
    re.compile(r"SK[a-f0-9]{32}"),
]


@pytest.fixture(scope="module")
def workflow() -> dict:
    return json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_workflow_is_well_formed(workflow: dict) -> None:
    assert isinstance(workflow, dict)
    for key in ("name", "nodes", "connections", "settings"):
        assert key in workflow
    assert isinstance(workflow["nodes"], list)
    assert len(workflow["nodes"]) >= 10
    assert workflow["name"]


def test_required_nodes(workflow: dict) -> None:
    names = {node["name"] for node in workflow["nodes"]}
    assert REQUIRED_NODE_NAMES <= names
    by_name = {node["name"]: node for node in workflow["nodes"]}
    assert by_name["Twilio Missed Call Webhook"]["type"] == "n8n-nodes-base.webhook"
    assert by_name["Normalise Missed Call"]["type"] == "n8n-nodes-base.code"
    assert by_name["Send Text-Back SMS"]["type"] == "n8n-nodes-base.twilio"
    assert by_name["Log Text-Back To Sheet"]["type"] == "n8n-nodes-base.googleSheets"
    assert by_name["Notify Owner Slack"]["type"] == "n8n-nodes-base.slack"
    assert by_name["On Workflow Error"]["type"] == "n8n-nodes-base.errorTrigger"


def test_nodes_connected(workflow: dict) -> None:
    edges: set[tuple[str, str]] = set()
    for source, outputs in workflow["connections"].items():
        for branch in outputs.get("main", []):
            for link in branch:
                edges.add((source, link["node"]))
    missing = REQUIRED_CONNECTIONS - edges
    assert missing == set(), f"Missing connections: {sorted(missing)}"


def test_placeholders_and_no_secrets(workflow: dict) -> None:
    dumped = json.dumps(workflow)
    for token in PLACEHOLDER_TOKENS:
        assert token in dumped, f"Expected placeholder {token}"
    for pattern in SECRET_PATTERNS:
        assert not pattern.search(dumped), f"Secret-like pattern matched: {pattern.pattern}"
    emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", dumped)
    for email in emails:
        assert email.endswith("@example.com") or email.startswith("YOUR_"), email
    forbidden = ("whirlpool", "beko", "fabriano", "api_key", "password")
    lower = dumped.lower()
    for word in forbidden:
        assert word not in lower


def test_normalise_code_handles_twilio_fields(workflow: dict) -> None:
    code = next(n for n in workflow["nodes"] if n["name"] == "Normalise Missed Call")
    js = code["parameters"]["jsCode"]
    assert "CallSid" in js
    assert "from_phone" in js
    assert "is_missed" in js
    assert "Missed call rejected" in js


def test_dedupe_window_logic_present(workflow: dict) -> None:
    code = next(n for n in workflow["nodes"] if n["name"] == "Dedupe Within Window")
    js = code["parameters"]["jsCode"]
    assert "120" in js
    assert "duplicate" in js
