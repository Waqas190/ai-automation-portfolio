from __future__ import annotations

import json
from pathlib import Path

from invoice_pdf_extractor.export import XERO_BILL_COLUMNS
from invoice_pdf_extractor.llm_hook import llm_enabled
from invoice_pdf_extractor.pipeline import process_folder, process_pdf


def test_llm_off_by_default(monkeypatch) -> None:
    monkeypatch.delenv("INVOICE_EXTRACTOR_LLM", raising=False)
    assert llm_enabled() is False


def test_process_folder_writes_exports(sample_pdfs: Path, tmp_path: Path) -> None:
    # Use a tiny subset folder
    subset = tmp_path / "pdfs"
    subset.mkdir()
    for name in (
        "gbp_inv_harbour_stationery.pdf",
        "gbp_inv_bad_total_mismatch.pdf",
        "sgd_inv_marina_bay_supplies.pdf",
    ):
        (subset / name).write_bytes((sample_pdfs / name).read_bytes())

    outdir = tmp_path / "out"
    summary = process_folder(subset, outdir=outdir, use_llm=False)
    assert summary["pdf_count"] == 3
    assert summary["review_count"] >= 1
    assert (outdir / "export_generic.csv").exists()
    assert (outdir / "export_xero_bills.csv").exists()
    assert (outdir / "export_quickbooks_bills.csv").exists()
    assert (outdir / "review_queue.json").exists()
    header = (outdir / "export_xero_bills_all.csv").read_text(encoding="utf-8").splitlines()[0]
    assert header.split(",") == XERO_BILL_COLUMNS


def test_process_pdf_single(sample_pdfs: Path) -> None:
    doc = process_pdf(sample_pdfs / "aud_inv_sunharbour_office.pdf", use_llm=False)
    assert doc.currency and doc.currency.value == "AUD"
    assert doc.total and float(doc.total.value) > 0
