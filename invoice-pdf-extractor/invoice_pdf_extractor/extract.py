"""Regex / heuristic extraction of invoice and quote fields from PDF text."""

from __future__ import annotations

import re
from pathlib import Path

from .models import ExtractedDocument, FieldValue, LineItem, money
from .pdf_text import extract_text_from_pdf

CURRENCY_PATTERNS = [
    (re.compile(r"\bGBP\b|£", re.I), "GBP", 0.95),
    (re.compile(r"\bAUD\b|A\$", re.I), "AUD", 0.95),
    (re.compile(r"\bSGD\b|S\$", re.I), "SGD", 0.95),
    (re.compile(r"\bUSD\b|US\$", re.I), "USD", 0.9),
]

DATE_RE = re.compile(
    r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})\b",
    re.I,
)

INVOICE_NO_RE = re.compile(
    r"(?:Invoice\s*(?:Number|No\.?|#)|Quote\s*(?:Number|No\.?|#)|Bill\s*(?:Number|No\.?|#))"
    r"\s*[:\-#]?\s*([A-Z0-9][A-Z0-9\-/]{2,})",
    re.I,
)

SUPPLIER_LABEL_RE = re.compile(
    r"(?:From|Supplier|Vendor|Bill\s+From|Issued\s+by)\s*[:\-]\s*(.+)",
    re.I,
)

AMOUNT_TOKEN = r"[£$A]?S?\$?\s*-?\d{1,3}(?:,\d{3})*(?:\.\d{2})?"

LINE_ITEM_RE = re.compile(
    rf"^(.+?)\s+(\d+(?:\.\d+)?)\s+({AMOUNT_TOKEN})\s+({AMOUNT_TOKEN})\s*$",
    re.M,
)

TOTAL_LABELS = {
    "subtotal": re.compile(
        r"(?:Sub[\s-]?total|Net\s+Amount|Net\s+Total)\s*[:\-]?\s*(" + AMOUNT_TOKEN + ")",
        re.I,
    ),
    "tax": re.compile(
        r"(VAT|GST|Tax)\s*(?:\(?\s*([\d.]+)\s*%\s*\)?|@\s*([\d.]+)\s*%)?\s*[:\-]?\s*("
        + AMOUNT_TOKEN
        + ")",
        re.I,
    ),
    "total": re.compile(
        r"(?:Grand\s+Total|Amount\s+Due|Invoice\s+Total|Quote\s+Total|(?<![A-Za-z])Total)"
        r"\s*[:\-]?\s*(" + AMOUNT_TOKEN + ")",
        re.I,
    ),
}

TAX_RATE_RE = re.compile(
    r"(?:VAT|GST|Tax)\s*(?:@|at|\()\s*([\d.]+)\s*%|\(([\d.]+)\s*%\)",
    re.I,
)


def _normalise_date(raw: str) -> str:
    raw = raw.strip()
    months = {
        "jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06",
        "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12",
    }
    m = re.match(
        r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{2,4})",
        raw,
        re.I,
    )
    if m:
        day, mon, year = m.group(1), m.group(2).lower()[:3], m.group(3)
        if len(year) == 2:
            year = "20" + year
        return f"{int(year):04d}-{months[mon]}-{int(day):02d}"
    if re.match(r"\d{4}-\d{2}-\d{2}$", raw):
        return raw
    m = re.match(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})$", raw)
    if m:
        a, b, c = int(m.group(1)), int(m.group(2)), m.group(3)
        if len(c) == 2:
            c = "20" + c
        year = int(c)
        # Prefer DD/MM/YYYY for UK / AU / SG samples
        if a > 12:
            day, month = a, b
        elif b > 12:
            day, month = b, a
        else:
            day, month = a, b
        return f"{year:04d}-{month:02d}-{day:02d}"
    return raw


def _detect_currency(text: str) -> FieldValue | None:
    for pattern, code, conf in CURRENCY_PATTERNS:
        if pattern.search(text):
            return FieldValue(value=code, confidence=conf, source="regex")
    return None


def _detect_doc_type(text: str) -> str:
    has_quote = bool(re.search(r"\bQUOTATIONS?\b|\bQUOTE\b|\bQuote\s+Number\b|\bQT[-/]", text))
    has_invoice = bool(re.search(r"\bTAX\s+INVOICE\b|\bINVOICE\b|\bInvoice\s+Number\b|\bINV[-/]", text))
    if has_quote and not has_invoice:
        return "quote"
    if has_quote and has_invoice:
        # Prefer whichever label appears first
        q = re.search(r"\bQUOTATIONS?\b|\bQUOTE\b", text, re.I)
        i = re.search(r"\bINVOICE\b", text, re.I)
        if q and (not i or q.start() < i.start()):
            return "quote"
    return "invoice"


def _first_company_line(text: str) -> FieldValue | None:
    for line in text.splitlines():
        cleaned = line.strip()
        if not cleaned or len(cleaned) < 3:
            continue
        if re.match(
            r"^(invoice|quote|quotation|tax\s+invoice|bill\s+to|ship\s+to|page\s+\d)",
            cleaned,
            re.I,
        ):
            continue
        if DATE_RE.fullmatch(cleaned):
            continue
        if re.match(r"^[\d£$A\.\,\s%-]+$", cleaned):
            continue
        # Prefer lines that look like a trading name
        conf = 0.7
        if re.search(r"\b(Ltd|Limited|Pty|Pte|LLC|LLP|Inc|Co\.|Company)\b", cleaned, re.I):
            conf = 0.9
        return FieldValue(value=cleaned[:120], confidence=conf, source="regex")
    return None


def _extract_supplier(text: str) -> FieldValue | None:
    m = SUPPLIER_LABEL_RE.search(text)
    if m:
        name = m.group(1).strip().split("\n")[0].strip()
        if name:
            return FieldValue(value=name[:120], confidence=0.92, source="regex")
    return _first_company_line(text)


def _extract_invoice_number(text: str) -> FieldValue | None:
    m = INVOICE_NO_RE.search(text)
    if m:
        value = m.group(1).strip().upper()
        # Guard against capturing the word NUMBER itself
        if value not in {"NUMBER", "NO", "DATE", "TOTAL"}:
            return FieldValue(value=value, confidence=0.93, source="regex")
    # Fallback: INV-123 / QT-123 style (word boundary so "Invoice" does not match)
    m = re.search(r"\b((?:INV|QT|BILL)[-/]\d{2,}[A-Z0-9\-]*)\b", text, re.I)
    if m:
        return FieldValue(value=m.group(1).upper(), confidence=0.85, source="regex")
    m = re.search(r"\b((?:INV|QT)[-/][A-Z0-9][A-Z0-9\-/]{1,})\b", text, re.I)
    if m:
        return FieldValue(value=m.group(1).upper(), confidence=0.8, source="regex")
    return None


def _extract_dates(text: str) -> tuple[FieldValue | None, FieldValue | None]:
    invoice_date = None
    due_date = None
    due_m = re.search(
        r"(?:Due\s+Date|Payment\s+Due|Valid\s+Until|Expiry\s+Date)\s*[:\-]?\s*"
        + DATE_RE.pattern,
        text,
        re.I,
    )
    if due_m:
        raw = due_m.group(1)
        due_date = FieldValue(value=_normalise_date(raw), confidence=0.88, source="regex")

    inv_m = re.search(
        r"(?:Invoice\s+Date|Issue\s+Date|Date\s+Issued|Quote\s+Date|"
        r"(?<!Due\s)(?<!Expiry\s)(?<!Valid\s)Date)"
        r"\s*[:\-]?\s*" + DATE_RE.pattern,
        text,
        re.I,
    )
    if inv_m:
        raw = inv_m.group(1)
        invoice_date = FieldValue(value=_normalise_date(raw), confidence=0.9, source="regex")

    # Compact layout: "Invoice Number: X  |  YYYY-MM-DD"
    if invoice_date is None:
        pipe_m = re.search(
            r"(?:Invoice|Quote)\s+(?:Number|No\.?)\s*[:\-]?\s*[A-Z0-9\-/]+\s*\|\s*"
            + DATE_RE.pattern,
            text,
            re.I,
        )
        if pipe_m:
            invoice_date = FieldValue(
                value=_normalise_date(pipe_m.group(1)), confidence=0.85, source="regex"
            )

    # Messy layout: "dated DD/MM/YYYY"
    if invoice_date is None:
        dated_m = re.search(r"\bdated\s+" + DATE_RE.pattern, text, re.I)
        if dated_m:
            invoice_date = FieldValue(
                value=_normalise_date(dated_m.group(1)), confidence=0.8, source="regex"
            )

    if invoice_date is None:
        dates = DATE_RE.findall(text)
        # Prefer a date that is not already used as due date
        due_norm = due_date.value if due_date else None
        for raw in dates:
            norm = _normalise_date(raw)
            if due_norm and norm == due_norm:
                continue
            invoice_date = FieldValue(value=norm, confidence=0.55, source="regex")
            break
        if invoice_date is None and dates:
            invoice_date = FieldValue(
                value=_normalise_date(dates[0]), confidence=0.5, source="regex"
            )
    return invoice_date, due_date


def _extract_line_items(text: str) -> list[LineItem]:
    items: list[LineItem] = []
    for m in LINE_ITEM_RE.finditer(text):
        desc = m.group(1).strip()
        if re.match(
            r"^(description|item|qty|quantity|unit|amount|total|subtotal|vat|gst)",
            desc,
            re.I,
        ):
            continue
        qty = float(m.group(2))
        unit = money(m.group(3))
        total = money(m.group(4))
        if unit is None or total is None:
            continue
        conf = 0.85
        expected = round(qty * unit, 2)
        if abs(expected - total) > 0.05:
            conf = 0.55
        items.append(
            LineItem(
                description=desc[:200],
                quantity=qty,
                unit_amount=unit,
                line_total=total,
                confidence=conf,
            )
        )
    return items


def _extract_totals(text: str) -> dict[str, FieldValue | None]:
    result: dict[str, FieldValue | None] = {
        "subtotal": None,
        "tax_label": None,
        "tax_amount": None,
        "tax_rate": None,
        "total": None,
    }
    m = TOTAL_LABELS["subtotal"].search(text)
    if m:
        val = money(m.group(1))
        if val is not None:
            result["subtotal"] = FieldValue(value=val, confidence=0.9, source="regex")

    tax_m = TOTAL_LABELS["tax"].search(text)
    if tax_m:
        label = tax_m.group(1).strip()
        rate_from_tax = tax_m.group(2) or tax_m.group(3)
        val = money(tax_m.group(4))
        if val is not None:
            result["tax_label"] = FieldValue(
                value="GST"
                if "gst" in label.lower()
                else ("VAT" if "vat" in label.lower() else "Tax"),
                confidence=0.88,
                source="regex",
            )
            result["tax_amount"] = FieldValue(value=val, confidence=0.88, source="regex")
        if rate_from_tax is not None:
            result["tax_rate"] = FieldValue(
                value=float(rate_from_tax), confidence=0.9, source="regex"
            )

    if result["tax_rate"] is None:
        rate_m = TAX_RATE_RE.search(text)
        if rate_m:
            rate_val = rate_m.group(1) or rate_m.group(2)
            if rate_val is not None:
                result["tax_rate"] = FieldValue(
                    value=float(rate_val), confidence=0.9, source="regex"
                )

    # Prefer the last matching total to avoid catching "Total" in headers
    total_matches = list(TOTAL_LABELS["total"].finditer(text))
    if total_matches:
        val = money(total_matches[-1].group(1))
        if val is not None:
            result["total"] = FieldValue(value=val, confidence=0.92, source="regex")
    return result


def extract_from_text(text: str, source_path: str = "") -> ExtractedDocument:
    """Extract structured fields from already-read PDF text."""
    doc = ExtractedDocument(source_path=source_path, raw_text=text)
    if not text or len(text.strip()) < 20:
        doc.needs_review = True
        doc.review_reasons.append("Little or no extractable text (possible scanned PDF)")
        return doc

    doc.doc_type = _detect_doc_type(text)
    doc.supplier = _extract_supplier(text)
    doc.invoice_number = _extract_invoice_number(text)
    inv_date, due_date = _extract_dates(text)
    doc.invoice_date = inv_date
    doc.due_date = due_date
    doc.currency = _detect_currency(text)
    doc.line_items = _extract_line_items(text)
    totals = _extract_totals(text)
    doc.subtotal = totals["subtotal"]
    doc.tax_label = totals["tax_label"]
    doc.tax_amount = totals["tax_amount"]
    doc.tax_rate = totals["tax_rate"]
    doc.total = totals["total"]
    return doc


def extract_from_pdf(path: str | Path) -> ExtractedDocument:
    path = Path(path)
    text = extract_text_from_pdf(path)
    return extract_from_text(text, source_path=str(path))
