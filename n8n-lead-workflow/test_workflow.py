"""Offline checks for the importable n8n lead-intake workflow."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
WORKFLOW_PATH = ROOT / "workflow.json"
SAMPLE_PATH = ROOT / "sample-lead.json"

REQUIRED_NODE_NAMES = {
    "Lead Webhook",
    "Normalise Lead Fields",
    "Lookup Email In Sheet",
    "Is Duplicate Email?",
    "Respond Duplicate Skipped",
    "Append Lead To Sheet",
    "Send Confirmation Email",
    "Optional WhatsApp Confirm",
    "Notify Slack Channel",
    "Create Callback Reminder",
    "Respond Lead Accepted",
    "On Workflow Error",
    "Respond With Error",
}

REQUIRED_CONNECTIONS = {
    ("Lead Webhook", "Normalise Lead Fields"),
    ("Normalise Lead Fields", "Lookup Email In Sheet"),
    ("Lookup Email In Sheet", "Is Duplicate Email?"),
    ("Is Duplicate Email?", "Respond Duplicate Skipped"),
    ("Is Duplicate Email?", "Append Lead To Sheet"),
    ("Append Lead To Sheet", "Send Confirmation Email"),
    ("Send Confirmation Email", "Optional WhatsApp Confirm"),
    ("Optional WhatsApp Confirm", "Notify Slack Channel"),
    ("Notify Slack Channel", "Create Callback Reminder"),
    ("Create Callback Reminder", "Respond Lead Accepted"),
    ("On Workflow Error", "Respond With Error"),
}

PLACEHOLDER_TOKENS = (
    "YOUR_SPREADSHEET_ID",
    "YOUR_SHEET_NAME",
    "YOUR_REMINDERS_SHEET_NAME",
    "YOUR_SLACK_CHANNEL_ID",
    "YOUR_SHEETS_CREDENTIAL_ID",
    "YOUR_GMAIL_CREDENTIAL_ID",
    "YOUR_SLACK_CREDENTIAL_ID",
    "YOUR_WHATSAPP_TOKEN",
    "YOUR_WHATSAPP_PHONE_ID",
)

# Patterns that look like real secrets accidentally committed.
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
    re.compile(r"ya29\.[A-Za-z0-9._-]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
]


def first_value(field_data: list, name: str) -> str:
    entry = next((f for f in field_data if str(f.get("name", "")).lower() == name), None)
    if not entry:
        return ""
    values = entry.get("values") or entry.get("value") or []
    if isinstance(values, list):
        return str(values[0] if values else "").strip()
    return str(values or "").strip()


def flatten_payload(payload: dict) -> dict:
    """Mirror of the Normalise Lead Fields Code node (Facebook + flat shapes)."""
    if isinstance(payload.get("field_data"), list):
        field_data = payload["field_data"]
        return {
            "lead_id": str(payload.get("leadgen_id") or payload.get("lead_id") or "").strip(),
            "full_name": first_value(field_data, "full_name") or first_value(field_data, "name"),
            "email": first_value(field_data, "email"),
            "phone": first_value(field_data, "phone_number") or first_value(field_data, "phone"),
            "company": first_value(field_data, "company"),
            "interest": first_value(field_data, "interest"),
            "source": str(payload.get("source") or "facebook_lead_ads").strip(),
            "form_id": str(payload.get("form_id") or "").strip(),
            "created_time": str(payload.get("created_time") or "").strip(),
        }
    return {
        "lead_id": str(payload.get("lead_id") or payload.get("leadgen_id") or "").strip(),
        "full_name": str(payload.get("full_name") or payload.get("name") or "").strip(),
        "email": str(payload.get("email") or "").strip(),
        "phone": str(payload.get("phone_number") or payload.get("phone") or "").strip(),
        "company": str(payload.get("company") or "").strip(),
        "interest": str(payload.get("interest") or "").strip(),
        "source": str(payload.get("source") or "website_form").strip(),
        "form_id": str(payload.get("form_id") or "").strip(),
        "created_time": str(payload.get("created_time") or "").strip(),
    }


def normalise_phone(phone: str) -> str:
    cleaned = re.sub(r"[^\d+]", "", str(phone or ""))
    return cleaned


def normalise_lead(payload: dict) -> dict:
    flat = flatten_payload(payload)
    email = flat["email"].lower()
    phone = normalise_phone(flat["phone"])
    if not flat["full_name"] or not email or "@" not in email:
        raise ValueError("Lead rejected: full_name and a valid email are required.")
    return {
        "lead_id": flat["lead_id"] or "lead_generated",
        "full_name": flat["full_name"],
        "email": email,
        "phone": phone,
        "company": flat["company"],
        "interest": flat["interest"],
        "source": flat["source"],
        "form_id": flat["form_id"],
        "created_time": flat["created_time"],
        "status": "new",
        "notes": "",
    }


@pytest.fixture(scope="module")
def workflow() -> dict:
    return json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sample_lead() -> dict:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_workflow_is_valid_n8n_schema(workflow: dict) -> None:
    assert isinstance(workflow, dict)
    for key in ("name", "nodes", "connections", "settings"):
        assert key in workflow
    assert isinstance(workflow["nodes"], list)
    assert len(workflow["nodes"]) >= 10
    assert isinstance(workflow["connections"], dict)
    assert workflow["name"]


def test_required_nodes_exist_with_clean_names(workflow: dict) -> None:
    names = {node["name"] for node in workflow["nodes"]}
    missing = REQUIRED_NODE_NAMES - names
    assert missing == set(), f"Missing nodes: {sorted(missing)}"

    by_name = {node["name"]: node for node in workflow["nodes"]}
    assert by_name["Lead Webhook"]["type"] == "n8n-nodes-base.webhook"
    assert by_name["Normalise Lead Fields"]["type"] == "n8n-nodes-base.code"
    assert by_name["Lookup Email In Sheet"]["type"] == "n8n-nodes-base.googleSheets"
    assert by_name["Append Lead To Sheet"]["type"] == "n8n-nodes-base.googleSheets"
    assert by_name["Send Confirmation Email"]["type"] == "n8n-nodes-base.gmail"
    assert by_name["Notify Slack Channel"]["type"] == "n8n-nodes-base.slack"
    assert by_name["Create Callback Reminder"]["type"] == "n8n-nodes-base.googleSheets"
    assert by_name["On Workflow Error"]["type"] == "n8n-nodes-base.errorTrigger"
    assert by_name["Optional WhatsApp Confirm"].get("disabled") is True


def test_required_connections(workflow: dict) -> None:
    edges: set[tuple[str, str]] = set()
    for source, outputs in workflow["connections"].items():
        for branch in outputs.get("main", []):
            for link in branch:
                edges.add((source, link["node"]))
    missing = REQUIRED_CONNECTIONS - edges
    assert missing == set(), f"Missing connections: {sorted(missing)}"


def test_error_handling_present(workflow: dict) -> None:
    by_name = {node["name"]: node for node in workflow["nodes"]}
    assert "On Workflow Error" in by_name
    assert "Respond With Error" in by_name
    # Network / side-effect nodes should continue on error where noted.
    for name in (
        "Lookup Email In Sheet",
        "Send Confirmation Email",
        "Optional WhatsApp Confirm",
        "Notify Slack Channel",
        "Create Callback Reminder",
    ):
        assert "onError" in by_name[name], f"{name} should declare onError"


def test_placeholders_present_and_no_secret_leaks(workflow: dict) -> None:
    dumped = json.dumps(workflow)
    for token in PLACEHOLDER_TOKENS:
        assert token in dumped, f"Expected placeholder {token}"

    # No literal private emails outside example.com / placeholder tokens.
    emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", dumped)
    for email in emails:
        assert email.endswith(".example") or email.endswith("@example.com") or email.startswith(
            "YOUR_"
        ), f"Unexpected email in workflow: {email}"

    for pattern in SECRET_PATTERNS:
        assert not pattern.search(dumped), f"Secret-like pattern matched: {pattern.pattern}"

    # Spreadsheet / Slack ids must stay as placeholders, not real-looking ids.
    assert "YOUR_SPREADSHEET_ID" in dumped
    assert "YOUR_SLACK_CHANNEL_ID" in dumped
    assert "xoxb-" not in dumped
    assert "sk-" not in dumped
    assert "Bearer YOUR_WHATSAPP_TOKEN" in dumped


def test_sample_lead_maps_to_normalised_row(sample_lead: dict) -> None:
    row = normalise_lead(sample_lead)
    assert row["full_name"] == "Sofia Ricci"
    assert row["email"] == "sofia.ricci@example.com"
    assert row["phone"] == "+393330000202"
    assert row["company"] == "Harbour Light Ceramics"
    assert row["interest"] == "Studio membership"
    assert row["source"] == "facebook_lead_ads"
    assert row["lead_id"] == "lead_demo_10042"
    assert row["status"] == "new"
    assert row["form_id"] == "form_demo_7781"


def test_flat_website_payload_and_dedupe_key() -> None:
    flat = {
        "full_name": "  Luca Bianchi ",
        "email": "Luca.Bianchi@Example.COM",
        "phone_number": "+39 (333) 000-0303",
        "company": "River Mill Pottery",
        "interest": "Workshop booking",
        "source": "website_form",
        "lead_id": "web_9001",
    }
    row = normalise_lead(flat)
    assert row["full_name"] == "Luca Bianchi"
    assert row["email"] == "luca.bianchi@example.com"
    assert row["phone"] == "+393330000303"
    assert row["source"] == "website_form"

    # Duplicate detection is keyed on normalised email.
    existing = {"sofia.ricci@example.com", "luca.bianchi@example.com"}
    assert row["email"] in existing


def test_rejects_missing_email_or_name() -> None:
    with pytest.raises(ValueError, match="required"):
        normalise_lead({"full_name": "No Email", "field_data": []})
    with pytest.raises(ValueError, match="required"):
        normalise_lead({"email": "solo@example.com", "field_data": [{"name": "email", "values": ["solo@example.com"]}]})


def test_code_node_contains_normalisation_logic(workflow: dict) -> None:
    code_node = next(n for n in workflow["nodes"] if n["name"] == "Normalise Lead Fields")
    js = code_node["parameters"]["jsCode"]
    assert "field_data" in js
    assert "toLowerCase" in js
    assert "full_name" in js
    assert "Lead rejected" in js


def test_sheet_append_maps_expected_columns(workflow: dict) -> None:
    append = next(n for n in workflow["nodes"] if n["name"] == "Append Lead To Sheet")
    columns = append["parameters"]["columns"]["value"]
    for key in (
        "received_at",
        "lead_id",
        "full_name",
        "email",
        "phone",
        "company",
        "interest",
        "source",
        "status",
    ):
        assert key in columns


def test_sample_uses_only_fictional_data(sample_lead: dict) -> None:
    dumped = json.dumps(sample_lead).lower()
    assert "example.com" in dumped
    assert "+39 333 000 0202" in json.dumps(sample_lead)
    forbidden = ("whirlpool", "fabriano", "api_key", "password", "secret")
    for word in forbidden:
        assert word not in dumped
