"""Command-line interface for the invoice PDF extractor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .pipeline import process_folder, process_pdf
from .validate import DEFAULT_CONFIDENCE_THRESHOLD


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="invoice-pdf-extractor",
        description=(
            "Extract supplier invoices and quotes from text-based PDFs, "
            "validate totals, queue low-confidence fields for human review, "
            "and export CSV for spreadsheets, Xero and QuickBooks."
        ),
    )
    parser.add_argument(
        "input",
        help="PDF file or folder of PDFs to process",
    )
    parser.add_argument(
        "-o",
        "--outdir",
        default="output",
        help="Output directory for JSON, review queue and CSV exports (default: output)",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_CONFIDENCE_THRESHOLD,
        help=f"Confidence threshold for human review (default: {DEFAULT_CONFIDENCE_THRESHOLD})",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help=(
            "Enable optional OpenAI-compatible LLM enrichment "
            "(requires INVOICE_EXTRACTOR_LLM=1 and an API key)"
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the summary JSON to stdout",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    target = Path(args.input)
    outdir = Path(args.outdir)

    use_llm = True if args.llm else False

    if target.is_file():
        doc = process_pdf(
            target,
            confidence_threshold=args.threshold,
            use_llm=use_llm if args.llm else None,
        )
        outdir.mkdir(parents=True, exist_ok=True)
        out_path = outdir / f"{target.stem}.json"
        out_path.write_text(json.dumps(doc.to_dict(), indent=2), encoding="utf-8")
        # Single-file export helpers
        from .export import (
            export_generic_csv,
            export_quickbooks_bills_csv,
            export_xero_bills_csv,
        )
        from .review import build_review_queue, save_review_queue

        queue = build_review_queue([doc], confidence_threshold=args.threshold)
        save_review_queue(queue, outdir / "review_queue.json")
        ready = [] if doc.needs_review else [doc]
        export_generic_csv(ready, outdir / "export_generic.csv")
        export_xero_bills_csv(ready, outdir / "export_xero_bills.csv")
        export_quickbooks_bills_csv(ready, outdir / "export_quickbooks_bills.csv")
        summary = {
            "input": str(target),
            "needs_review": doc.needs_review,
            "review_reasons": doc.review_reasons,
            "output": str(out_path),
        }
    elif target.is_dir():
        summary = process_folder(
            target,
            outdir=outdir,
            confidence_threshold=args.threshold,
            use_llm=use_llm if args.llm else None,
        )
    else:
        parser.error(f"Input not found: {target}")
        return 2

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"Processed → {outdir}")
        if "pdf_count" in summary:
            print(
                f"PDFs: {summary['pdf_count']} | "
                f"ready: {summary['ready_count']} | "
                f"review: {summary['review_count']}"
            )
        elif summary.get("needs_review"):
            print("Needs human review:")
            for reason in summary.get("review_reasons", []):
                print(f"  - {reason}")
        else:
            print("Ready for export (no review flags).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
