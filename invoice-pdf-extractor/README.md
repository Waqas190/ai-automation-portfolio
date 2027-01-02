# Invoice & Quote PDF Extractor with Human Review

I built this portfolio demo for small UK, Australia and Singapore businesses and bookkeepers who still retype supplier invoices and quotes into spreadsheets or Xero / QuickBooks. It reads **text-based** PDFs offline, extracts the usual fields, scores confidence per field, queues anything shaky for human review, then exports CSV in generic, Xero bills and QuickBooks Online bills layouts.

The sample PDFs and supplier names are **invented example documents** so you can run everything without real client files. This is not a case study and invents no clients, results or years of experience.

## Business problem

Supplier PDFs arrive in mixed layouts and currencies (GBP / AUD / SGD). Copying totals by hand is slow and easy to get wrong. I want a first-pass extractor that works with no API keys, is honest when it is unsure, and hands a tidy CSV to the accounting package after a human has checked the awkward rows.

## Architecture

```mermaid
flowchart LR
  pdfs[PDF folder] --> text[pypdf text extract]
  text --> regex[Regex field extract + confidence]
  regex --> llm[Optional LLM hook OFF by default]
  llm --> validate[Validate maths / dates / duplicates]
  validate -->|pass| export[CSV exports]
  validate -->|fail or low confidence| review[Human review queue]
  review -->|approve / correct| export
  export --> generic[Generic CSV]
  export --> xero[Xero bills CSV]
  export --> qb[QuickBooks bills CSV]
```

## What it extracts

Supplier, invoice/quote number, invoice date, due date, currency, line items, subtotal, VAT/GST amount and rate, and total — each with a confidence score. Validation checks:

- line items sum to subtotal
- subtotal + tax ≈ total
- tax rate maths when a rate is present
- due date not before invoice date
- duplicate supplier + invoice number in the batch

Anything below the confidence threshold (default `0.7`) or failing validation goes to `review_queue.json`.

## Setup guide (first try)

These commands assume a clean checkout of this repository and Python 3.12+.

```bash
cd invoice-pdf-extractor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/generate_samples.py
pytest
python scripts/evaluate.py --min-accuracy 0.90
python -m invoice_pdf_extractor samples/pdfs -o output --json
```

What you should see:

- `samples/pdfs/` — 23 invented invoices/quotes  
- pytest green  
- evaluation table printed (also written under `eval/`)  
- `output/export_generic.csv`, `output/export_xero_bills.csv`, `output/export_quickbooks_bills.csv`  
- `output/review_queue.json` for rows that need a human

### Run on your own folder of PDFs

```bash
python -m invoice_pdf_extractor /path/to/your/pdfs -o output
```

Only text-based PDFs are supported on the default path.

### Browser demo (no backend)

```bash
cd demo
python -m http.server 8765
# → http://127.0.0.1:8765/
```

Live demo on GitHub Pages (after merge):  
https://waqas190.github.io/ai-automation-portfolio/demos/invoice-pdf-extractor/

Upload a PDF or pick a sample. Extraction uses pdf.js in the browser. Correct fields on the review screen, approve, then download Generic / Xero / QuickBooks CSV. Works on a phone-sized viewport.

### Optional LLM enrichment (off by default)

The default path never calls a network API. To enable an OpenAI-compatible hook:

```bash
export INVOICE_EXTRACTOR_LLM=1
export OPENAI_API_KEY=sk-...          # or INVOICE_EXTRACTOR_API_KEY
# optional:
# export INVOICE_EXTRACTOR_BASE_URL=https://api.openai.com/v1
# export INVOICE_EXTRACTOR_MODEL=gpt-4o-mini
python -m invoice_pdf_extractor samples/pdfs -o output --llm
```

### Import the CSV into Xero

1. Open **Purchases → Bills → New bill → Import from CSV**.  
2. Download Xero’s template once if you want to compare headings — this project’s `export_xero_bills.csv` uses the published column names (`ContactName`, `InvoiceNumber`, `InvoiceDate`, `DueDate`, … `Currency`).  
3. Upload the file. Dates are `DD/MM/YYYY`.  
4. Choose whether unit amounts are tax exclusive or inclusive to match how you filled the file (this exporter writes tax-exclusive line amounts plus tax metadata).  
5. Bills import as drafts — approve them in Xero after a quick check.

### Import the CSV into QuickBooks Online

1. **Settings → Import data → Bills**.  
2. Upload `export_quickbooks_bills.csv`.  
3. Map columns to Bill no., Supplier, Bill Date, Due Date, Account, Line Amount, Line Tax Code (headings already match the usual import labels).  
4. Pick your date format (`D/M/YYYY` for these samples) and tax exclusive/inclusive.  
5. Ensure suppliers and expense accounts exist (or tick “add new suppliers” where offered).

## Evaluation results

I evaluate field-level accuracy against ground-truth JSON for the invented sample corpus. These numbers are strong because the samples are designed for the offline regex path — they are **not** a claim about every real-world PDF.

| Document | Accuracy | Review queued | Notes |
| --- | ---: | --- | --- |
| `aud_inv_bad_tax_mismatch` | 100.0% | yes | intentional error sample |
| `aud_inv_coastal_courier` | 100.0% | no |  |
| `aud_inv_ferntree_hvac` | 100.0% | no |  |
| `aud_inv_sandstone_legal` | 100.0% | no |  |
| `aud_inv_sunharbour_office` | 100.0% | no |  |
| `aud_quote_redsoil_marketing` | 100.0% | no |  |
| `aud_quote_wattle_training` | 100.0% | no |  |
| `gbp_inv_bad_total_mismatch` | 100.0% | yes | intentional error sample |
| `gbp_inv_copperfield_utilities` | 100.0% | no |  |
| `gbp_inv_harbour_stationery` | 100.0% | no |  |
| `gbp_inv_kettlebridge_it` | 100.0% | no |  |
| `gbp_inv_northline_cleaning` | 100.0% | no |  |
| `gbp_inv_oakroom_catering` | 100.0% | no |  |
| `gbp_inv_riverbank_print` | 100.0% | no |  |
| `gbp_quote_brightpixel_web` | 100.0% | no |  |
| `gbp_quote_fieldstone_photo` | 100.0% | no |  |
| `sgd_inv_eastcoast_logistics` | 100.0% | no |  |
| `sgd_inv_harbourfront_print` | 100.0% | no |  |
| `sgd_inv_kampong_cafe_wholesale` | 100.0% | no |  |
| `sgd_inv_marina_bay_supplies` | 100.0% | no |  |
| `sgd_inv_marina_bay_supplies_dup` | 100.0% | yes | duplicate |
| `sgd_inv_orchid_facilities` | 100.0% | no |  |
| `sgd_quote_lioncity_software` | 100.0% | no |  |

**Overall field accuracy (all samples):** 100.0%  
**Clean samples only (excludes intentional maths errors):** 100.0%

| Field | Accuracy | Correct / Total |
| --- | ---: | ---: |
| supplier | 100.0% | 23 / 23 |
| invoice_number | 100.0% | 23 / 23 |
| invoice_date | 100.0% | 23 / 23 |
| due_date | 100.0% | 23 / 23 |
| currency | 100.0% | 23 / 23 |
| subtotal | 100.0% | 23 / 23 |
| tax_label | 100.0% | 23 / 23 |
| tax_amount | 100.0% | 23 / 23 |
| tax_rate | 100.0% | 23 / 23 |
| total | 100.0% | 23 / 23 |
| doc_type | 100.0% | 23 / 23 |
| line_items | 100.0% | 46 / 46 |

CI fails if overall accuracy on this corpus drops below **90%** (`scripts/evaluate.py --min-accuracy 0.90` and `tests/test_eval.py`).

## Limits

- Scanned image-only PDFs need OCR — not included in the default offline path.  
- Unusual table layouts, multi-page line tables and handwritten notes will often land in the review queue.  
- Account codes and tax type names must still match the destination Xero / QuickBooks organisation.  
- The optional LLM hook needs your own key and is off unless you enable it.  
- Sample documents are invented; do not treat the 100% eval score as production performance on arbitrary supplier PDFs.

## 90-second video walkthrough script

1. **(0–10s)** Open the GitHub Pages demo. Say: “Offline invoice extractor for UK, Australia and Singapore bookkeepers — no API keys.”  
2. **(10–30s)** Load the Harbour Stationery sample. Point at green confidence colours and the extracted GBP totals.  
3. **(30–50s)** Load the intentional bad-total sample. Show the review panel and correct the total, then approve.  
4. **(50–75s)** Download the Xero CSV and scroll the heading row (`ContactName`, `InvoiceNumber`, …).  
5. **(75–90s)** Cut to the terminal: `pytest` and `python scripts/evaluate.py` finishing green. End on the portfolio link.

## Project layout

| Path | Role |
| --- | --- |
| `invoice_pdf_extractor/` | Core library + CLI |
| `samples/pdfs/` | Invented PDF corpus |
| `samples/ground_truth/` | JSON labels for eval |
| `scripts/generate_samples.py` | Rebuild sample PDFs |
| `scripts/evaluate.py` | Field-level accuracy report |
| `demo/` | Static browser UI (also published under `docs/demos/`) |
| `tests/` | Pytest coverage |
| `eval/` | Latest evaluation artefacts |

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
