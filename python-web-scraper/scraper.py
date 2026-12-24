#!/usr/bin/env python3
"""Offline HTML catalogue scraper: parse, clean, dedupe, export CSV/XLSX/JSON."""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from bs4 import BeautifulSoup
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "sample_catalog.html"
DEFAULT_OUTDIR = ROOT / "output"

COLUMNS = [
    "sku",
    "name",
    "category",
    "price_eur",
    "currency",
    "availability",
    "material",
    "description",
    "source_url",
]

PRICE_RE = re.compile(
    r"(?:€|eur)?\s*([0-9]+(?:[.,][0-9]{1,2})?)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    category: str
    price_eur: float | None
    currency: str
    availability: str
    material: str
    description: str
    source_url: str

    @property
    def dedupe_key(self) -> str:
        if self.sku:
            return f"sku:{self.sku.lower()}"
        price = "" if self.price_eur is None else f"{self.price_eur:.2f}"
        return f"name:{self.name.lower()}|price:{price}"


def text_or_empty(node) -> str:
    if node is None:
        return ""
    return " ".join(node.get_text(" ", strip=True).split())


def parse_price(raw: str) -> float | None:
    """Normalise € / EUR / comma-decimal strings into a float euro amount."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    match = PRICE_RE.search(cleaned.replace(" ", ""))
    if not match:
        # Try again allowing spaces between currency and digits.
        match = PRICE_RE.search(cleaned)
    if not match:
        return None
    number = match.group(1).replace(",", ".")
    try:
        return round(float(number), 2)
    except ValueError:
        return None


def parse_products(html: str) -> list[Product]:
    soup = BeautifulSoup(html, "html.parser")
    products: list[Product] = []
    for card in soup.select("article.product, .product, .listing"):
        name = text_or_empty(card.select_one(".name, h2, h3"))
        if not name:
            continue
        sku = (card.get("data-sku") or text_or_empty(card.select_one(".sku"))).strip()
        category = (card.get("data-category") or text_or_empty(card.select_one(".category"))).strip()
        price_raw = text_or_empty(card.select_one(".price"))
        link = card.select_one("a.detail-link, a[href]")
        href = (link.get("href") if link else "") or ""
        products.append(
            Product(
                sku=sku.upper() if sku else "",
                name=name,
                category=category or "Uncategorised",
                price_eur=parse_price(price_raw),
                currency="EUR",
                availability=text_or_empty(card.select_one(".availability")) or "Unknown",
                material=text_or_empty(card.select_one(".material")),
                description=text_or_empty(card.select_one(".description")),
                source_url=href,
            )
        )
    return products


def deduplicate(products: Iterable[Product]) -> tuple[list[Product], int]:
    kept: list[Product] = []
    seen: set[str] = set()
    dropped = 0
    for product in products:
        key = product.dedupe_key
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        kept.append(product)
    return kept, dropped


def build_summary(parsed_count: int, products: list[Product], dropped: int) -> dict:
    prices = [p.price_eur for p in products if p.price_eur is not None]
    categories: dict[str, int] = {}
    for product in products:
        categories[product.category] = categories.get(product.category, 0) + 1
    return {
        "parsed_count": parsed_count,
        "kept_count": len(products),
        "duplicate_dropped": dropped,
        "categories": dict(sorted(categories.items())),
        "price_eur": {
            "min": min(prices) if prices else None,
            "max": max(prices) if prices else None,
            "average": round(sum(prices) / len(prices), 2) if prices else None,
            "priced_count": len(prices),
            "missing_price_count": sum(1 for p in products if p.price_eur is None),
        },
        "skus": [p.sku for p in products if p.sku],
    }


def write_csv(path: Path, products: list[Product]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for product in products:
            row = asdict(product)
            writer.writerow(row)


def write_xlsx(path: Path, products: list[Product]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Products"
    sheet.append(COLUMNS)
    for product in products:
        row = asdict(product)
        sheet.append([row[col] for col in COLUMNS])
    workbook.save(path)


def write_summary(path: Path, summary: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(input_path: Path, outdir: Path) -> dict:
    html = input_path.read_text(encoding="utf-8")
    parsed = parse_products(html)
    products, dropped = deduplicate(parsed)
    summary = build_summary(len(parsed), products, dropped)
    write_csv(outdir / "output.csv", products)
    write_xlsx(outdir / "output.xlsx", products)
    write_summary(outdir / "summary.json", summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scrape and clean a local HTML product catalogue.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Local HTML catalogue path")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Output directory")
    args = parser.parse_args(argv)
    summary = run(args.input, args.outdir)
    print(
        f"Wrote {summary['kept_count']} products "
        f"({summary['duplicate_dropped']} duplicates dropped) to {args.outdir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
