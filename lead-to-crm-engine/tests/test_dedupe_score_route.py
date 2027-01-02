"""Dedupe, scoring, routing, reply, and schedule unit tests."""

from __future__ import annotations

from datetime import date

from engine.dedupe import dedupe_key, idempotency_key
from engine.models import Enquiry
from engine.reply import draft_reply
from engine.route import choose_owner
from engine.schedule import followup_dates
from engine.score import score_enquiry


def _enq(**kwargs) -> Enquiry:
    base = dict(
        source="website_form",
        raw_id="t1",
        name="Test User",
        email="test@example.com",
        phone="+447700900000",
        message="hello",
        received_at="2026-06-14T08:00:00+00:00",
        interest="",
        company="",
        region="uk",
    )
    base.update(kwargs)
    return Enquiry(**base)


def test_dedupe_prefers_email_then_phone() -> None:
    a = _enq(email="helen.cartwright@example.com", phone="+447700900123")
    b = _enq(email="helen.cartwright@example.com", phone="+447700999999", source="email")
    assert dedupe_key(a) == dedupe_key(b)
    c = _enq(email="", phone="+447700900123")
    d = _enq(email="", phone="+447700900123", source="whatsapp")
    assert dedupe_key(c) == dedupe_key(d)


def test_idempotency_key_is_stable_and_distinct() -> None:
    a = _enq(raw_id="web_1")
    b = _enq(raw_id="web_1")
    c = _enq(raw_id="web_2")
    assert idempotency_key(a) == idempotency_key(b)
    assert idempotency_key(a) != idempotency_key(c)
    assert len(idempotency_key(a)) == 24


def test_hot_urgent_leak_scores_high() -> None:
    hot = _enq(
        message="Urgent leak under the kitchen sink — need a plumber today",
        interest="Emergency plumbing",
    )
    score, priority = score_enquiry(hot)
    assert score >= 75
    assert priority == "hot"


def test_cold_sparse_message() -> None:
    cold = _enq(name="", email="", phone="", message="hi", interest="", region="")
    score, priority = score_enquiry(cold)
    assert score < 50
    assert priority == "cold"


def test_owner_routing_by_region_and_service() -> None:
    sg = _enq(region="sg", interest="Flat deep clean", message="Need cleaning quote")
    uk = _enq(region="uk", interest="Emergency plumbing", message="Leak today")
    au = _enq(region="au", interest="Bathroom renovation", message="Need renovation quote")
    assert choose_owner(sg, 0)["id"] == "owner_priya"
    assert choose_owner(uk, 0)["id"] == "owner_james"
    assert choose_owner(au, 0)["id"] == "owner_mia"


def test_region_specialist_is_stable_without_service_keyword() -> None:
    boiler = _enq(region="uk", interest="Boiler service", message="Boiler service")
    assert choose_owner(boiler, 0)["id"] == "owner_james"
    assert choose_owner(boiler, 7)["id"] == "owner_james"


def test_mild_quote_request_is_warm_not_hot() -> None:
    mild = _enq(
        region="sg",
        source="whatsapp",
        interest="Cleaning",
        message="Need a cleaning quote this week",
        phone="+6591239876",
    )
    score, priority = score_enquiry(mild)
    assert priority == "warm"
    assert score < 75


def test_draft_reply_names_business_and_owner() -> None:
    enq = _enq(name="Helen Cartwright", interest="Emergency plumbing", region="uk")
    text = draft_reply(enq, "James Whitaker")
    assert "Helen" in text
    assert "James Whitaker" in text
    assert "Cedar & Key Home Services" in text
    assert "Emergency plumbing" in text


def test_followup_schedule_and_overdue() -> None:
    day0, day2, day5, overdue = followup_dates(
        "2026-06-14T08:20:00+00:00", as_of=date(2026, 6, 20)
    )
    assert day0 == "2026-06-14"
    assert day2 == "2026-06-16"
    assert day5 == "2026-06-19"
    assert "day0_overdue" in overdue
    assert "day2_overdue" in overdue
    assert "day5_overdue" in overdue
