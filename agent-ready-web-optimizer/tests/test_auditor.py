"""Deterministic offline auditor tests."""

from __future__ import annotations

from pathlib import Path

from agent_ready_web_optimizer.auditor import audit_site
from agent_ready_web_optimizer.fetch import fixture_payload


def test_good_dental_site_scores_high(fixtures_root: Path) -> None:
    report = audit_site(fixture_payload("good_site", fixtures_root))
    assert report.score >= 80
    assert report.grade in {"A", "B"}
    cats = {c.category: c.score for c in report.categories}
    assert cats["llms_txt"] >= 80
    assert cats["robots_ai"] >= 80
    assert cats["structured_data"] >= 80
    assert cats["semantic_html"] >= 70


def test_poor_site_scores_low_and_lists_fixes(fixtures_root: Path) -> None:
    report = audit_site(fixture_payload("poor_site", fixtures_root))
    assert report.score < 55
    assert report.grade == "F"
    assert len(report.prioritized_fixes) >= 3
    codes = {f.code for f in report.prioritized_fixes}
    assert "llms_missing" in codes or any("llms" in f.code for f in report.prioritized_fixes)


def test_agency_sample_is_auditible(fixtures_root: Path) -> None:
    report = audit_site(fixture_payload("agency_site", fixtures_root))
    assert 50 <= report.score <= 100
    assert report.to_markdown().startswith("# Agent-readiness audit")


def test_audit_is_deterministic(fixtures_root: Path) -> None:
    a = audit_site(fixture_payload("good_site", fixtures_root))
    b = audit_site(fixture_payload("good_site", fixtures_root))
    assert a.model_dump() == b.model_dump()
