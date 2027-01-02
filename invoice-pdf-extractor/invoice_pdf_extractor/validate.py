"""Validation rules and duplicate detection for extracted invoices."""

from __future__ import annotations

from datetime import date, datetime
from typing import Iterable

from .models import ExtractedDocument, money

DEFAULT_CONFIDENCE_THRESHOLD = 0.7
AMOUNT_TOLERANCE = 0.05


def _parse_iso_date(value: object) -> date | None:
    if value is None:
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def validate_document(
    doc: ExtractedDocument,
    *,
    seen_keys: set[str] | None = None,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> ExtractedDocument:
    """Run maths / date / duplicate checks and attach review reasons."""
    errors: list[str] = []
    reasons: list[str] = []

    # Line items should sum to subtotal
    if doc.line_items and doc.subtotal and doc.subtotal.value is not None:
        line_sum = round(sum(item.line_total for item in doc.line_items), 2)
        subtotal = money(doc.subtotal.value)
        if subtotal is not None and abs(line_sum - subtotal) > AMOUNT_TOLERANCE:
            msg = f"Line items sum {line_sum:.2f} != subtotal {subtotal:.2f}"
            errors.append(msg)
            reasons.append(msg)

    # Tax maths: subtotal + tax ≈ total (when all present)
    subtotal = money(doc.subtotal.value) if doc.subtotal else None
    tax = money(doc.tax_amount.value) if doc.tax_amount else None
    total = money(doc.total.value) if doc.total else None
    if subtotal is not None and tax is not None and total is not None:
        expected = round(subtotal + tax, 2)
        if abs(expected - total) > AMOUNT_TOLERANCE:
            msg = f"Subtotal + tax {expected:.2f} != total {total:.2f}"
            errors.append(msg)
            reasons.append(msg)

    # Tax rate check when rate present
    if (
        subtotal is not None
        and tax is not None
        and doc.tax_rate
        and doc.tax_rate.value is not None
    ):
        rate = float(doc.tax_rate.value)
        expected_tax = round(subtotal * rate / 100.0, 2)
        if abs(expected_tax - tax) > AMOUNT_TOLERANCE + 0.01:
            msg = f"Tax {tax:.2f} does not match {rate}% of subtotal {subtotal:.2f}"
            errors.append(msg)
            reasons.append(msg)

    # Date sanity
    inv = _parse_iso_date(doc.invoice_date.value if doc.invoice_date else None)
    due = _parse_iso_date(doc.due_date.value if doc.due_date else None)
    if inv and inv.year < 2000 or (inv and inv.year > 2100):
        msg = f"Invoice date out of sane range: {inv}"
        errors.append(msg)
        reasons.append(msg)
    if inv and due and due < inv:
        msg = f"Due date {due} is before invoice date {inv}"
        errors.append(msg)
        reasons.append(msg)

    # Required-ish fields
    for name, field in (
        ("supplier", doc.supplier),
        ("invoice_number", doc.invoice_number),
        ("invoice_date", doc.invoice_date),
        ("currency", doc.currency),
        ("total", doc.total),
    ):
        if field is None or field.value in (None, ""):
            reasons.append(f"Missing field: {name}")

    # Confidence threshold
    for name, field in doc.field_map().items():
        if field is None:
            continue
        if field.confidence < confidence_threshold:
            reasons.append(
                f"Low confidence on {name}: {field.confidence:.2f} < {confidence_threshold:.2f}"
            )

    for idx, item in enumerate(doc.line_items):
        if item.confidence < confidence_threshold:
            reasons.append(f"Low confidence on line_items[{idx}]")

    # Duplicate detection: supplier + invoice number
    if seen_keys is not None and doc.supplier and doc.invoice_number:
        key = f"{str(doc.supplier.value).strip().lower()}|{str(doc.invoice_number.value).strip().lower()}"
        if key in seen_keys:
            msg = f"Duplicate invoice detected: {doc.invoice_number.value} from {doc.supplier.value}"
            errors.append(msg)
            reasons.append(msg)
        else:
            seen_keys.add(key)

    # Deduplicate reasons while preserving order
    seen: set[str] = set()
    unique_reasons: list[str] = []
    for reason in reasons:
        if reason not in seen:
            seen.add(reason)
            unique_reasons.append(reason)

    doc.validation_errors = errors
    doc.review_reasons = unique_reasons
    doc.needs_review = bool(unique_reasons)
    return doc


def collect_seen_keys(documents: Iterable[ExtractedDocument]) -> set[str]:
    keys: set[str] = set()
    for doc in documents:
        if doc.supplier and doc.invoice_number:
            key = (
                f"{str(doc.supplier.value).strip().lower()}|"
                f"{str(doc.invoice_number.value).strip().lower()}"
            )
            keys.add(key)
    return keys
