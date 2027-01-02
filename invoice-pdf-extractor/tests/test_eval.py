from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import evaluate  # noqa: E402

# Regression floor for the invented sample corpus. Real-world PDFs will vary;
# do not raise this silently without re-checking honesty in the README.
MIN_OVERALL_ACCURACY = 0.90
MIN_CLEAN_ACCURACY = 0.90


def test_evaluation_meets_accuracy_threshold(sample_pdfs: Path, ground_truth_dir: Path) -> None:
    results = evaluate.evaluate_corpus(pdf_dir=sample_pdfs, gt_dir=ground_truth_dir)
    assert results["document_count"] >= 20
    assert results["overall_field_accuracy"] >= MIN_OVERALL_ACCURACY, results[
        "overall_field_accuracy"
    ]
    assert results["clean_field_accuracy"] >= MIN_CLEAN_ACCURACY, results["clean_field_accuracy"]
    # Core identity fields should stay very strong on this corpus
    assert results["per_field"]["invoice_number"]["accuracy"] >= 0.95
    assert results["per_field"]["currency"]["accuracy"] >= 0.95
    assert results["per_field"]["total"]["accuracy"] >= 0.90


def test_evaluation_script_main(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out_json = tmp_path / "results.json"
    out_md = tmp_path / "results.md"
    code = evaluate.main(
        [
            "--min-accuracy",
            str(MIN_OVERALL_ACCURACY),
            "--json-out",
            str(out_json),
            "--md-out",
            str(out_md),
        ]
    )
    assert code == 0
    assert out_json.exists()
    assert out_md.exists()
    assert "Overall field accuracy" in out_md.read_text(encoding="utf-8")
