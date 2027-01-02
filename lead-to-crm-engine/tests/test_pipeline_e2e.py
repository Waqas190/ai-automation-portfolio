"""End-to-end pipeline on sample data plus loader edge cases."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from engine.loaders import (
    enquiries_from_dicts,
    load_all_enquiries,
    load_email_enquiries,
    load_meta_lead_ads,
    load_website_forms,
    load_whatsapp_messages,
)
from engine.pipeline import process_enquiries, run_pipeline

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample_data"


def test_loaders_read_all_channels() -> None:
    web = load_website_forms(SAMPLE / "website_forms.json")
    email = load_email_enquiries(SAMPLE / "email_enquiries.json")
    wa = load_whatsapp_messages(SAMPLE / "whatsapp_messages.json")
    meta = load_meta_lead_ads(SAMPLE / "meta_lead_ads.json")
    assert len(web) == 3
    assert len(email) == 3
    assert len(wa) == 3
    assert len(meta) == 3
    assert web[0].phone.startswith("+44")
    assert web[1].phone.startswith("+65")
    assert web[2].phone.startswith("+61")
    assert meta[0].source == "meta_lead_ads"
    assert meta[0].email == "priya.shah@example.com"


def test_e2e_sample_pipeline_dedupes_and_exports(tmp_path: Path) -> None:
    result = run_pipeline(
        sample_dir=SAMPLE,
        outdir=tmp_path,
        as_of=date(2026, 6, 20),
        push=True,
        dry_run=True,
    )
    # 12 raw enquiries; Helen (web+email), Wei Ling (web+wa), Oliver (web+meta) = 3 dupes
    assert sum(result.source_counts.values()) == 12
    assert result.duplicates_skipped >= 3
    assert len(result.leads) == 12 - result.duplicates_skipped
    assert result.priority_counts.get("hot", 0) >= 1

    emails = [l.email for l in result.leads if l.email]
    assert emails.count("helen.cartwright@example.com") == 1
    assert emails.count("oliver.bennett@example.com") == 1

    csv_path = tmp_path / "leads.csv"
    summary_path = tmp_path / "summary.json"
    assert csv_path.exists() and summary_path.exists()
    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == len(result.leads)
    assert all(r["sheets_push"] == "ok" for r in rows)
    assert all(r["hubspot_push"] == "ok" for r in rows)

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert "invented" in summary["disclaimer"].lower() or "example" in summary["disclaimer"].lower()
    assert summary["dead_letter_count"] == 0
    assert (tmp_path / "idempotency.json").exists()


def test_overdue_alerts_fire_for_old_leads() -> None:
    enquiries = load_all_enquiries(SAMPLE)
    result = process_enquiries(enquiries, as_of=date(2026, 6, 20), push=True, dry_run=True)
    overdue = [l for l in result.leads if l.overdue_alerts]
    assert overdue
    assert any("day0_overdue" in a for a in result.alerts)


def test_enquiries_from_dicts_meta_and_flat() -> None:
    rows = [
        {
            "full_name": "Ada Example",
            "email": "ada@example.com",
            "phone": "07700900111",
            "region": "uk",
            "source": "website_form",
            "interest": "Plumbing",
            "message": "Need a quote",
        },
        {
            "leadgen_id": "meta_x",
            "region": "sg",
            "field_data": [
                {"name": "full_name", "values": ["Ben Example"]},
                {"name": "email", "values": ["ben@example.com"]},
                {"name": "phone_number", "values": ["91239876"]},
                {"name": "interest", "values": ["Cleaning"]},
            ],
        },
    ]
    enqs = enquiries_from_dicts(rows)
    assert len(enqs) == 2
    assert enqs[0].phone == "+447700900111"
    assert enqs[1].source == "meta_lead_ads"
    assert enqs[1].phone == "+6591239876"


def test_second_run_idempotent_pushes(tmp_path: Path) -> None:
    first = run_pipeline(SAMPLE, tmp_path, as_of=date(2026, 6, 20), dry_run=True)
    second = run_pipeline(SAMPLE, tmp_path, as_of=date(2026, 6, 20), dry_run=True)
    replays = [p for p in second.push_results if p.idempotent_replay]
    assert replays
    assert len(first.leads) == len(second.leads)
