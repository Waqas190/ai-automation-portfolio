"""CLI for offline audit and artifact generation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_ready_web_optimizer.auditor import audit_site
from agent_ready_web_optimizer.fetch import fixture_payload
from agent_ready_web_optimizer.generator import generate_artifacts
from agent_ready_web_optimizer.models import AuditInput, GenerateRequestMeta

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-ready-web-optimizer",
        description="Audit Agent-Native readiness and generate llms.txt artifacts.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    audit = sub.add_parser("audit", help="Run a readiness audit")
    audit.add_argument("--sample", choices=["good_site", "agency_site", "poor_site"])
    audit.add_argument("--html", type=Path)
    audit.add_argument("--robots", type=Path)
    audit.add_argument("--llms", type=Path)
    audit.add_argument("--llms-full", type=Path)
    audit.add_argument("--sitemap", type=Path)
    audit.add_argument("--json", action="store_true")
    audit.add_argument("--url", help="Live URL (optional; requires network)")

    gen = sub.add_parser("generate", help="Generate llms.txt / llms-full.txt / JSON-LD")
    gen.add_argument("--sample", choices=["good_site", "agency_site", "poor_site"])
    gen.add_argument("--html", type=Path)
    gen.add_argument("--site-name", default="Example Site")
    gen.add_argument("--site-url", default="https://example.com")
    gen.add_argument("--email", default="hello@example.com")
    gen.add_argument("--outdir", type=Path, default=ROOT / "output")

    sub.add_parser("serve", help="Print how to start the web UI")
    return parser


def _read(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve":
        print("Start the interactive app with: python run.py")
        print("Then open http://127.0.0.1:8100/")
        return 0

    if args.command == "audit":
        if args.url:
            from agent_ready_web_optimizer.fetch import fetch_audit_input

            data = fetch_audit_input(args.url)
        elif args.sample:
            data = fixture_payload(args.sample, FIXTURES)
        else:
            data = AuditInput(
                html=_read(args.html),
                robots_txt=_read(args.robots),
                llms_txt=_read(args.llms),
                llms_full_txt=_read(args.llms_full),
                sitemap_xml=_read(args.sitemap),
            )
        report = audit_site(data)
        if args.json:
            print(json.dumps(report.model_dump(), indent=2))
        else:
            print(report.to_markdown())
        return 0

    if args.command == "generate":
        if args.sample:
            html = fixture_payload(args.sample, FIXTURES).html
        else:
            html = _read(args.html)
        artifacts = generate_artifacts(
            html,
            GenerateRequestMeta(
                site_name=args.site_name,
                site_url=args.site_url,
                contact_email=args.email,
            ),
        )
        outdir: Path = args.outdir
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "llms.txt").write_text(artifacts.llms_txt, encoding="utf-8")
        (outdir / "llms-full.txt").write_text(artifacts.llms_full_txt, encoding="utf-8")
        (outdir / "schema.jsonld").write_text(
            json.dumps(artifacts.json_ld, indent=2),
            encoding="utf-8",
        )
        print(f"Wrote artifacts to {outdir}")
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
