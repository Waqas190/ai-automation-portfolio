"""Static checks that the browser demo mirrors core engine behaviour."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Prefer published Pages demo; fall back to project-local demo copy.
CANDIDATES = [
    ROOT.parent / "docs" / "demos" / "lead-to-crm-engine" / "app.js",
    ROOT / "demo" / "app.js",
]


def _demo_js() -> Path:
    for path in CANDIDATES:
        if path.exists():
            return path
    raise FileNotFoundError("demo app.js not found under docs/demos or lead-to-crm-engine/demo")


def test_demo_js_contains_core_pipeline_symbols() -> None:
    js = _demo_js().read_text(encoding="utf-8")
    for token in (
        "normalisePhone",
        "normaliseEmail",
        "dedupeKey",
        "scoreEnquiry",
        "chooseOwner",
        "draftReply",
        "followupDates",
        "processEnquiries",
        "exportCsv",
        "+44",
        "+65",
        "+61",
        "Cedar & Key",
    ):
        assert token in js, f"Missing {token} in demo JS"


def test_demo_html_has_form_import_and_table() -> None:
    html_candidates = [
        ROOT.parent / "docs" / "demos" / "lead-to-crm-engine" / "index.html",
        ROOT / "demo" / "index.html",
    ]
    html_path = next(p for p in html_candidates if p.exists())
    html = html_path.read_text(encoding="utf-8")
    assert 'id="lead-form"' in html
    assert 'id="import-area"' in html
    assert 'id="leads-table"' in html
    assert 'id="export-btn"' in html
    assert "viewport" in html
    assert "invented" in html.lower() or "example" in html.lower()


def test_demo_phone_helpers_cover_regions() -> None:
    js = _demo_js().read_text(encoding="utf-8")
    # Lightweight parse: ensure UK/SG/AU branches exist
    assert re.search(r"uk|447", js, re.I)
    assert re.search(r"sg|65", js)
    assert re.search(r"au|61", js)
