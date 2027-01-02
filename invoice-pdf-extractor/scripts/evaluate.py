#!/usr/bin/env python3
"""Field-level evaluation against invented ground-truth JSON.

Reports honest accuracy. Also used by tests to prevent silent regressions.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from invoice_pdf_extractor.models import money
from invoice_pdf_extractor.pipeline import process_pdf

PDF_DIR = ROOT / "samples" / "pdfs"
GT_DIR = ROOT / "samples" / "ground_truth"
EVAL_DIR = ROOT / "eval"

# Minimum overall field accuracy required by the regression test.
# Honest floor based on the offline regex extractor + invented samples.
DEFAULT_MIN_ACCURACY = 0.80

SCALAR_FIELDS = [
    "supplier",
    "invoice_number",
    "invoice_date",
    "due_date",
    "currency",
    "subtotal",
    "tax_label",
    "tax_amount",
    "tax_rate",
    "total",
    "doc_type",
]


def _norm_str(value: object) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _close_num(a: object, b: object, tol: float = 0.05) -> bool:
    ma, mb = money(a), money(b)
    if ma is None or mb is None:
        return False
    return abs(ma - mb) <= tol


def compare_field(name: str, predicted: object, expected: object) -> bool:
    if name in {"subtotal", "tax_amount", "tax_rate", "total"}:
        return _close_num(predicted, expected)
    if name == "invoice_number":
        return _norm_str(predicted).replace(" ", "") == _norm_str(expected).replace(" ", "")
    if name == "supplier":
        # Allow predicted supplier to contain the expected name (or vice versa)
        p, e = _norm_str(predicted), _norm_str(expected)
        return bool(p) and bool(e) and (e in p or p in e)
    return _norm_str(predicted) == _norm_str(expected)


def field_value(doc, name: str):
    if name == "doc_type":
        return doc.doc_type
    field = getattr(doc, name, None)
    return None if field is None else field.value


def evaluate_corpus(
    pdf_dir: Path = PDF_DIR,
    gt_dir: Path = GT_DIR,
) -> dict:
    gt_files = sorted(gt_dir.glob("*.json"))
    if not gt_files:
        raise FileNotFoundError(f"No ground-truth JSON in {gt_dir}")

    per_field_correct = {name: 0 for name in SCALAR_FIELDS}
    per_field_total = {name: 0 for name in SCALAR_FIELDS}
    line_item_correct = 0
    line_item_total = 0
    rows = []

    seen: set[str] = set()
    for gt_path in gt_files:
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        stem = gt.get("file_stem") or gt_path.stem
        pdf_path = pdf_dir / f"{stem}.pdf"
        if not pdf_path.exists():
            raise FileNotFoundError(f"Missing PDF for ground truth: {pdf_path}")

        doc = process_pdf(pdf_path, seen_keys=seen, use_llm=False)
        field_results = {}
        doc_correct = 0
        doc_total = 0
        for name in SCALAR_FIELDS:
            expected = gt.get(name)
            if expected is None or expected == "":
                continue
            predicted = field_value(doc, name)
            ok = compare_field(name, predicted, expected)
            per_field_total[name] += 1
            doc_total += 1
            if ok:
                per_field_correct[name] += 1
                doc_correct += 1
            field_results[name] = {
                "expected": expected,
                "predicted": predicted,
                "ok": ok,
            }

        # Line items: count matching description+qty+totals
        expected_lines = gt.get("line_items") or []
        predicted_lines = doc.line_items
        for idx, expected_line in enumerate(expected_lines):
            line_item_total += 1
            doc_total += 1
            matched = False
            if idx < len(predicted_lines):
                pred = predicted_lines[idx]
                matched = (
                    compare_field("supplier", pred.description, expected_line["description"])
                    and _close_num(pred.quantity, expected_line["quantity"])
                    and _close_num(pred.unit_amount, expected_line["unit_amount"])
                    and _close_num(pred.line_total, expected_line["line_total"])
                )
            if matched:
                line_item_correct += 1
                doc_correct += 1

        accuracy = doc_correct / doc_total if doc_total else 0.0
        rows.append(
            {
                "file_stem": stem,
                "correct": doc_correct,
                "total": doc_total,
                "accuracy": round(accuracy, 4),
                "needs_review": doc.needs_review,
                "intentionally_invalid": bool(gt.get("intentionally_invalid")),
                "fields": field_results,
            }
        )

    field_accuracy = {}
    for name in SCALAR_FIELDS:
        total = per_field_total[name]
        field_accuracy[name] = {
            "correct": per_field_correct[name],
            "total": total,
            "accuracy": round(per_field_correct[name] / total, 4) if total else None,
        }

    overall_correct = sum(r["correct"] for r in rows)
    overall_total = sum(r["total"] for r in rows)
    overall = round(overall_correct / overall_total, 4) if overall_total else 0.0

    # Clean subset: exclude intentionally invalid docs from a secondary score
    clean_rows = [r for r in rows if not r["intentionally_invalid"]]
    clean_correct = sum(r["correct"] for r in clean_rows)
    clean_total = sum(r["total"] for r in clean_rows)
    clean_overall = round(clean_correct / clean_total, 4) if clean_total else 0.0

    return {
        "document_count": len(rows),
        "overall_field_accuracy": overall,
        "clean_field_accuracy": clean_overall,
        "line_items": {
            "correct": line_item_correct,
            "total": line_item_total,
            "accuracy": round(line_item_correct / line_item_total, 4)
            if line_item_total
            else None,
        },
        "per_field": field_accuracy,
        "documents": rows,
    }


def render_markdown_table(results: dict) -> str:
    lines = [
        "| Document | Accuracy | Review queued | Notes |",
        "| --- | ---: | --- | --- |",
    ]
    for row in results["documents"]:
        note = "intentional error sample" if row["intentionally_invalid"] else ""
        if row["file_stem"].endswith("_dup"):
            note = (note + "; duplicate").strip("; ")
        lines.append(
            f"| `{row['file_stem']}` | {row['accuracy']*100:.1f}% | "
            f"{'yes' if row['needs_review'] else 'no'} | {note} |"
        )
    lines.append("")
    lines.append(
        f"**Overall field accuracy (all samples):** "
        f"{results['overall_field_accuracy']*100:.1f}%"
    )
    lines.append(
        f"**Clean samples only (excludes intentional maths errors):** "
        f"{results['clean_field_accuracy']*100:.1f}%"
    )
    lines.append("")
    lines.append("| Field | Accuracy | Correct / Total |")
    lines.append("| --- | ---: | ---: |")
    for name, stats in results["per_field"].items():
        if not stats["total"]:
            continue
        lines.append(
            f"| {name} | {stats['accuracy']*100:.1f}% | "
            f"{stats['correct']} / {stats['total']} |"
        )
    li = results["line_items"]
    if li["total"]:
        lines.append(
            f"| line_items | {li['accuracy']*100:.1f}% | {li['correct']} / {li['total']} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate invoice PDF extraction accuracy")
    parser.add_argument("--min-accuracy", type=float, default=None)
    parser.add_argument("--json-out", type=Path, default=EVAL_DIR / "latest-results.json")
    parser.add_argument("--md-out", type=Path, default=EVAL_DIR / "latest-results.md")
    args = parser.parse_args(argv)

    results = evaluate_corpus()
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    md = render_markdown_table(results)
    args.md_out.write_text(md + "\n", encoding="utf-8")
    print(md)
    print(f"\nWrote {args.json_out}")
    if args.min_accuracy is not None and results["overall_field_accuracy"] < args.min_accuracy:
        print(
            f"FAIL: overall accuracy {results['overall_field_accuracy']:.4f} "
            f"< minimum {args.min_accuracy:.4f}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
