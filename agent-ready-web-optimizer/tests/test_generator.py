"""Generator unit tests."""

from __future__ import annotations

from pathlib import Path

from agent_ready_web_optimizer.fetch import fixture_payload
from agent_ready_web_optimizer.generator import generate_artifacts
from agent_ready_web_optimizer.models import GenerateRequestMeta


def test_generate_llms_artifacts_from_dental_html(fixtures_root: Path) -> None:
    html = fixture_payload("good_site", fixtures_root).html
    artifacts = generate_artifacts(
        html,
        GenerateRequestMeta(
            site_name="Northbridge Dental",
            site_url="https://northbridge-dental.example",
            contact_email="hello@northbridge-dental.example",
            description="Example dental clinic fixture.",
        ),
    )
    assert artifacts.llms_txt.startswith("# ")
    assert "https://northbridge-dental.example" in artifacts.llms_txt
    assert "## " in artifacts.llms_txt
    assert artifacts.llms_full_txt.startswith("# ")
    assert artifacts.json_ld["@context"] == "https://schema.org"
    assert "@graph" in artifacts.json_ld
    assert any("example" in n.lower() or "fixture" in n.lower() for n in artifacts.notes)
