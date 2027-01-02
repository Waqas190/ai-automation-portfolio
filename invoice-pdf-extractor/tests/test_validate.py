from __future__ import annotations

from invoice_pdf_extractor.models import ExtractedDocument, FieldValue, LineItem
from invoice_pdf_extractor.validate import validate_document


def _doc(**kwargs) -> ExtractedDocument:
    base = ExtractedDocument(
        source_path="sample.pdf",
        supplier=FieldValue("Acme Ltd", 0.9),
        invoice_number=FieldValue("INV-1", 0.9),
        invoice_date=FieldValue("2026-01-10", 0.9),
        due_date=FieldValue("2026-02-10", 0.9),
        currency=FieldValue("GBP", 0.9),
        line_items=[
            LineItem("Widget", 2, 10.0, 20.0, 0.9),
            LineItem("Bolt", 1, 5.0, 5.0, 0.9),
        ],
        subtotal=FieldValue(25.0, 0.9),
        tax_label=FieldValue("VAT", 0.9),
        tax_amount=FieldValue(5.0, 0.9),
        tax_rate=FieldValue(20.0, 0.9),
        total=FieldValue(30.0, 0.9),
    )
    for key, value in kwargs.items():
        setattr(base, key, value)
    return base


def test_valid_document_passes() -> None:
    doc = validate_document(_doc(), seen_keys=set())
    assert doc.validation_errors == []
    assert doc.needs_review is False


def test_line_sum_mismatch() -> None:
    doc = validate_document(_doc(subtotal=FieldValue(99.0, 0.9)), seen_keys=set())
    assert any("Line items sum" in err for err in doc.validation_errors)
    assert doc.needs_review


def test_tax_maths_mismatch() -> None:
    doc = validate_document(_doc(total=FieldValue(50.0, 0.9)), seen_keys=set())
    assert any("Subtotal + tax" in err for err in doc.validation_errors)


def test_due_before_invoice_date() -> None:
    doc = validate_document(
        _doc(due_date=FieldValue("2025-12-01", 0.9)),
        seen_keys=set(),
    )
    assert any("before invoice date" in err for err in doc.validation_errors)


def test_duplicate_detection() -> None:
    seen: set[str] = set()
    first = validate_document(_doc(), seen_keys=seen)
    second = validate_document(_doc(), seen_keys=seen)
    assert first.needs_review is False
    assert any("Duplicate" in err for err in second.validation_errors)


def test_low_confidence_triggers_review() -> None:
    doc = validate_document(
        _doc(supplier=FieldValue("Acme Ltd", 0.4)),
        seen_keys=set(),
        confidence_threshold=0.7,
    )
    assert doc.needs_review
    assert any("Low confidence on supplier" in reason for reason in doc.review_reasons)
