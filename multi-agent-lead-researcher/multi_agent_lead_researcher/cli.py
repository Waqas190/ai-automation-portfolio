"""CLI for the multi-agent lead researcher."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from multi_agent_lead_researcher.export import export_json, export_markdown, to_markdown
from multi_agent_lead_researcher.models import HumanDecision, LeadInput
from multi_agent_lead_researcher.pipeline import LeadResearchPipeline
from multi_agent_lead_researcher.providers import MockLLMProvider

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample_data" / "leads.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="multi-agent-lead-researcher")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run swarm through human gate")
    run.add_argument("--lead-id", default="lead_dental_01")
    run.add_argument("--approve", action="store_true", help="Auto-approve after draft (still no send)")
    run.add_argument("--outdir", type=Path, default=ROOT / "output")

    sub.add_parser("list-leads", help="Show example fixture leads")
    sub.add_parser("serve", help="Print how to start the web UI")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "serve":
        print("Start the interactive app with: python run.py")
        print("Then open http://127.0.0.1:8110/")
        return 0
    if args.command == "list-leads":
        print(SAMPLE.read_text(encoding="utf-8"))
        return 0
    if args.command == "run":
        leads = {row["id"]: LeadInput.model_validate(row) for row in json.loads(SAMPLE.read_text())}
        if args.lead_id not in leads:
            print(f"Unknown lead id {args.lead_id}", file=sys.stderr)
            return 1
        pipe = LeadResearchPipeline(
            provider=MockLLMProvider(),
            checkpoint_dir=args.outdir / "checkpoints",
        )
        state = pipe.start(leads[args.lead_id])
        if args.approve and state.status == "awaiting_human":
            state = pipe.human_decide(state.run_id, HumanDecision(action="approve"))
        export_json(state, args.outdir / f"{state.run_id}.json")
        export_markdown(state, args.outdir / f"{state.run_id}.md")
        print(to_markdown(state))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
