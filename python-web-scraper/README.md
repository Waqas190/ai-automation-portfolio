# Python web scraper & clean-up pipeline

A small offline pipeline that extracts structured product/listing records from HTML, deduplicates and normalises prices and fields, then exports clean CSV, Excel (`.xlsx`), and a JSON summary. It is a portfolio demo for Waqas Nasir, a freelance AI-automation developer. The catalogue in `sample_catalog.html` is fictional. This is not a case study, and it does not describe a real client's results.

Anyone can run it with **zero network calls**. The scraper only reads a local HTML file.

## What it does

| Stage | Behaviour |
| --- | --- |
| Parse | BeautifulSoup walks each `.product` / listing card |
| Clean | Trims whitespace, normalises currency to EUR floats, lower-cases SKUs |
| Deduplicate | Same SKU (or same name+price when SKU is missing) keeps the first row |
| Export | Writes `output/output.csv`, `output/output.xlsx`, and `output/summary.json` |

## Architecture

```mermaid
flowchart LR
  html[sample_catalog.html] --> parse[BeautifulSoup parse]
  parse --> clean[Normalise fields and prices]
  clean --> dedupe[Deduplicate by SKU]
  dedupe --> csv[output.csv]
  dedupe --> xlsx[output.xlsx]
  dedupe --> summary[summary.json]
```

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python scraper.py --input sample_catalog.html --outdir output
```

Flags:

| Flag | Default | Meaning |
| --- | --- | --- |
| `--input` | `sample_catalog.html` | Local HTML path |
| `--outdir` | `output` | Folder for CSV, XLSX, and summary JSON |

Committed `output/` files are the result of running against `sample_catalog.html`, so a client can open them without installing anything.

## Output columns

```text
sku,name,category,price_eur,currency,availability,material,description,source_url
```

`summary.json` includes total rows parsed, rows kept after dedupe, rows dropped as duplicates, category counts, and price min/max/average.

## Tests

```bash
pytest
```

The suite covers parsing the sample page, price cleaning, deduplication, CSV/XLSX/JSON generation, and edge cases (missing price, duplicate SKUs, empty catalogue).

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
