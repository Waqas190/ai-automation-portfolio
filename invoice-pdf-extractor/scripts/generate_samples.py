#!/usr/bin/env python3
"""Generate invented sample invoice/quote PDFs and matching ground-truth JSON.

All suppliers, amounts and addresses are fictional. These documents exist only
so the extractor can be demonstrated and evaluated offline.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "samples" / "pdfs"
GT_DIR = ROOT / "samples" / "ground_truth"
DEMO_SAMPLES = ROOT / "demo" / "samples"
PAGES_SAMPLES = ROOT.parent / "docs" / "demos" / "invoice-pdf-extractor" / "samples"


@dataclass
class Line:
    description: str
    quantity: float
    unit_amount: float

    @property
    def line_total(self) -> float:
        return round(self.quantity * self.unit_amount, 2)


@dataclass
class SampleDoc:
    file_stem: str
    doc_type: str
    supplier: str
    invoice_number: str
    invoice_date: str  # YYYY-MM-DD
    due_date: str
    currency: str
    lines: list[Line]
    tax_label: str
    tax_rate: float
    layout: str = "classic"  # classic | compact | letterhead | messy
    # Intentional corruption for review-queue demos
    corrupt_total: float | None = None
    corrupt_tax: float | None = None
    omit_supplier_label: bool = False
    extra_note: str = ""

    def subtotal(self) -> float:
        return round(sum(line.line_total for line in self.lines), 2)

    def tax_amount(self) -> float:
        if self.corrupt_tax is not None:
            return round(self.corrupt_tax, 2)
        return round(self.subtotal() * self.tax_rate / 100.0, 2)

    def total(self) -> float:
        if self.corrupt_total is not None:
            return round(self.corrupt_total, 2)
        return round(self.subtotal() + self.tax_amount(), 2)

    def ground_truth(self) -> dict:
        # Ground truth always reflects the *printed* numbers (including intentional errors)
        return {
            "file_stem": self.file_stem,
            "doc_type": self.doc_type,
            "supplier": self.supplier,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "due_date": self.due_date,
            "currency": self.currency,
            "line_items": [
                {
                    "description": line.description,
                    "quantity": line.quantity,
                    "unit_amount": line.unit_amount,
                    "line_total": line.line_total,
                }
                for line in self.lines
            ],
            "subtotal": self.subtotal(),
            "tax_label": self.tax_label,
            "tax_amount": self.tax_amount(),
            "tax_rate": self.tax_rate,
            "total": self.total(),
            "intentionally_invalid": bool(
                self.corrupt_total is not None or self.corrupt_tax is not None
            ),
        }


def _symbol(currency: str) -> str:
    return {"GBP": "£", "AUD": "A$", "SGD": "S$", "USD": "$"}.get(currency, currency + " ")


def _fmt_money(currency: str, amount: float) -> str:
    return f"{_symbol(currency)}{amount:,.2f}"


def _fmt_date_display(iso: str, style: str) -> str:
    y, m, d = iso.split("-")
    if style == "iso":
        return iso
    if style == "dmy_dash":
        return f"{d}-{m}-{y}"
    # default UK/AU/SG style
    return f"{d}/{m}/{y}"


def draw_classic(c: canvas.Canvas, doc: SampleDoc) -> None:
    width, height = A4
    y = height - 20 * mm
    c.setFont("Helvetica-Bold", 16)
    title = "TAX INVOICE" if doc.doc_type == "invoice" else "QUOTATION"
    c.drawString(20 * mm, y, title)
    y -= 10 * mm
    c.setFont("Helvetica-Bold", 12)
    if doc.omit_supplier_label:
        c.drawString(20 * mm, y, doc.supplier)
    else:
        c.drawString(20 * mm, y, f"Supplier: {doc.supplier}")
    y -= 7 * mm
    c.setFont("Helvetica", 10)
    label = "Invoice Number" if doc.doc_type == "invoice" else "Quote Number"
    c.drawString(20 * mm, y, f"{label}: {doc.invoice_number}")
    y -= 6 * mm
    c.drawString(
        20 * mm,
        y,
        f"Invoice Date: {_fmt_date_display(doc.invoice_date, 'dmy')}    "
        f"Due Date: {_fmt_date_display(doc.due_date, 'dmy')}",
    )
    y -= 6 * mm
    c.drawString(20 * mm, y, f"Currency: {doc.currency}")
    y -= 10 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(20 * mm, y, "Description  Qty  Unit  Amount")
    y -= 5 * mm
    c.setFont("Helvetica", 10)
    for line in doc.lines:
        # Single text line so pypdf extraction stays parseable
        row = (
            f"{line.description}  {line.quantity:g}  "
            f"{_fmt_money(doc.currency, line.unit_amount)}  "
            f"{_fmt_money(doc.currency, line.line_total)}"
        )
        c.drawString(20 * mm, y, row[:100])
        y -= 6 * mm
    y -= 4 * mm
    c.drawRightString(190 * mm, y, f"Subtotal: {_fmt_money(doc.currency, doc.subtotal())}")
    y -= 6 * mm
    c.drawRightString(
        190 * mm,
        y,
        f"{doc.tax_label} ({doc.tax_rate:g}%): {_fmt_money(doc.currency, doc.tax_amount())}",
    )
    y -= 6 * mm
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(190 * mm, y, f"Total: {_fmt_money(doc.currency, doc.total())}")
    if doc.extra_note:
        y -= 12 * mm
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(20 * mm, y, doc.extra_note)


def draw_compact(c: canvas.Canvas, doc: SampleDoc) -> None:
    width, height = A4
    y = height - 18 * mm
    c.setFont("Helvetica-Bold", 14)
    c.drawString(15 * mm, y, doc.supplier)
    y -= 8 * mm
    c.setFont("Helvetica", 9)
    label = "Invoice Number" if doc.doc_type == "invoice" else "Quote Number"
    c.drawString(
        15 * mm,
        y,
        f"{label}: {doc.invoice_number}  |  {_fmt_date_display(doc.invoice_date, 'iso')}",
    )
    y -= 5 * mm
    c.drawString(15 * mm, y, f"Due Date: {_fmt_date_display(doc.due_date, 'iso')}  |  {doc.currency}")
    y -= 8 * mm
    for line in doc.lines:
        # Single-line item format the regex parser expects: desc qty unit total
        row = (
            f"{line.description}  {line.quantity:g}  "
            f"{_fmt_money(doc.currency, line.unit_amount)}  "
            f"{_fmt_money(doc.currency, line.line_total)}"
        )
        c.drawString(15 * mm, y, row[:95])
        y -= 5 * mm
    y -= 3 * mm
    c.drawString(15 * mm, y, f"Sub-total {_fmt_money(doc.currency, doc.subtotal())}")
    y -= 5 * mm
    c.drawString(
        15 * mm,
        y,
        f"{doc.tax_label} @ {doc.tax_rate:g}% {_fmt_money(doc.currency, doc.tax_amount())}",
    )
    y -= 5 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(15 * mm, y, f"Amount Due {_fmt_money(doc.currency, doc.total())}")


def draw_letterhead(c: canvas.Canvas, doc: SampleDoc) -> None:
    width, height = A4
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(width / 2, height - 20 * mm, doc.supplier)
    c.setFont("Helvetica", 9)
    c.drawCentredString(width / 2, height - 26 * mm, "Accounts Payable copy · invented sample")
    y = height - 40 * mm
    c.setFont("Helvetica-Bold", 12)
    c.drawString(25 * mm, y, "INVOICE" if doc.doc_type == "invoice" else "QUOTATION")
    y -= 8 * mm
    c.setFont("Helvetica", 10)
    c.drawString(25 * mm, y, f"From: {doc.supplier}")
    y -= 6 * mm
    c.drawString(25 * mm, y, f"Invoice No. {doc.invoice_number}")
    y -= 6 * mm
    c.drawString(
        25 * mm,
        y,
        f"Date: {_fmt_date_display(doc.invoice_date, 'dmy_dash')}   "
        f"Payment Due: {_fmt_date_display(doc.due_date, 'dmy_dash')}",
    )
    y -= 10 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(25 * mm, y, "Item  Qty  Rate  Line total")
    y -= 6 * mm
    c.setFont("Helvetica", 10)
    for line in doc.lines:
        row = (
            f"{line.description}  {line.quantity:g}  "
            f"{_fmt_money(doc.currency, line.unit_amount)}  "
            f"{_fmt_money(doc.currency, line.line_total)}"
        )
        c.drawString(25 * mm, y, row[:100])
        y -= 6 * mm
    y -= 8 * mm
    c.drawString(120 * mm, y, f"Net Amount: {_fmt_money(doc.currency, doc.subtotal())}")
    y -= 6 * mm
    c.drawString(
        120 * mm,
        y,
        f"{doc.tax_label} {doc.tax_rate:g}%: {_fmt_money(doc.currency, doc.tax_amount())}",
    )
    y -= 6 * mm
    c.setFont("Helvetica-Bold", 11)
    c.drawString(120 * mm, y, f"Grand Total: {_fmt_money(doc.currency, doc.total())}")


def draw_messy(c: canvas.Canvas, doc: SampleDoc) -> None:
    """Messier layout: mixed labels, extra noise lines, still text-based."""
    width, height = A4
    y = height - 15 * mm
    c.setFont("Helvetica", 8)
    c.drawString(12 * mm, y, "=== INTERNAL DRAFT · please check figures ===")
    y -= 7 * mm
    c.setFont("Helvetica-Bold", 11)
    c.drawString(12 * mm, y, doc.supplier.upper())
    y -= 6 * mm
    c.setFont("Helvetica", 9)
    c.drawString(12 * mm, y, f"Bill From: {doc.supplier}")
    y -= 5 * mm
    c.drawString(12 * mm, y, f"Ref INV:{doc.invoice_number} dated {_fmt_date_display(doc.invoice_date, 'dmy')}")
    y -= 5 * mm
    c.drawString(12 * mm, y, f"Due Date {_fmt_date_display(doc.due_date, 'dmy')} // ccy {doc.currency}")
    y -= 5 * mm
    c.drawString(12 * mm, y, "Thanks for your business — ignore this marketing blurb")
    y -= 8 * mm
    for line in doc.lines:
        row = (
            f"{line.description} {line.quantity:g} "
            f"{_fmt_money(doc.currency, line.unit_amount)} "
            f"{_fmt_money(doc.currency, line.line_total)}"
        )
        c.drawString(12 * mm, y, row[:100])
        y -= 5 * mm
    y -= 4 * mm
    c.drawString(12 * mm, y, f"Subtotal : {_fmt_money(doc.currency, doc.subtotal())}")
    y -= 5 * mm
    c.drawString(
        12 * mm,
        y,
        f"{doc.tax_label}({doc.tax_rate:g}%): {_fmt_money(doc.currency, doc.tax_amount())}",
    )
    y -= 5 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(12 * mm, y, f"Invoice Total {_fmt_money(doc.currency, doc.total())}")
    if doc.extra_note:
        y -= 8 * mm
        c.setFont("Helvetica", 8)
        c.drawString(12 * mm, y, doc.extra_note)


DRAWERS = {
    "classic": draw_classic,
    "compact": draw_compact,
    "letterhead": draw_letterhead,
    "messy": draw_messy,
}


def build_catalogue() -> list[SampleDoc]:
    """At least 20 invented documents across GBP / AUD / SGD with some errors."""
    docs: list[SampleDoc] = [
        SampleDoc(
            "gbp_inv_harbour_stationery",
            "invoice",
            "Harbour Stationery Ltd",
            "INV-24001",
            "2026-01-08",
            "2026-02-07",
            "GBP",
            [Line("A4 copy paper (box)", 10, 4.5), Line("Blue rollerball pens (pack)", 5, 3.2)],
            "VAT",
            20.0,
            "classic",
        ),
        SampleDoc(
            "gbp_inv_northline_cleaning",
            "invoice",
            "Northline Cleaning Co.",
            "INV-24017",
            "2026-01-15",
            "2026-01-29",
            "GBP",
            [Line("Weekly office clean", 4, 85.0), Line("Carpet shampoo (boardroom)", 1, 60.0)],
            "VAT",
            20.0,
            "letterhead",
        ),
        SampleDoc(
            "gbp_quote_brightpixel_web",
            "quote",
            "Bright Pixel Studio Ltd",
            "QT-9003",
            "2026-02-01",
            "2026-02-15",
            "GBP",
            [Line("Landing page design", 1, 650.0), Line("CMS setup", 1, 220.0)],
            "VAT",
            20.0,
            "compact",
        ),
        SampleDoc(
            "gbp_inv_kettlebridge_it",
            "invoice",
            "Kettlebridge IT Support Ltd",
            "INV-5510",
            "2026-02-10",
            "2026-03-12",
            "GBP",
            [Line("Managed desktop support", 1, 180.0), Line("Replacement SSD 1TB", 2, 75.0)],
            "VAT",
            20.0,
            "classic",
        ),
        SampleDoc(
            "gbp_inv_riverbank_print",
            "invoice",
            "Riverbank Print & Sign Ltd",
            "INV-7781",
            "2026-02-18",
            "2026-03-04",
            "GBP",
            [Line("A3 colour posters", 50, 1.25), Line("Vinyl banner 2m", 1, 48.0)],
            "VAT",
            20.0,
            "messy",
            extra_note="Reprint of damaged batch — sample only",
        ),
        SampleDoc(
            "gbp_inv_oakroom_catering",
            "invoice",
            "Oakroom Catering Ltd",
            "INV-3302",
            "2026-03-01",
            "2026-03-15",
            "GBP",
            [Line("Working lunch for 12", 12, 14.5), Line("Tea & coffee station", 1, 35.0)],
            "VAT",
            20.0,
            "letterhead",
        ),
        SampleDoc(
            "gbp_inv_bad_total_mismatch",
            "invoice",
            "Willow Accounting Supplies Ltd",
            "INV-BAD-01",
            "2026-03-05",
            "2026-04-04",
            "GBP",
            [Line("Lever arch files", 20, 2.4), Line("Divider tabs", 10, 1.1)],
            "VAT",
            20.0,
            "classic",
            corrupt_total=99.99,  # intentional maths error
            extra_note="Figures intentionally wrong for review-queue testing",
        ),
        SampleDoc(
            "aud_inv_sunharbour_office",
            "invoice",
            "Sunharbour Office Pty Ltd",
            "INV-AU-1001",
            "2026-01-12",
            "2026-02-11",
            "AUD",
            [Line("Ergonomic chair", 2, 189.0), Line("Monitor arm", 2, 79.5)],
            "GST",
            10.0,
            "classic",
        ),
        SampleDoc(
            "aud_inv_coastal_courier",
            "invoice",
            "Coastal Courier Services Pty",
            "INV-AU-1044",
            "2026-01-22",
            "2026-02-05",
            "AUD",
            [Line("Same-day parcel CBD", 8, 18.0), Line("Saturday surcharge", 2, 12.0)],
            "GST",
            10.0,
            "compact",
        ),
        SampleDoc(
            "aud_quote_redsoil_marketing",
            "quote",
            "Red Soil Marketing Pty Ltd",
            "QT-AU-220",
            "2026-02-03",
            "2026-02-17",
            "AUD",
            [Line("Social content pack (month)", 1, 900.0), Line("Ad creative set", 1, 350.0)],
            "GST",
            10.0,
            "letterhead",
        ),
        SampleDoc(
            "aud_inv_ferntree_hvac",
            "invoice",
            "Ferntree HVAC Pty Ltd",
            "INV-AU-1888",
            "2026-02-14",
            "2026-03-16",
            "AUD",
            [Line("AC filter replacement", 3, 45.0), Line("System health check", 1, 120.0)],
            "GST",
            10.0,
            "messy",
        ),
        SampleDoc(
            "aud_inv_sandstone_legal",
            "invoice",
            "Sandstone Legal Support Pty",
            "INV-AU-3010",
            "2026-02-27",
            "2026-03-27",
            "AUD",
            [Line("Document binding", 40, 2.75), Line("Courier to chambers", 5, 15.0)],
            "GST",
            10.0,
            "classic",
        ),
        SampleDoc(
            "aud_inv_bad_tax_mismatch",
            "invoice",
            "Bluegum Packaging Pty Ltd",
            "INV-AU-BAD",
            "2026-03-08",
            "2026-04-07",
            "AUD",
            [Line("Cartons (bundle)", 15, 6.0), Line("Fragile tape rolls", 10, 3.5)],
            "GST",
            10.0,
            "compact",
            corrupt_tax=2.00,  # should be 10% of subtotal
            extra_note="GST intentionally understated for validation tests",
        ),
        SampleDoc(
            "sgd_inv_marina_bay_supplies",
            "invoice",
            "Marina Bay Supplies Pte. Ltd.",
            "INV-SG-501",
            "2026-01-09",
            "2026-02-08",
            "SGD",
            [Line("Notebooks (carton)", 6, 28.0), Line("Staplers", 4, 9.5)],
            "GST",
            9.0,
            "classic",
        ),
        SampleDoc(
            "sgd_inv_orchid_facilities",
            "invoice",
            "Orchid Facilities Pte Ltd",
            "INV-SG-518",
            "2026-01-20",
            "2026-02-03",
            "SGD",
            [Line("Lobby deep clean", 1, 260.0), Line("Air-con vent wipe", 8, 18.0)],
            "GST",
            9.0,
            "letterhead",
        ),
        SampleDoc(
            "sgd_quote_lioncity_software",
            "quote",
            "Lion City Software Pte. Ltd.",
            "QT-SG-77",
            "2026-02-05",
            "2026-02-19",
            "SGD",
            [Line("Inventory sync connector", 1, 1200.0), Line("Onboarding workshop", 1, 400.0)],
            "GST",
            9.0,
            "compact",
        ),
        SampleDoc(
            "sgd_inv_harbourfront_print",
            "invoice",
            "HarbourFront Print Pte Ltd",
            "INV-SG-602",
            "2026-02-16",
            "2026-03-02",
            "SGD",
            [Line("Name cards (box)", 5, 45.0), Line("Letterheads (ream)", 3, 32.0)],
            "GST",
            9.0,
            "messy",
        ),
        SampleDoc(
            "sgd_inv_eastcoast_logistics",
            "invoice",
            "East Coast Logistics Pte Ltd",
            "INV-SG-640",
            "2026-02-28",
            "2026-03-14",
            "SGD",
            [Line("Pallet delivery Jurong", 2, 95.0), Line("Waiting time (hour)", 3, 40.0)],
            "GST",
            9.0,
            "classic",
        ),
        SampleDoc(
            "sgd_inv_marina_bay_supplies_dup",
            "invoice",
            "Marina Bay Supplies Pte. Ltd.",
            "INV-SG-501",  # same number + supplier → duplicate detection
            "2026-01-09",
            "2026-02-08",
            "SGD",
            [Line("Notebooks (carton)", 6, 28.0), Line("Staplers", 4, 9.5)],
            "GST",
            9.0,
            "classic",
            extra_note="Duplicate of INV-SG-501 for duplicate-detection tests",
        ),
        SampleDoc(
            "gbp_inv_copperfield_utilities",
            "invoice",
            "Copperfield Utilities Ltd",
            "INV-8820",
            "2026-03-10",
            "2026-04-09",
            "GBP",
            [Line("Electricity reconnection fee", 1, 75.0), Line("Meter reading visit", 1, 40.0)],
            "VAT",
            20.0,
            "compact",
        ),
        SampleDoc(
            "aud_quote_wattle_training",
            "quote",
            "Wattle Training Pty Ltd",
            "QT-AU-401",
            "2026-03-12",
            "2026-03-26",
            "AUD",
            [Line("First-aid refresher (per person)", 8, 95.0), Line("Training room hire", 1, 150.0)],
            "GST",
            10.0,
            "letterhead",
        ),
        SampleDoc(
            "sgd_inv_kampong_cafe_wholesale",
            "invoice",
            "Kampong Cafe Wholesale Pte Ltd",
            "INV-SG-710",
            "2026-03-18",
            "2026-04-01",
            "SGD",
            [Line("Arabica beans 1kg", 10, 22.0), Line("Oat milk carton", 24, 3.8)],
            "GST",
            9.0,
            "messy",
            omit_supplier_label=True,
        ),
        SampleDoc(
            "gbp_quote_fieldstone_photo",
            "quote",
            "Fieldstone Photography Ltd",
            "QT-4410",
            "2026-03-20",
            "2026-04-03",
            "GBP",
            [Line("Half-day product shoot", 1, 480.0), Line("Edited image pack", 1, 120.0)],
            "VAT",
            20.0,
            "classic",
        ),
    ]
    assert len(docs) >= 20
    return docs


def write_pdf(doc: SampleDoc, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    DRAWERS[doc.layout](c, doc)
    c.showPage()
    c.save()


def main() -> int:
    catalogue = build_catalogue()
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    GT_DIR.mkdir(parents=True, exist_ok=True)
    DEMO_SAMPLES.mkdir(parents=True, exist_ok=True)
    PAGES_SAMPLES.mkdir(parents=True, exist_ok=True)

    index = []
    for doc in catalogue:
        pdf_path = PDF_DIR / f"{doc.file_stem}.pdf"
        gt_path = GT_DIR / f"{doc.file_stem}.json"
        write_pdf(doc, pdf_path)
        gt = doc.ground_truth()
        gt_path.write_text(json.dumps(gt, indent=2), encoding="utf-8")
        index.append({"file_stem": doc.file_stem, "pdf": pdf_path.name, "currency": doc.currency})

    (PDF_DIR / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")

    # Copy a few samples into the browser demo folders
    demo_stems = [
        "gbp_inv_harbour_stationery",
        "aud_inv_sunharbour_office",
        "sgd_inv_marina_bay_supplies",
        "gbp_inv_bad_total_mismatch",
    ]
    for stem in demo_stems:
        src = PDF_DIR / f"{stem}.pdf"
        for dest_dir in (DEMO_SAMPLES, PAGES_SAMPLES):
            dest_dir.mkdir(parents=True, exist_ok=True)
            (dest_dir / src.name).write_bytes(src.read_bytes())
            gt = json.loads((GT_DIR / f"{stem}.json").read_text(encoding="utf-8"))
            (dest_dir / f"{stem}.json").write_text(json.dumps(gt, indent=2), encoding="utf-8")

    manifest = {
        "samples": [
            {
                "id": stem,
                "label": stem.replace("_", " "),
                "pdf": f"./samples/{stem}.pdf",
                "ground_truth": f"./samples/{stem}.json",
            }
            for stem in demo_stems
        ],
        "note": "Invented sample documents for demonstration only.",
    }
    for dest_dir in (DEMO_SAMPLES, PAGES_SAMPLES):
        (dest_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"Generated {len(catalogue)} PDFs in {PDF_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
