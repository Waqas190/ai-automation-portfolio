"""End-to-end FastAPI tests: UI, audit, generate, agent permissions, provenance."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_ui(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True

    ui = client.get("/")
    assert ui.status_code == 200
    assert "text/html" in ui.headers["content-type"]
    body = ui.text
    assert "Agent-Ready Web Optimizer" in body
    assert "Run readiness audit" in body
    assert "Agent Dual Interface" in body


def test_sample_and_audit_generate_flow(client: TestClient) -> None:
    sample = client.get("/samples/dental")
    assert sample.status_code == 200
    assert "example fixture" in sample.json()["note"].lower()

    audit = client.post("/audit", json={"sample": "dental"})
    assert audit.status_code == 200
    report = audit.json()["report"]
    assert report["score"] >= 80
    assert "markdown" in audit.json()

    poor = client.post("/audit", json={"sample": "poor"})
    assert poor.status_code == 200
    assert poor.json()["report"]["score"] < 55

    gen = client.post("/generate", json={"sample": "dental"})
    assert gen.status_code == 200
    payload = gen.json()
    assert payload["llms_txt"].startswith("# ")
    assert "llms-full" in payload["llms_full_txt"].lower() or payload["llms_full_txt"].startswith("# ")
    assert payload["json_ld"]["@context"] == "https://schema.org"


def test_agent_manifest_describes_capabilities(client: TestClient) -> None:
    res = client.get("/agent/manifest")
    assert res.status_code == 200
    data = res.json()
    names = {c["name"] for c in data["capabilities"]}
    assert "check_availability" in names
    assert "create_booking" in names
    assert "cancel_booking" in names
    assert "issue_refund" in names
    assert data["identity"]["demo_tokens"]


def test_agent_execute_allows_scoped_and_denies_forbidden(client: TestClient) -> None:
    allowed = client.post(
        "/agent/execute",
        json={
            "token": "agent_booking_writer",
            "action": "check_availability",
            "params": {"date": "2027-03-02"},
        },
    )
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
    assert allowed.json()["result"]["open_slots"]

    booked = client.post(
        "/agent/execute",
        json={
            "token": "agent_booking_writer",
            "action": "create_booking",
            "params": {
                "slot_id": "slot_tue_0900",
                "guest_name": "Alex Example",
                "guest_email": "alex@example.com",
            },
        },
    )
    assert booked.status_code == 200
    assert booked.json()["result"]["created"] is True

    denied_cancel = client.post(
        "/agent/execute",
        json={
            "token": "agent_booking_writer",
            "action": "cancel_booking",
            "params": {"booking_id": "bk_demo"},
        },
    )
    assert denied_cancel.status_code == 403
    assert denied_cancel.json()["ok"] is False

    denied_refund = client.post(
        "/agent/execute",
        json={
            "token": "agent_booking_writer",
            "action": "issue_refund",
            "params": {"booking_id": "bk_demo", "amount": 40},
        },
    )
    assert denied_refund.status_code == 403

    reader_denied = client.post(
        "/agent/execute",
        json={
            "token": "agent_booking_reader",
            "action": "create_booking",
            "params": {
                "slot_id": "slot_tue_1100",
                "guest_name": "Sam",
                "guest_email": "sam@example.com",
            },
        },
    )
    assert reader_denied.status_code == 403

    prov = client.get("/agent/provenance")
    assert prov.status_code == 200
    entries = prov.json()["entries"]
    assert len(entries) >= 5
    statuses = {e["status"] for e in entries}
    assert "ok" in statuses
    assert "forbidden" in statuses
    # Every call recorded, including denials.
    assert all("provenance" in e["id"] or e["id"].startswith("prov_") for e in entries)


def test_unknown_token_is_unauthorized(client: TestClient) -> None:
    res = client.post(
        "/agent/execute",
        json={"token": "not_a_real_token", "action": "check_availability", "params": {}},
    )
    assert res.status_code == 401
