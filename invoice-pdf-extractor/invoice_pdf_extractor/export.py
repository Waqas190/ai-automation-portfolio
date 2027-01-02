"""CSV exporters: generic, Xero bills import, QuickBooks Online bills import."""

from __future__ import annotations

import csv
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Iterable

from .models import ExtractedDocument, money

# Official Xero bills CSV template headings (do not rename).
# Source: Xero Central — Import bills and credit notes.
XERO_BILL_COLUMNS = [
    "ContactName",
    "EmailAddress",
    "POAddressLine1",
    "POAddressLine2",
    "POAddressLine3",
    "POAddressLine4",
    "POCity",
    "PORegion",
    "POPostalCode",
    "POCountry",
    "InvoiceNumber",
    "InvoiceDate",
    "DueDate",
    "Total",
    "InventoryItemCode",
    "Description",
    "Quantity",
    "UnitAmount",
    "AccountCode",
    "TaxType",
    "TaxAmount",
    "TrackingName1",
    "TrackingOption1",
    "TrackingName2",
    "TrackingOption2",
    "Currency",
]

# QuickBooks Online bill import columns (mapped during import).
# Source: Intuit help — Import your bills in QuickBooks Online.
QUICKBOOKS_BILL_COLUMNS = [
    "Bill No.",
    "Supplier",
    "Bill Date",
    "Due Date",
    "Memo",
    "Account",
    "Line Description",
    "Line Amount",
    "Line Tax Code",
    "Line Tax Amount",
    "Currency",
]

GENERIC_COLUMNS = [
    "source_path",
    "doc_type",
    "supplier",
    "invoice_number",
    "invoice_date",
    "due_date",
    "currency",
    "description",
    "quantity",
    "unit_amount",
    "line_total",
    "subtotal",
    "tax_label",
    "tax_amount",
    "tax_rate",
    "total",
    "needs_review",
]


def _fmt_date_dmy(value: object) -> str:
    if value is None or value == "":
        return ""
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return text


def _tax_type(doc: ExtractedDocument) -> str:
    label = (doc.tax_label.value if doc.tax_label else "") or ""
    rate = doc.tax_rate.value if doc.tax_rate else None
    currency = (doc.currency.value if doc.currency else "") or ""
    upper = str(label).upper()
    if "GST" in upper or currency == "AUD":
        if rate:
            return f"{rate:g}% GST on Expenses"
        return "GST on Expenses"
    if "GST" in upper or currency == "SGD":
        if rate:
            return f"{rate:g}% GST"
        return "SR CAAS"
    if rate:
        return f"{rate:g}% (VAT on Expenses)"
    return "20% (VAT on Expenses)"


def _qb_tax_code(doc: ExtractedDocument) -> str:
    label = (doc.tax_label.value if doc.tax_label else "") or ""
    rate = doc.tax_rate.value if doc.tax_rate else None
    currency = (doc.currency.value if doc.currency else "") or ""
    if "GST" in str(label).upper() or currency in {"AUD", "SGD"}:
        return f"GST{int(rate) if rate else ''}" if rate else "GST"
    if rate:
        return f"VAT{int(rate)}"
    return "VAT20"


def _account_code(doc: ExtractedDocument) -> str:
    # Sensible default expense codes; bookkeepers remap in the accounting package.
    currency = (doc.currency.value if doc.currency else "GBP") or "GBP"
    return {"GBP": "429", "AUD": "429", "SGD": "5100"}.get(currency, "429")


def _write_csv(path: str | Path | None, columns: list[str], rows: list[dict]) -> str:
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({col: row.get(col, "") for col in columns})
    content = buffer.getvalue()
    if path is not None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content, encoding="utf-8")
    return content


def export_generic_csv(
    documents: Iterable[ExtractedDocument],
    path: str | Path | None = None,
) -> str:
    rows: list[dict] = []
    for doc in documents:
        base = {
            "source_path": doc.source_path,
            "doc_type": doc.doc_type,
            "supplier": doc.supplier.value if doc.supplier else "",
            "invoice_number": doc.invoice_number.value if doc.invoice_number else "",
            "invoice_date": doc.invoice_date.value if doc.invoice_date else "",
            "due_date": doc.due_date.value if doc.due_date else "",
            "currency": doc.currency.value if doc.currency else "",
            "subtotal": doc.subtotal.value if doc.subtotal else "",
            "tax_label": doc.tax_label.value if doc.tax_label else "",
            "tax_amount": doc.tax_amount.value if doc.tax_amount else "",
            "tax_rate": doc.tax_rate.value if doc.tax_rate else "",
            "total": doc.total.value if doc.total else "",
            "needs_review": doc.needs_review,
        }
        if doc.line_items:
            for item in doc.line_items:
                rows.append(
                    {
                        **base,
                        "description": item.description,
                        "quantity": item.quantity,
                        "unit_amount": item.unit_amount,
                        "line_total": item.line_total,
                    }
                )
        else:
            rows.append(
                {
                    **base,
                    "description": "",
                    "quantity": "",
                    "unit_amount": "",
                    "line_total": "",
                }
            )
    return _write_csv(path, GENERIC_COLUMNS, rows)


def export_xero_bills_csv(
    documents: Iterable[ExtractedDocument],
    path: str | Path | None = None,
    *,
    default_account_code: str | None = None,
) -> str:
    """Export using Xero's published bills import column layout."""
    rows: list[dict] = []
    for doc in documents:
        contact = doc.supplier.value if doc.supplier else ""
        number = doc.invoice_number.value if doc.invoice_number else ""
        inv_date = _fmt_date_dmy(doc.invoice_date.value if doc.invoice_date else "")
        due = _fmt_date_dmy(doc.due_date.value if doc.due_date else doc.invoice_date.value if doc.invoice_date else "")
        currency = doc.currency.value if doc.currency else ""
        total = money(doc.total.value) if doc.total else ""
        tax_amount = money(doc.tax_amount.value) if doc.tax_amount else ""
        account = default_account_code or _account_code(doc)
        tax_type = _tax_type(doc)
        lines = doc.line_items or []
        if not lines:
            rows.append(
                {
                    "ContactName": contact,
                    "InvoiceNumber": number,
                    "InvoiceDate": inv_date,
                    "DueDate": due,
                    "Total": total if total != "" else "",
                    "Description": f"{doc.doc_type.title()} {number}".strip(),
                    "Quantity": 1,
                    "UnitAmount": money(doc.subtotal.value) if doc.subtotal else total,
                    "AccountCode": account,
                    "TaxType": tax_type,
                    "TaxAmount": tax_amount if tax_amount != "" else "",
                    "Currency": currency,
                }
            )
            continue
        for idx, item in enumerate(lines):
            rows.append(
                {
                    "ContactName": contact,
                    "InvoiceNumber": number,
                    "InvoiceDate": inv_date,
                    "DueDate": due,
                    "Total": total if total != "" else "",
                    "Description": item.description,
                    "Quantity": item.quantity,
                    "UnitAmount": item.unit_amount,
                    "AccountCode": account,
                    "TaxType": tax_type,
                    # Put the document tax on the first line so TaxAmount is populated.
                    "TaxAmount": tax_amount if idx == 0 and tax_amount != "" else "",
                    "Currency": currency,
                }
            )
    # Ensure every column key exists
    normalised = [{col: row.get(col, "") for col in XERO_BILL_COLUMNS} for row in rows]
    return _write_csv(path, XERO_BILL_COLUMNS, normalised)


def export_quickbooks_bills_csv(
    documents: Iterable[ExtractedDocument],
    path: str | Path | None = None,
    *,
    default_account: str = "Office Expenses",
) -> str:
    """Export using QuickBooks Online bill import columns."""
    rows: list[dict] = []
    for doc in documents:
        bill_no = doc.invoice_number.value if doc.invoice_number else ""
        supplier = doc.supplier.value if doc.supplier else ""
        bill_date = _fmt_date_dmy(doc.invoice_date.value if doc.invoice_date else "")
        due = _fmt_date_dmy(
            doc.due_date.value if doc.due_date else doc.invoice_date.value if doc.invoice_date else ""
        )
        currency = doc.currency.value if doc.currency else ""
        tax_code = _qb_tax_code(doc)
        tax_amount = money(doc.tax_amount.value) if doc.tax_amount else ""
        memo = f"{doc.doc_type.title()} import"
        lines = doc.line_items or []
        if not lines:
            rows.append(
                {
                    "Bill No.": bill_no,
                    "Supplier": supplier,
                    "Bill Date": bill_date,
                    "Due Date": due,
                    "Memo": memo,
                    "Account": default_account,
                    "Line Description": f"{doc.doc_type.title()} {bill_no}".strip(),
                    "Line Amount": money(doc.subtotal.value) if doc.subtotal else money(doc.total.value) if doc.total else "",
                    "Line Tax Code": tax_code,
                    "Line Tax Amount": tax_amount if tax_amount != "" else "",
                    "Currency": currency,
                }
            )
            continue
        for idx, item in enumerate(lines):
            line_tax = tax_amount if idx == 0 and tax_amount != "" else ""
            rows.append(
                {
                    "Bill No.": bill_no,
                    "Supplier": supplier,
                    "Bill Date": bill_date,
                    "Due Date": due,
                    "Memo": memo,
                    "Account": default_account,
                    "Line Description": item.description,
                    "Line Amount": item.unit_amount * item.quantity
                    if item.line_total is None
                    else item.line_total,
                    "Line Tax Code": tax_code,
                    "Line Tax Amount": line_tax,
                    "Currency": currency,
                }
            )
    normalised = [{col: row.get(col, "") for col in QUICKBOOKS_BILL_COLUMNS} for row in rows]
    return _write_csv(path, QUICKBOOKS_BILL_COLUMNS, normalised)
