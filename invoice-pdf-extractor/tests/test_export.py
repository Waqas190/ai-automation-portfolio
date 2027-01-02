from __future__ import annotations

import csv
from io import StringIO

from invoice_pdf_extractor.export import (
    QUICKBOOKS_BILL_COLUMNS,
    XERO_BILL_COLUMNS,
    export_generic_csv,
    export_quickbooks_bills_csv,
    export_xero_bills_csv,
)
from invoice_pdf_extractor.models import ExtractedDocument, FieldValue, LineItem


def _sample() -> ExtractedDocument:
    return ExtractedDocument(
        source_path="harbour.pdf",
        doc_type="invoice",
        supplier=FieldValue("Harbour Stationery Ltd", 0.9),
        invoice_number=FieldValue("INV-24001", 0.9),
        invoice_date=FieldValue("2026-01-08", 0.9),
        due_date=FieldValue("2026-02-07", 0.9),
        currency=FieldValue("GBP", 0.9),
        line_items=[
            LineItem("A4 copy paper (box)", 10, 4.5, 45.0),
            LineItem("Blue rollerball pens (pack)", 5, 3.2, 16.0),
        ],
        subtotal=FieldValue(61.0, 0.9),
        tax_label=FieldValue("VAT", 0.9),
        tax_amount=FieldValue(12.2, 0.9),
        tax_rate=FieldValue(20.0, 0.9),
        total=FieldValue(73.2, 0.9),
    )


def test_xero_columns_match_published_template() -> None:
    content = export_xero_bills_csv([_sample()])
    reader = csv.reader(StringIO(content))
    header = next(reader)
    assert header == XERO_BILL_COLUMNS
    rows = list(reader)
    assert len(rows) == 2
    assert rows[0][XERO_BILL_COLUMNS.index("ContactName")] == "Harbour Stationery Ltd"
    assert rows[0][XERO_BILL_COLUMNS.index("InvoiceNumber")] == "INV-24001"
    assert rows[0][XERO_BILL_COLUMNS.index("InvoiceDate")] == "08/01/2026"
    assert rows[0][XERO_BILL_COLUMNS.index("Currency")] == "GBP"
    assert rows[0][XERO_BILL_COLUMNS.index("AccountCode")]


def test_quickbooks_columns_match_published_layout() -> None:
    content = export_quickbooks_bills_csv([_sample()])
    reader = csv.reader(StringIO(content))
    header = next(reader)
    assert header == QUICKBOOKS_BILL_COLUMNS
    rows = list(reader)
    assert len(rows) == 2
    assert rows[0][QUICKBOOKS_BILL_COLUMNS.index("Bill No.")] == "INV-24001"
    assert rows[0][QUICKBOOKS_BILL_COLUMNS.index("Supplier")] == "Harbour Stationery Ltd"
    assert rows[0][QUICKBOOKS_BILL_COLUMNS.index("Line Tax Code")]


def test_generic_csv_includes_review_flag() -> None:
    doc = _sample()
    doc.needs_review = True
    content = export_generic_csv([doc])
    assert "needs_review" in content.splitlines()[0]
    assert "True" in content or "true" in content.lower()
