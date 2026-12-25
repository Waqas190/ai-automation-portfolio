"""CLI smoke tests (offline)."""

from __future__ import annotations

from pathlib import Path

from agent_ready_web_optimizer.cli import main


def test_cli_audit_sample(capsys) -> None:
    assert main(["audit", "--sample", "good_site"]) == 0
    out = capsys.readouterr().out
    assert "Agent-readiness audit" in out
    assert "/100" in out


def test_cli_generate_writes_files(tmp_path: Path) -> None:
    outdir = tmp_path / "out"
    assert main([
        "generate",
        "--sample",
        "good_site",
        "--site-name",
        "Northbridge Dental",
        "--outdir",
        str(outdir),
    ]) == 0
    assert (outdir / "llms.txt").is_file()
    assert (outdir / "llms-full.txt").is_file()
    assert (outdir / "schema.jsonld").is_file()
