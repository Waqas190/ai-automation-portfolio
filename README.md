# Portfolio demos

Five small projects for Waqas Nasir, a freelance AI-automation developer. A potential client can read them, run them, and follow the link from a proposal. They are demos. They are not case studies, and they do not describe real clients, results, or past engagements.

Each demo runs on a laptop with no API keys and no paid accounts. Hosted-model, Google Sheets, Slack, WhatsApp, and Telegram paths are wired up and documented where relevant. They stay unused until you add credentials.

## What each demo does

**[sheets-crm-mcp](sheets-crm-mcp/README.md)** is a remote MCP server that lets Claude use a Google Sheet as a CRM. It has two tools. `search_contacts` searches by name, email, or company. `add_contact` appends a contact and rejects a duplicate email. There is no update or delete tool. Deletes are blocked on purpose, and the server says so. A CSV stand-in runs the same tools without Google.

**[docs-rag-chatbot](docs-rag-chatbot/README.md)** is a help-centre chatbot for a fictional company, Lumenfield Studio. It reads PDF, Word, text, and Markdown, and answers with the file name and the section or page. If a question is outside those documents, it says it does not know and can take an email for a person to follow up. An offline mode runs the same flow with no model API key.

**[n8n-lead-workflow](n8n-lead-workflow/README.md)** is an importable n8n workflow that receives a Facebook or website lead webhook, normalises and deduplicates fields, logs the lead to Google Sheets, sends an email/WhatsApp confirmation, and notifies Slack with a callback reminder. The committed JSON uses placeholders only; pytest checks the schema offline.

**[python-web-scraper](python-web-scraper/README.md)** is a Python pipeline that extracts product/listing records from HTML, cleans prices and fields, deduplicates rows, and exports CSV, Excel, and a JSON summary. It ships with a fictional offline catalogue so the scraper never needs the network.

**[whatsapp-ai-booking-agent](whatsapp-ai-booking-agent/README.md)** is a WhatsApp & Telegram lead and booking agent for a fictional studio. It answers FAQs, books open slots, blocks double-booking, hands complex requests to a human, and logs leads/bookings. Offline mock mode needs no API keys; a local web chat widget is included.

## Quick start

Use a separate virtualenv in each folder.

```bash
cd sheets-crm-mcp
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python run.py
```

The CRM listens on http://127.0.0.1:8000. The MCP endpoint is http://127.0.0.1:8000/mcp.

```bash
cd docs-rag-chatbot
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python run.py
```

The chatbot listens on http://127.0.0.1:8080.

```bash
cd n8n-lead-workflow
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

Import `workflow.json` into n8n when you want the live webhook path. Replace every `YOUR_*` placeholder first.

```bash
cd python-web-scraper
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python scraper.py --input sample_catalog.html --outdir output
```

```bash
cd whatsapp-ai-booking-agent
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python demo.py
python server.py
```

The booking chat widget listens on http://127.0.0.1:8090.

From the repo root, after each project's `requirements-dev.txt` is installed in the interpreter you want to use, `make test` runs all five suites.

## Screenshot

The chatbot answering a question from the sample docs and showing its citations:

![Lumenfield Studio help chat, a fictional demo, answering with citations](docs-rag-chatbot/docs/screenshot.png)

[Open the screenshot](docs-rag-chatbot/docs/screenshot.png)

## Licence

[MIT](LICENSE). Copyright (c) 2026 Waqas Nasir.
