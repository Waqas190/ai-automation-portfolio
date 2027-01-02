from __future__ import annotations

from pathlib import Path

from invoice_pdf_extractor.extract import extract_from_pdf, extract_from_text
from invoice_pdf_extractor.pdf_text import extract_text_from_pdf


def test_extract_text_from_sample(sample_pdfs: Path) -> None:
    text = extract_text_from_pdf(sample_pdfs / "gbp_inv_harbour_stationery.pdf")
    assert "Harbour Stationery Ltd" in text
    assert "INV-24001" in text
    assert "Subtotal" in text


def test_extract_gbp_invoice_fields(sample_pdfs: Path) -> None:
    doc = extract_from_pdf(sample_pdfs / "gbp_inv_harbour_stationery.pdf")
    assert doc.supplier and doc.supplier.value == "Harbour Stationery Ltd"
    assert doc.invoice_number and doc.invoice_number.value == "INV-24001"
    assert doc.currency and doc.currency.value == "GBP"
    assert doc.subtotal and doc.subtotal.value == 61.0
    assert doc.tax_amount and doc.tax_amount.value == 12.2
    assert doc.total and doc.total.value == 73.2
    assert len(doc.line_items) == 2
    assert doc.invoice_number.confidence >= 0.9


def test_extract_aud_and_sgd(sample_pdfs: Path) -> None:
    aud = extract_from_pdf(sample_pdfs / "aud_inv_sunharbour_office.pdf")
    sgd = extract_from_pdf(sample_pdfs / "sgd_inv_marina_bay_supplies.pdf")
    assert aud.currency and aud.currency.value == "AUD"
    assert aud.tax_label and aud.tax_label.value == "GST"
    assert sgd.currency and sgd.currency.value == "SGD"
    assert sgd.tax_rate and sgd.tax_rate.value == 9.0


def test_extract_quote_type(sample_pdfs: Path) -> None:
    doc = extract_from_pdf(sample_pdfs / "gbp_quote_brightpixel_web.pdf")
    assert doc.doc_type == "quote"
    assert doc.invoice_number and doc.invoice_number.value.startswith("QT-")


def test_empty_text_flags_review() -> None:
    doc = extract_from_text("", source_path="blank.pdf")
    assert doc.needs_review
    assert any("scanned" in reason.lower() or "text" in reason.lower() for reason in doc.review_reasons)


def test_invoice_number_not_confused_with_word_invoice() -> None:
    text = "TAX INVOICE\nSupplier: Acme Ltd\nInvoice Number: INV-999\nTotal: £10.00"
    doc = extract_from_text(text)
    assert doc.invoice_number and doc.invoice_number.value == "INV-999"
