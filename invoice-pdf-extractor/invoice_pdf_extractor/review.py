"""Human review queue for low-confidence or failed validations."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable
import json

from .models import ExtractedDocument, ReviewItem
from .validate import DEFAULT_CONFIDENCE_THRESHOLD


def build_review_queue(
    documents: Iterable[ExtractedDocument],
    *,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> list[ReviewItem]:
    """Return review items for documents that need human attention."""
    queue: list[ReviewItem] = []
    for index, doc in enumerate(documents):
        low_fields: list[str] = []
        for name, field in doc.field_map().items():
            if field is None:
                low_fields.append(name)
            elif field.confidence < confidence_threshold:
                low_fields.append(name)
        for idx, item in enumerate(doc.line_items):
            if item.confidence < confidence_threshold:
                low_fields.append(f"line_items[{idx}]")

        # Queue only documents already flagged by validation / confidence rules.
        if not doc.needs_review:
            continue

        doc_id = Path(doc.source_path).stem if doc.source_path else f"doc-{index + 1:03d}"
        queue.append(
            ReviewItem(
                document_id=doc_id,
                document=doc,
                low_confidence_fields=low_fields,
                validation_errors=list(doc.validation_errors),
                status="pending",
            )
        )
    return queue


def apply_corrections(
    item: ReviewItem,
    corrections: dict,
    *,
    mark_approved: bool = True,
) -> ReviewItem:
    """Apply human corrections to fields on a review item."""
    doc = item.document
    mapping = {
        "supplier": "supplier",
        "invoice_number": "invoice_number",
        "invoice_date": "invoice_date",
        "due_date": "due_date",
        "currency": "currency",
        "subtotal": "subtotal",
        "tax_label": "tax_label",
        "tax_amount": "tax_amount",
        "tax_rate": "tax_rate",
        "total": "total",
        "doc_type": "doc_type",
    }
    for key, attr in mapping.items():
        if key not in corrections:
            continue
        if attr == "doc_type":
            doc.doc_type = str(corrections[key])
            continue
        field = getattr(doc, attr)
        value = corrections[key]
        if field is None:
            from .models import FieldValue

            setattr(doc, attr, FieldValue(value=value, confidence=1.0, source="human"))
        else:
            field.value = value
            field.confidence = 1.0
            field.source = "human"

    if "line_items" in corrections and isinstance(corrections["line_items"], list):
        from .models import LineItem

        rebuilt = []
        for raw in corrections["line_items"]:
            rebuilt.append(
                LineItem(
                    description=str(raw.get("description", "")),
                    quantity=float(raw.get("quantity", 0)),
                    unit_amount=float(raw.get("unit_amount", 0)),
                    line_total=float(raw.get("line_total", 0)),
                    confidence=1.0,
                )
            )
        doc.line_items = rebuilt

    doc.validation_errors = []
    doc.review_reasons = []
    doc.needs_review = False
    item.low_confidence_fields = []
    item.validation_errors = []
    item.status = "approved" if mark_approved else "corrected"
    item.document = doc
    return item


def save_review_queue(queue: list[ReviewItem], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [item.to_dict() for item in queue]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_review_queue(path: str | Path) -> list[ReviewItem]:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    items: list[ReviewItem] = []
    for raw in data:
        items.append(
            ReviewItem(
                document_id=str(raw["document_id"]),
                document=ExtractedDocument.from_dict(raw["document"]),
                low_confidence_fields=list(raw.get("low_confidence_fields", [])),
                validation_errors=list(raw.get("validation_errors", [])),
                status=str(raw.get("status", "pending")),
            )
        )
    return items
