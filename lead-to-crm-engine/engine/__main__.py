"""python -m engine"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from .pipeline import DEFAULT_OUTDIR, SAMPLE_DIR, run_pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cedar & Key Home Services — Lead-to-CRM & Follow-Up Engine"
    )
    parser.add_argument("--sample-dir", type=Path, default=SAMPLE_DIR)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR)
    parser.add_argument(
        "--as-of",
        type=str,
        default="2026-06-20",
        help="ISO date used to mark overdue follow-ups (default: 2026-06-20)",
    )
    parser.add_argument(
        "--no-push",
        action="store_true",
        help="Score and schedule only — skip Sheets/HubSpot adapters",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Attempt live API calls (requires credentials). Default is dry-run.",
    )
    args = parser.parse_args(argv)
    as_of = date.fromisoformat(args.as_of)
    dry_run = False if args.live else True
    result = run_pipeline(
        sample_dir=args.sample_dir,
        outdir=args.outdir,
        as_of=as_of,
        push=not args.no_push,
        dry_run=dry_run,
    )
    total_in = sum(result.source_counts.values())
    print(
        f"Processed {total_in} enquiries → {len(result.leads)} leads, "
        f"{result.duplicates_skipped} duplicates skipped."
    )
    print(
        f"Pushes: {sum(1 for p in result.push_results if p.ok)} ok, "
        f"{sum(1 for p in result.push_results if not p.ok)} failed, "
        f"{len(result.dead_letters)} dead-letter entries."
    )
    print(f"Wrote {args.outdir / 'leads.csv'} and {args.outdir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
