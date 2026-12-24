# n8n lead intake workflow

An importable [n8n](https://n8n.io) workflow that turns a Facebook lead-form or website webhook into a logged CRM row, an instant confirmation, and a team notification. It is a portfolio demo for Waqas Nasir, a freelance AI-automation developer. Every name, email, and phone in the sample payload is fictional. This is not a case study, and it does not describe a real client's results.

The workflow does five things in order:

| Step | What it does |
| --- | --- |
| Receive | Accepts a Facebook Lead Ads or website form webhook |
| Normalise | Trims fields, lower-cases email, strips phone noise, drops blanks |
| Deduplicate | Skips the write when the same email already exists in the sheet |
| Confirm | Sends an email (and optional WhatsApp) acknowledgement to the lead |
| Notify | Posts to Slack and creates a callback reminder row |

Placeholders such as `YOUR_SPREADSHEET_ID` and `YOUR_SLACK_CHANNEL_ID` stay in the JSON on purpose. Swap them for real values only in your own n8n instance. The test suite fails if a secret-shaped string appears in the committed workflow.

## Architecture

```mermaid
flowchart LR
  hook[Webhook] --> norm[Normalise fields]
  norm --> dedupe{Email already in sheet?}
  dedupe -->|yes| skip[Skip write, log duplicate]
  dedupe -->|no| sheet[Append Google Sheets row]
  sheet --> mail[Send confirmation email]
  mail --> wa[Optional WhatsApp confirm]
  wa --> slack[Slack notify]
  slack --> reminder[Callback reminder row]
  norm --> err[Error workflow branch]
```

- The trigger is an n8n **Webhook** node (`POST /lead-intake`).
- A **Code** node normalises and validates the payload before any side effect.
- **Google Sheets** is used for both the duplicate lookup and the append.
- Confirmation uses **Gmail** (or SMTP) plus an optional **HTTP Request** to a WhatsApp Business API placeholder.
- **Slack** gets a short alert. A second Sheets append records a callback reminder with a due time.
- An **Error Trigger** sibling path (and `onError` continue settings on network nodes) keeps a failed Slack call from wiping the lead that already landed in the sheet.

## Sample payload

`sample-lead.json` is a fictional Facebook-style lead:

```json
{
  "leadgen_id": "lead_demo_10042",
  "created_time": "2026-03-12T09:41:00+0000",
  "field_data": [
    { "name": "full_name", "values": ["Sofia Ricci"] },
    { "name": "email", "values": ["sofia.ricci@example.com"] },
    { "name": "phone_number", "values": ["+39 333 000 0202"] },
    { "name": "company", "values": ["Harbour Light Ceramics"] },
    { "name": "interest", "values": ["Studio membership"] }
  ],
  "source": "facebook_lead_ads",
  "form_id": "form_demo_7781",
  "page_id": "page_demo_3310"
}
```

Website forms can post the same shape, or a flat JSON object with `full_name`, `email`, `phone_number`, `company`, and `interest`. The Code node accepts both.

## Import and configure

1. Open n8n. Menu → **Import from File** → choose `workflow.json`.
2. Replace every `YOUR_*` placeholder:
   - `YOUR_SPREADSHEET_ID` — Google Sheet that holds the leads tab
   - `YOUR_SHEET_NAME` — usually `Leads`
   - `YOUR_SLACK_CHANNEL_ID` — channel that should see new leads
   - `YOUR_GMAIL_CREDENTIAL_ID` / `YOUR_SHEETS_CREDENTIAL_ID` / `YOUR_SLACK_CREDENTIAL_ID` — credential ids from your n8n instance
   - `YOUR_WHATSAPP_TOKEN` and `YOUR_WHATSAPP_PHONE_ID` — only if you enable the WhatsApp branch
3. Create a sheet with this header (row 1):

```text
received_at,lead_id,full_name,email,phone,company,interest,source,status,notes
```

4. Activate the workflow. Copy the production webhook URL from the Webhook node.
5. Point the Facebook Lead Ads webhook (or your site form) at that URL. For a dry run, `POST` `sample-lead.json` with curl:

```bash
curl -s -X POST "$WEBHOOK_URL" \
  -H "Content-Type: application/json" \
  -d @sample-lead.json
```

## Tests

The committed workflow is validated offline. No n8n process and no API keys are required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

The suite checks that:

- `workflow.json` is valid JSON with the expected n8n top-level keys
- Required nodes exist (Webhook, Normalise, Sheets lookup/append, Email, Slack, Reminder, Error path)
- Connections wire the happy path and the duplicate skip path
- No real-looking secrets, tokens, or private emails leak into the JSON
- `sample-lead.json` maps through the same normalisation rules the Code node describes

## What this demo does not do

- It does not ship live Google, Slack, Gmail, or WhatsApp credentials.
- It does not claim conversion rates or client outcomes.
- The WhatsApp node is a documented HTTP placeholder. Turn it off or delete it if you only want email confirmation.

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
