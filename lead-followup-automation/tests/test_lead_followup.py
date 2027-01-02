"""Offline tests for the Palm Grove Properties lead follow-up demo."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

import pytest

from lead_followup import (
    Enquiry,
    choose_agent,
    dedupe_key,
    draft_reply,
    followup_dates,
    load_all_enquiries,
    load_instagram_dms,
    load_website_forms,
    load_whatsapp_messages,
    normalise_email,
    normalise_phone,
    process_enquiries,
    run,
    score_enquiry,
)

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample_data"


def test_normalise_phone_uae_local_and_international() -> None:
    assert normalise_phone("050 555 6677") == "+971505556677"
    assert normalise_phone("971501002001") == "+971501002001"
    assert normalise_phone("+971 52 333 4411") == "+971523334411"
    assert normalise_phone("") == ""


def test_normalise_email_lowercases() -> None:
    assert normalise_email("  Aisha.Rahman@Example.com ") == "aisha.rahman@example.com"


def test_loaders_read_sample_sources() -> None:
    web = load_website_forms(SAMPLE / "website_forms.json")
    wa = load_whatsapp_messages(SAMPLE / "whatsapp_messages.json")
    ig = load_instagram_dms(SAMPLE / "instagram_dms.csv")
    assert len(web) == 3
    assert len(wa) == 3
    assert len(ig) == 3
    assert web[0].source == "website_form"
    assert wa[0].source == "whatsapp"
    assert ig[0].source == "instagram_dm"


def test_dedupe_merges_same_email_across_channels() -> None:
    enquiries = load_all_enquiries(SAMPLE)
    # Aisha appears on website + WhatsApp with same email
    aisha = [e for e in enquiries if "aisha.rahman@example.com" in e.email]
    assert len(aisha) >= 2
    assert dedupe_key(aisha[0]) == dedupe_key(aisha[1])

    result = process_enquiries(enquiries, as_of=date(2026, 3, 15))
    emails = [l.email for l in result.leads if l.email]
    assert emails.count("aisha.rahman@example.com") == 1
    assert result.duplicates_skipped >= 2  # Aisha + James across channels


def test_scoring_marks_urgent_cash_buyer_hot() -> None:
    hot = Enquiry(
        source="website_form",
        raw_id="t1",
        name="James Whitfield",
        email="james.whitfield@example.com",
        phone="+971523334411",
        message="Cash buyer — call today for a viewing",
        received_at="2026-03-11T11:40:00+00:00",
        interest="Villa purchase",
    )
    score, priority = score_enquiry(hot)
    assert score >= 75
    assert priority == "hot"


def test_scoring_cold_when_sparse() -> None:
    cold = Enquiry(
        source="instagram_dm",
        raw_id="t2",
        name="",
        email="",
        phone="",
        message="hi",
        received_at="2026-03-12T00:00:00+00:00",
    )
    score, priority = score_enquiry(cold)
    assert score < 50
    assert priority == "cold"


def test_agent_assignment_prefers_rentals_and_sales() -> None:
    rental = Enquiry(
        source="whatsapp",
        raw_id="t3",
        name="Khalid",
        email="",
        phone="+971552228899",
        message="Need a 3-bed for rent in JLT",
        received_at="2026-03-13T16:20:00+00:00",
        interest="rental",
    )
    sales = Enquiry(
        source="website_form",
        raw_id="t4",
        name="Elena",
        email="elena.costa@example.com",
        phone="+971581112233",
        message="Investor looking to buy a studio",
        received_at="2026-03-14T10:11:00+00:00",
        interest="purchase",
    )
    assert choose_agent(rental, 0)["id"] == "agent_omar"
    assert choose_agent(sales, 0)["id"] == "agent_sara"


def test_draft_reply_includes_agent_and_interest() -> None:
    enquiry = Enquiry(
        source="website_form",
        raw_id="t5",
        name="Noor Al Hashimi",
        email="noor.hashimi@example.com",
        phone="+971505556677",
        message="Studio?",
        received_at="2026-03-12T07:05:00+00:00",
        interest="Studio Business Bay",
    )
    text = draft_reply(enquiry, "Sara Al Maktoum")
    assert "Noor" in text
    assert "Sara Al Maktoum" in text
    assert "Studio Business Bay" in text
    assert "Palm Grove Properties" in text


def test_followup_schedule_and_overdue_alerts() -> None:
    day0, day2, day5, overdue = followup_dates("2026-03-10T08:15:00+00:00", as_of=date(2026, 3, 15))
    assert day0 == "2026-03-10"
    assert day2 == "2026-03-12"
    assert day5 == "2026-03-15"
    assert "day0_overdue" in overdue
    assert "day2_overdue" in overdue
    assert "day5_overdue" not in overdue  # as_of == day5, not after


def test_run_writes_csv_and_summary(tmp_path: Path) -> None:
    result = run(sample_dir=SAMPLE, outdir=tmp_path, as_of=date(2026, 3, 15))
    csv_path = tmp_path / "leads.csv"
    summary_path = tmp_path / "summary.json"
    assert csv_path.exists()
    assert summary_path.exists()
    assert len(result.leads) >= 5
    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows
    assert "draft_reply" in rows[0]
    assert "followup_day0" in rows[0]
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["leads_kept"] == len(result.leads)
    assert "fictional" in summary["business"].lower() or "demo" in summary["disclaimer"].lower()


def test_empty_message_still_produces_lead() -> None:
    enquiry = Enquiry(
        source="website_form",
        raw_id="empty",
        name="Sam Example",
        email="sam@example.com",
        phone="+971500000000",
        message="",
        received_at="2026-03-14T12:00:00+00:00",
    )
    result = process_enquiries([enquiry], as_of=date(2026, 3, 15))
    assert len(result.leads) == 1
    assert result.leads[0].name == "Sam Example"


def test_priority_sort_puts_hot_first() -> None:
    enquiries = load_all_enquiries(SAMPLE)
    result = process_enquiries(enquiries, as_of=date(2026, 3, 15))
    scores = [l.score for l in result.leads]
    assert scores == sorted(scores, reverse=True)
