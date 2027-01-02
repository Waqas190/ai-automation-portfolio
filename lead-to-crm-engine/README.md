# Lead-to-CRM & Follow-Up Engine

I built this to solve a problem I see often with small UK, Singapore and Australia service businesses and marketing agencies: enquiries arrive from a website form, email, WhatsApp and Facebook/Instagram lead ads, then sit in different inboxes until the hot ones have gone cold.

This project is a working engine for an invented example company, **Cedar & Key Home Services** (home maintenance, plumbing, electrical, cleaning and light renovation enquiries). The demo uses invented example data. It is not a case study and it does not describe a real client.

## Business problem

When a lead comes in at 8am and nobody replies until the afternoon, the customer has usually already booked someone else. Teams need one clean path: normalise the contact details, drop duplicates, score urgency, assign an owner, draft the first reply, schedule day 0 / day 2 / day 5 follow-ups, and push the row into Google Sheets and HubSpot without double-writing when a webhook retries.

## What it does

| Stage | Behaviour |
| --- | --- |
| Ingest | Website forms, email, WhatsApp-style messages, Meta lead ads (flat or `field_data`) |
| Normalise | Lower-case email; phones to E.164 for UK (+44), Singapore (+65), Australia (+61) |
| Deduplicate | Same email or phone across channels keeps the first row |
| Score | Hot / warm / cold from completeness, region, source and intent keywords |
| Route | Assigns Priya (SG), James (UK trades), Mia (AU) or Alex (general) |
| Draft | Short first reply naming Cedar & Key, the owner and the interest |
| Schedule | Day 0 / 2 / 5 dates plus overdue alerts against an as-of date |
| Push | Google Sheets + HubSpot adapters (dry-run by default; live via env vars) |
| Safety | Idempotency store, dead-letter queue, and Slack/email-style error alerts |
| Orchestrate | Importable n8n workflow: webhook → validate → dedupe → score → Sheets/HubSpot → alerts → error path |

## Architecture

```mermaid
flowchart LR
  web[Website form] --> eng[Python engine]
  email[Email] --> eng
  wa[WhatsApp] --> eng
  meta[Meta lead ads] --> eng
  eng --> norm[Normalise UK/SG/AU]
  norm --> dedupe[Deduplicate]
  dedupe --> score[Score and route]
  score --> draft[Draft reply + day 0/2/5]
  draft --> sheets[Google Sheets adapter]
  draft --> hs[HubSpot adapter]
  sheets --> dlq[Dead-letter + alerts]
  hs --> dlq
  hook[n8n webhook] --> n8n[n8n workflow JSON]
  n8n --> sheets
  n8n --> hs
```

- `engine/` — core pipeline (stdlib). Adapters speak real Sheets/HubSpot APIs when `LEAD_CRM_DRY_RUN=0`.
- `sample_data/` — invented Cedar & Key enquiries across four channels.
- `n8n/workflow.json` — importable workflow with credentials referenced by name and `YOUR_*` placeholders.
- `demo/` — static browser UI (also published under GitHub Pages).
- `tests/` — unit, adapter, n8n schema, browser-logic and end-to-end coverage.

## Setup guide (first try)

### 1. Local run

```bash
cd lead-to-crm-engine
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python run.py --outdir output --as-of 2026-06-20
```

You should see a short summary and two files under `output/`: `leads.csv` and `summary.json`. Dry-run mode is the default — no Google or HubSpot calls are made.

### 2. Run the tests

```bash
cd lead-to-crm-engine
source .venv/bin/activate
pytest
```

All tests must pass. They never need API keys.

### 3. Open the browser demo (no backend)

```bash
cd lead-to-crm-engine/demo
python -m http.server 8766
```

Open http://127.0.0.1:8766/ — add a lead in the form, paste CSV/JSON, and export the scored sheet. Works on a phone-sized viewport.

Live demo after merge:  
https://waqas190.github.io/ai-automation-portfolio/demos/lead-to-crm-engine/

### 4. Import the n8n workflow

1. Open n8n → **Workflows** → **Import from File** → choose `n8n/workflow.json`.
2. Leave every `YOUR_*` placeholder until you are ready to connect real accounts.
3. Create credentials in n8n named to match the workflow references:
   - **Google Sheets account**
   - **HubSpot App Token**
   - **Slack account**
   - **Gmail account**
4. Replace placeholders:
   - `YOUR_SPREADSHEET_ID` / `YOUR_SHEET_NAME` (usually `Leads`)
   - `YOUR_SLACK_CHANNEL_ID`
   - credential ids (`YOUR_SHEETS_CREDENTIAL_ID`, `YOUR_HUBSPOT_CREDENTIAL_ID`, `YOUR_GMAIL_CREDENTIAL_ID`, `YOUR_SLACK_CREDENTIAL_ID`)
5. Sheet header row:

```text
received_at,lead_id,full_name,email,phone,region,interest,source,score,priority,assigned_owner_name,followup_day0,followup_day2,followup_day5,draft_reply,status
```

6. Activate the workflow. Copy the production webhook URL from **Lead Webhook**.
7. Dry-run with the sample payload:

```bash
curl -s -X POST "$WEBHOOK_URL" \
  -H "Content-Type: application/json" \
  -d @n8n/sample-lead.json
```

### 5. Connect Google Sheets and HubSpot for the Python engine (optional live mode)

Copy `.env.example` and fill in values only on your machine — never commit secrets.

```bash
cp .env.example .env
# Edit .env — set LEAD_CRM_DRY_RUN=0 only when credentials are ready
export $(grep -v '^#' .env | xargs)
python run.py --live --outdir output --as-of 2026-06-20
```

Required for live Sheets: `GOOGLE_SERVICE_ACCOUNT_JSON` or `GOOGLE_APPLICATION_CREDENTIALS`, plus `GOOGLE_SHEETS_SPREADSHEET_ID`.  
Required for live HubSpot: `HUBSPOT_ACCESS_TOKEN` (private app with contacts write).  
Optional alerts: `SLACK_WEBHOOK_URL`.  
Live Sheets JWT signing also needs `pip install cryptography`.

### 6. Going live checklist

- [ ] Webhook URL is HTTPS and only shared with trusted form / Meta / WhatsApp bridges
- [ ] Sheet + HubSpot credentials are in n8n (or env vars for the Python runner), not in the JSON
- [ ] Idempotency file / sheet email lookup is working so retries do not double-create contacts
- [ ] Dead-letter / Slack error path has been tested by temporarily breaking a credential
- [ ] First replies are reviewed by a human before you auto-send them to customers

## What you get as a client

- One pipeline that turns four messy channels into a prioritised lead sheet
- Owners, draft replies and a day 0 / 2 / 5 follow-up cadence with overdue flags
- Ready-to-import n8n orchestration plus a Python engine you can run on a laptop or a small server
- Safe defaults: dry-run adapters, idempotent pushes, dead-letter queue for failed CRM writes
- A static demo page you can show stakeholders without handing out API keys

## Limits

- Dry-run is the default; live Sheets/HubSpot need your own credentials and (for Sheets JWT) `cryptography`
- Draft replies are template-based, not a fine-tuned LLM
- WhatsApp / Meta ingestion here is file- or webhook-shaped — wiring Meta’s full OAuth app is out of scope
- The browser demo does not call Sheets or HubSpot; it runs the scoring logic locally
- Overdue alerts compare against an as-of date you pass in; they do not send calendar invites

## 90-second video walkthrough script

1. **(0–15s)** “Small home-services teams lose leads when forms, email, WhatsApp and Meta ads land in different places. I built a Lead-to-CRM engine for an invented example company, Cedar & Key.”
2. **(15–35s)** Show the browser demo: paste a UK mobile, run the pipeline, point at E.164 normalisation, score, owner and day 0/2/5 dates.
3. **(35–55s)** Open `output/leads.csv` from `python run.py`, then flash the Mermaid diagram — adapters stay in dry-run unless you opt into live credentials.
4. **(55–75s)** Import `n8n/workflow.json`, show the webhook → validate → dedupe → Sheets/HubSpot → Slack path and the error branch.
5. **(75–90s)** Close on idempotency + dead-letter: “Retries are safe, failures are visible, and the demo data is invented.”

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
