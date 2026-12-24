"""Tests for the offline catalogue scraper pipeline."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from scraper import (
    COLUMNS,
    Product,
    build_summary,
    deduplicate,
    parse_price,
    parse_products,
    run,
)

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "sample_catalog.html"


@pytest.fixture
def sample_html() -> str:
    return SAMPLE.read_text(encoding="utf-8")


def test_parse_price_variants() -> None:
    assert parse_price("€ 18,50") == 18.50
    assert parse_price("EUR 24.00") == 24.0
    assert parse_price("€32") == 32.0
    assert parse_price("€ 89,90") == 89.90
    assert parse_price("") is None
    assert parse_price("Price on request") is None
    assert parse_price("€6,90") == 6.90


def test_parse_sample_catalogue(sample_html: str) -> None:
    products = parse_products(sample_html)
    assert len(products) >= 12
    mugs = [p for p in products if p.sku == "HL-MUG-001"]
    assert len(mugs) == 2  # intentional duplicate in HTML
    assert mugs[0].price_eur == 18.50
    assert mugs[0].category == "Tableware"
    assert mugs[0].currency == "EUR"
    assert "catalogue.example.com" in mugs[0].source_url

    print_item = next(p for p in products if p.sku == "HL-PRINT-099")
    assert print_item.price_eur is None
    assert print_item.availability == "Enquire"

    workshop = next(p for p in products if "Wheel Class" in p.name)
    assert workshop.sku == ""
    assert workshop.price_eur == 120.0


def test_deduplicate_keeps_first_sku() -> None:
    products = [
        Product("HL-A", "Alpha", "X", 10.0, "EUR", "In stock", "", "", ""),
        Product("HL-A", "Alpha dup", "X", 10.0, "EUR", "In stock", "", "", ""),
        Product("HL-B", "Beta", "Y", 20.0, "EUR", "In stock", "", "", ""),
        Product("", "Gamma", "Z", 5.0, "EUR", "In stock", "", "", ""),
        Product("", "Gamma", "Z", 5.0, "EUR", "In stock", "", "", ""),
    ]
    kept, dropped = deduplicate(products)
    assert dropped == 2
    assert [p.sku or p.name for p in kept] == ["HL-A", "HL-B", "Gamma"]
    assert kept[0].name == "Alpha"


def test_build_summary_stats(sample_html: str) -> None:
    parsed = parse_products(sample_html)
    kept, dropped = deduplicate(parsed)
    summary = build_summary(len(parsed), kept, dropped)
    assert summary["parsed_count"] == len(parsed)
    assert summary["kept_count"] == len(kept)
    assert summary["duplicate_dropped"] == dropped
    assert dropped >= 1
    assert "Tableware" in summary["categories"]
    assert summary["price_eur"]["priced_count"] >= 1
    assert summary["price_eur"]["missing_price_count"] >= 1
    assert summary["price_eur"]["min"] <= summary["price_eur"]["max"]


def test_run_writes_csv_xlsx_json(tmp_path: Path, sample_html: str) -> None:
    html_path = tmp_path / "catalog.html"
    html_path.write_text(sample_html, encoding="utf-8")
    outdir = tmp_path / "out"
    summary = run(html_path, outdir)

    csv_path = outdir / "output.csv"
    xlsx_path = outdir / "output.xlsx"
    json_path = outdir / "summary.json"
    assert csv_path.is_file()
    assert xlsx_path.is_file()
    assert json_path.is_file()

    with csv_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert list(rows[0].keys()) == COLUMNS
    assert len(rows) == summary["kept_count"]
    skus = [row["sku"] for row in rows if row["sku"]]
    assert len(skus) == len(set(skus))

    workbook = load_workbook(xlsx_path)
    sheet = workbook.active
    header = [cell.value for cell in sheet[1]]
    assert header == COLUMNS
    assert sheet.max_row == summary["kept_count"] + 1

    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded["kept_count"] == summary["kept_count"]
    assert loaded["duplicate_dropped"] == summary["duplicate_dropped"]


def test_empty_catalogue(tmp_path: Path) -> None:
    html_path = tmp_path / "empty.html"
    html_path.write_text("<html><body><p>No products</p></body></html>", encoding="utf-8")
    summary = run(html_path, tmp_path / "out")
    assert summary["parsed_count"] == 0
    assert summary["kept_count"] == 0
    assert summary["price_eur"]["average"] is None


def test_malformed_card_skipped() -> None:
    html = """
    <html><body>
      <article class="product" data-sku="X"><p class="price">€1</p></article>
      <article class="product" data-sku="Y"><h2 class="name">Ok</h2><p class="price">€2,00</p></article>
    </body></html>
    """
    products = parse_products(html)
    assert len(products) == 1
    assert products[0].sku == "Y"
    assert products[0].price_eur == 2.0


def test_committed_sample_outputs_match_pipeline() -> None:
    """Regenerated outputs in output/ should stay in sync with sample_catalog.html."""
    outdir = ROOT / "output"
    if not (outdir / "output.csv").is_file():
        pytest.skip("Committed outputs not present yet")
    summary = run(SAMPLE, outdir)
    committed = json.loads((outdir / "summary.json").read_text(encoding="utf-8"))
    assert committed["kept_count"] == summary["kept_count"]
    assert committed["duplicate_dropped"] == summary["duplicate_dropped"]
    with (outdir / "output.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == summary["kept_count"]
    assert "HL-MUG-001" in {row["sku"] for row in rows}
