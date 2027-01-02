"""Shared data models for extraction, validation and review."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class FieldValue:
    """A single extracted field with a confidence score in [0, 1]."""

    value: Any
    confidence: float
    source: str = "regex"

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "confidence": round(float(self.confidence), 4),
            "source": self.source,
        }


@dataclass
class LineItem:
    description: str
    quantity: float
    unit_amount: float
    line_total: float
    confidence: float = 0.8

    def to_dict(self) -> dict[str, Any]:
        return {
            "description": self.description,
            "quantity": self.quantity,
            "unit_amount": self.unit_amount,
            "line_total": self.line_total,
            "confidence": round(float(self.confidence), 4),
        }


@dataclass
class ExtractedDocument:
    """Structured invoice / quote extracted from a PDF."""

    source_path: str
    doc_type: str = "invoice"  # invoice | quote
    supplier: FieldValue | None = None
    invoice_number: FieldValue | None = None
    invoice_date: FieldValue | None = None
    due_date: FieldValue | None = None
    currency: FieldValue | None = None
    line_items: list[LineItem] = field(default_factory=list)
    subtotal: FieldValue | None = None
    tax_label: FieldValue | None = None  # VAT / GST / Tax
    tax_amount: FieldValue | None = None
    tax_rate: FieldValue | None = None
    total: FieldValue | None = None
    validation_errors: list[str] = field(default_factory=list)
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)
    raw_text: str = ""

    def field_map(self) -> dict[str, FieldValue | None]:
        return {
            "supplier": self.supplier,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "due_date": self.due_date,
            "currency": self.currency,
            "subtotal": self.subtotal,
            "tax_label": self.tax_label,
            "tax_amount": self.tax_amount,
            "tax_rate": self.tax_rate,
            "total": self.total,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_path": self.source_path,
            "doc_type": self.doc_type,
            "supplier": self.supplier.to_dict() if self.supplier else None,
            "invoice_number": self.invoice_number.to_dict() if self.invoice_number else None,
            "invoice_date": self.invoice_date.to_dict() if self.invoice_date else None,
            "due_date": self.due_date.to_dict() if self.due_date else None,
            "currency": self.currency.to_dict() if self.currency else None,
            "line_items": [item.to_dict() for item in self.line_items],
            "subtotal": self.subtotal.to_dict() if self.subtotal else None,
            "tax_label": self.tax_label.to_dict() if self.tax_label else None,
            "tax_amount": self.tax_amount.to_dict() if self.tax_amount else None,
            "tax_rate": self.tax_rate.to_dict() if self.tax_rate else None,
            "total": self.total.to_dict() if self.total else None,
            "validation_errors": list(self.validation_errors),
            "needs_review": self.needs_review,
            "review_reasons": list(self.review_reasons),
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> ExtractedDocument:
        def fv(obj: Any) -> FieldValue | None:
            if obj is None:
                return None
            return FieldValue(
                value=obj.get("value"),
                confidence=float(obj.get("confidence", 0.0)),
                source=str(obj.get("source", "regex")),
            )

        lines = [
            LineItem(
                description=str(item.get("description", "")),
                quantity=float(item.get("quantity", 0)),
                unit_amount=float(item.get("unit_amount", 0)),
                line_total=float(item.get("line_total", 0)),
                confidence=float(item.get("confidence", 0.8)),
            )
            for item in data.get("line_items", [])
        ]
        return ExtractedDocument(
            source_path=str(data.get("source_path", "")),
            doc_type=str(data.get("doc_type", "invoice")),
            supplier=fv(data.get("supplier")),
            invoice_number=fv(data.get("invoice_number")),
            invoice_date=fv(data.get("invoice_date")),
            due_date=fv(data.get("due_date")),
            currency=fv(data.get("currency")),
            line_items=lines,
            subtotal=fv(data.get("subtotal")),
            tax_label=fv(data.get("tax_label")),
            tax_amount=fv(data.get("tax_amount")),
            tax_rate=fv(data.get("tax_rate")),
            total=fv(data.get("total")),
            validation_errors=list(data.get("validation_errors", [])),
            needs_review=bool(data.get("needs_review", False)),
            review_reasons=list(data.get("review_reasons", [])),
            raw_text=str(data.get("raw_text", "")),
        )


@dataclass
class ReviewItem:
    """A document (or field) waiting for human approval."""

    document_id: str
    document: ExtractedDocument
    low_confidence_fields: list[str] = field(default_factory=list)
    validation_errors: list[str] = field(default_factory=list)
    status: str = "pending"  # pending | approved | corrected

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "document": self.document.to_dict(),
            "low_confidence_fields": list(self.low_confidence_fields),
            "validation_errors": list(self.validation_errors),
            "status": self.status,
        }


def money(value: Any) -> float | None:
    """Parse a money-like value into float, or None."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    cleaned = (
        text.replace("A$", "")
        .replace("S$", "")
        .replace("US$", "")
        .replace("£", "")
        .replace("$", "")
        .replace("AUD", "")
        .replace("GBP", "")
        .replace("SGD", "")
        .replace("USD", "")
        .replace(",", "")
        .strip()
    )
    try:
        return float(cleaned)
    except ValueError:
        return None


def as_plain_dict(obj: Any) -> Any:
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if hasattr(obj, "__dataclass_fields__"):
        return asdict(obj)
    return obj
