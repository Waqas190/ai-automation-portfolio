"""End-to-end extract → validate → review → export pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .extract import extract_from_pdf
from .export import (
    export_generic_csv,
    export_quickbooks_bills_csv,
    export_xero_bills_csv,
)
from .llm_hook import enrich_with_llm, llm_enabled
from .models import ExtractedDocument
from .review import build_review_queue, save_review_queue
from .validate import DEFAULT_CONFIDENCE_THRESHOLD, validate_document


def process_pdf(
    path: str | Path,
    *,
    seen_keys: set[str] | None = None,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    use_llm: bool | None = None,
) -> ExtractedDocument:
    path = Path(path)
    doc = extract_from_pdf(path)
    should_llm = llm_enabled() if use_llm is None else use_llm
    if should_llm:
        doc = enrich_with_llm(doc)
    return validate_document(
        doc, seen_keys=seen_keys, confidence_threshold=confidence_threshold
    )


def process_folder(
    folder: str | Path,
    *,
    outdir: str | Path,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    use_llm: bool | None = None,
    pattern: str = "*.pdf",
) -> dict:
    folder = Path(folder)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(folder.glob(pattern))
    if not pdfs:
        raise FileNotFoundError(f"No PDFs matching {pattern!r} in {folder}")

    seen: set[str] = set()
    documents: list[ExtractedDocument] = []
    for pdf in pdfs:
        documents.append(
            process_pdf(
                pdf,
                seen_keys=seen,
                confidence_threshold=confidence_threshold,
                use_llm=use_llm,
            )
        )

    # Persist per-document JSON
    docs_dir = outdir / "documents"
    docs_dir.mkdir(parents=True, exist_ok=True)
    for doc in documents:
        stem = Path(doc.source_path).stem
        (docs_dir / f"{stem}.json").write_text(
            json.dumps(doc.to_dict(), indent=2), encoding="utf-8"
        )

    queue = build_review_queue(documents, confidence_threshold=confidence_threshold)
    save_review_queue(queue, outdir / "review_queue.json")

    # Export only documents that do not need review (approved-ready)
    ready = [doc for doc in documents if not doc.needs_review]
    export_generic_csv(ready, outdir / "export_generic.csv")
    export_xero_bills_csv(ready, outdir / "export_xero_bills.csv")
    export_quickbooks_bills_csv(ready, outdir / "export_quickbooks_bills.csv")

    # Also write full exports (including review items) for inspection
    export_generic_csv(documents, outdir / "export_generic_all.csv")
    export_xero_bills_csv(documents, outdir / "export_xero_bills_all.csv")
    export_quickbooks_bills_csv(documents, outdir / "export_quickbooks_bills_all.csv")

    summary = {
        "input_folder": str(folder),
        "pdf_count": len(documents),
        "ready_count": len(ready),
        "review_count": len(queue),
        "confidence_threshold": confidence_threshold,
        "llm_enabled": llm_enabled() if use_llm is None else bool(use_llm),
        "outputs": {
            "review_queue": str(outdir / "review_queue.json"),
            "generic_csv": str(outdir / "export_generic.csv"),
            "xero_csv": str(outdir / "export_xero_bills.csv"),
            "quickbooks_csv": str(outdir / "export_quickbooks_bills.csv"),
        },
    }
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def documents_from_json_dir(folder: str | Path) -> list[ExtractedDocument]:
    folder = Path(folder)
    docs: list[ExtractedDocument] = []
    for path in sorted(folder.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        docs.append(ExtractedDocument.from_dict(data))
    return docs
