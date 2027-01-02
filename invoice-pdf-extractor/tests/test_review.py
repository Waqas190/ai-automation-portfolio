from __future__ import annotations

from invoice_pdf_extractor.models import ExtractedDocument, FieldValue
from invoice_pdf_extractor.review import apply_corrections, build_review_queue
from invoice_pdf_extractor.validate import validate_document


def test_review_queue_only_includes_flagged_docs() -> None:
    good = ExtractedDocument(
        source_path="good.pdf",
        supplier=FieldValue("Good Co", 0.95),
        invoice_number=FieldValue("INV-1", 0.95),
        invoice_date=FieldValue("2026-01-01", 0.95),
        currency=FieldValue("GBP", 0.95),
        total=FieldValue(10.0, 0.95),
    )
    bad = ExtractedDocument(
        source_path="bad.pdf",
        supplier=FieldValue("Bad Co", 0.4),
        invoice_number=FieldValue("INV-2", 0.95),
        invoice_date=FieldValue("2026-01-01", 0.95),
        currency=FieldValue("GBP", 0.95),
        total=FieldValue(10.0, 0.95),
    )
    good = validate_document(good, seen_keys=set())
    bad = validate_document(bad, seen_keys=set())
    queue = build_review_queue([good, bad])
    assert len(queue) == 1
    assert queue[0].document_id == "bad"
    assert "supplier" in queue[0].low_confidence_fields


def test_apply_corrections_marks_approved() -> None:
    doc = ExtractedDocument(
        source_path="fix.pdf",
        supplier=FieldValue("Wrong", 0.3),
        invoice_number=FieldValue("INV-9", 0.9),
        currency=FieldValue("GBP", 0.9),
        total=FieldValue(1.0, 0.9),
    )
    doc = validate_document(doc, seen_keys=set())
    queue = build_review_queue([doc])
    item = apply_corrections(queue[0], {"supplier": "Correct Name Ltd"})
    assert item.status == "approved"
    assert item.document.supplier and item.document.supplier.value == "Correct Name Ltd"
    assert item.document.supplier.confidence == 1.0
    assert item.document.supplier.source == "human"
    assert item.document.needs_review is False
