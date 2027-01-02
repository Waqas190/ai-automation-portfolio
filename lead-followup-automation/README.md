# Lead follow-up automation

A portfolio demo that turns messy multi-channel enquiries into a prioritised follow-up sheet for a fictional Dubai estate agency, **Palm Grove Properties**. It is built for Waqas Nasir, a freelance AI-automation developer. Every name, email, and phone number is invented sample data. This is not a case study, and it does not describe a real client’s results.

## Business problem

Small agencies lose leads when website forms, WhatsApp chats, and Instagram DMs sit in different inboxes. Staff need one clean list: who to call first, what to say, and when the next nudge is due.

## What it does

| Stage | Behaviour |
| --- | --- |
| Ingest | Reads website form JSON, WhatsApp-style JSON, and Instagram DM CSV |
| Normalise | Trims fields, lower-cases email, normalises UAE phone numbers |
| Deduplicate | Same email or phone across channels keeps the first row |
| Score | Hot / warm / cold from contact completeness and intent keywords |
| Assign | Routes rentals to Omar, sales/buyers to Sara, otherwise round-robin |
| Draft | Writes a short first reply naming the agent and the interest |
| Schedule | Day 0 / day 2 / day 5 dates plus overdue alerts against an as-of date |
| Export | Writes `output/leads.csv` and `output/summary.json` |

## Architecture

```mermaid
flowchart LR
  web[website_forms.json] --> load[Load & normalise]
  wa[whatsapp_messages.json] --> load
  ig[instagram_dms.csv] --> load
  load --> dedupe[Deduplicate]
  dedupe --> score[Score & assign]
  score --> draft[Draft reply + schedule]
  draft --> csv[leads.csv]
  draft --> summary[summary.json]
```

- `lead_followup.py` — core pipeline and CLI (stdlib only)
- `sample_data/` — fictional Palm Grove Properties enquiries
- `demo/` — static browser UI (also published under GitHub Pages)
- `tests/` — pytest coverage for normalisation, dedupe, scoring, schedule, export

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python lead_followup.py --outdir output --as-of 2026-03-15
```

Open the browser demo (no backend):

```bash
cd demo
python -m http.server 8765
# → http://127.0.0.1:8765/
```

Live demo on GitHub Pages (after merge):  
https://waqas190.github.io/ai-automation-portfolio/demos/lead-followup-automation/

## Sample data

| File | Contents |
| --- | --- |
| `sample_data/website_forms.json` | Three website enquiries |
| `sample_data/whatsapp_messages.json` | Three WhatsApp-style messages (includes a duplicate of a website lead) |
| `sample_data/instagram_dms.csv` | Three Instagram DMs (includes another cross-channel duplicate) |

## Tests

```bash
pytest
```

Coverage includes UAE phone normalisation, cross-channel email dedupe, hot/cold scoring, rental vs sales agent routing, follow-up overdue alerts, CSV/JSON export, and sparse-input edge cases. No network calls and no API keys.

## What this demo does not do

- It does not send email, WhatsApp, or Instagram messages.
- It does not connect to a live CRM.
- It does not claim conversion rates or client outcomes.

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
