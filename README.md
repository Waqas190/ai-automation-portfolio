# Practical software & automation for small businesses

I'm **Waqas Nasir**, a software engineer based in Italy. I help small businesses around the world save time with practical, reliable software and automation — booking, leads, websites, documents, and everyday admin.

Everything in this repository is **working, tested code you can run on your own laptop**. These are not slide decks, and they are not case studies. Sample businesses in the screenshots (for example a dental clinic) are **example data for demos**, not real clients.

## Find what fits your business

| Everyday problem | Who it helps | Project folder |
| --- | --- | --- |
| Your website is hard for AI tools and search assistants to understand | Clinics, agencies, local shops | [`agent-ready-web-optimizer`](agent-ready-web-optimizer/) |
| You research leads and draft outreach, but want a person to approve before anything goes out | Founders, sales/service teams, agencies | [`multi-agent-lead-researcher`](multi-agent-lead-researcher/) |
| Customers message on WhatsApp or Telegram to ask questions and book | Clinics, studios, local services | [`whatsapp-ai-booking-agent`](whatsapp-ai-booking-agent/) |
| New leads from Facebook or your website need logging, a quick reply, and a team nudge | Estate agencies, clinics, service businesses | [`n8n-lead-workflow`](n8n-lead-workflow/) |
| Staff keep answering the same questions from your PDFs and guides | Any team with a help centre or FAQs | [`docs-rag-chatbot`](docs-rag-chatbot/) |
| You want Claude (or similar) to look up and add contacts in a spreadsheet — without deleting anything | Founders and ops teams using Google Sheets | [`sheets-crm-mcp`](sheets-crm-mcp/) |
| You need clean product or listing data from HTML into CSV/Excel | Catalogues, price lists, offline exports | [`python-web-scraper`](python-web-scraper/) |

## Visual walkthrough of the two interactive web apps

These two demos open in your browser. The screenshots below were taken from the apps running locally. **The businesses shown are fictional examples**, not real clients.

### 1. Website readiness check (example dental clinic)

Paste or load a sample page, get a clear readiness score, and download the files (`llms.txt` and related) that help AI tools find accurate information about the business.

![Website readiness checker showing a score and generated files for an example dental clinic](docs/screenshots/website-readiness-checker.png)

### 2. Safe permissions for automated booking

Show what an automated helper is allowed to do (for example check availability or create a booking) and what it must never do alone (cancel or refund). Blocked actions are recorded so you can see what was refused.

![Permission safety screen: booking allowed, cancel and refund blocked](docs/screenshots/website-permission-safety.png)

### 3. Lead research with a draft waiting for you

The tool researches an example lead, scores fit, and drafts a short outreach message. It then **stops and waits** for a person to edit, approve, reject, or ask for a rewrite.

![Lead research workspace with a drafted outreach message waiting for human review](docs/screenshots/lead-research-draft.png)

### 4. Human approval — nothing sent automatically

When you approve, the demo records that a person signed off. It does **not** send email or WhatsApp by itself. You stay in control of every message.

![Lead research after human approval, with a clear note that nothing is sent automatically](docs/screenshots/lead-research-approved.png)

Run them yourself:

```bash
cd agent-ready-web-optimizer && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest && python run.py
# → http://127.0.0.1:8100/

cd multi-agent-lead-researcher && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest && python run.py
# → http://127.0.0.1:8110/
```

## The other 5 ready-to-use projects

- **[`whatsapp-ai-booking-agent`](whatsapp-ai-booking-agent/)** — Answers common questions, books open slots, blocks double-booking, and hands tricky requests to a person. Includes a local chat page. No API keys needed in demo mode. → http://127.0.0.1:8090/

- **[`n8n-lead-workflow`](n8n-lead-workflow/)** — Importable n8n workflow: receive a lead, clean and deduplicate fields, log to a sheet, send a confirmation, and notify the team. Placeholders only in the committed file — swap in your own accounts when you go live.

- **[`docs-rag-chatbot`](docs-rag-chatbot/)** — Help-centre chat that answers from your PDFs, Word, text, and Markdown files, and shows which file (and section or page) it used. If it does not know, it says so. → http://127.0.0.1:8080/

- **[`sheets-crm-mcp`](sheets-crm-mcp/)** — Lets Claude search and add contacts in a Google Sheet (or a CSV stand-in). Search and add only — no update or delete tools, on purpose. → http://127.0.0.1:8000/mcp

- **[`python-web-scraper`](python-web-scraper/)** — Turns a local HTML catalogue into clean CSV, Excel, and a short JSON summary. No network required for the sample.

Each folder has its own README with setup steps.

## Work with me

- [Fiverr](https://www.fiverr.com/waqasnasir190)
- [Upwork](https://www.upwork.com/freelancers/~01efe8fca8215cae8d)

## For developers: technical stack & verification

Details below are for engineers reviewing the code. Business readers can stop above.

### Stack (by project)

| Project | Stack |
| --- | --- |
| `agent-ready-web-optimizer` | FastAPI, Pydantic, offline auditor/generator, scoped agent host + provenance log, CLI |
| `multi-agent-lead-researcher` | FastAPI, multi-stage pipeline, checkpoints, budgets, mock LLM (optional OpenAI-compatible) |
| `whatsapp-ai-booking-agent` | Pure Python agent, mock WhatsApp/Telegram webhooks, local chat widget |
| `n8n-lead-workflow` | Importable `workflow.json` + pytest schema checks (no live n8n required for tests) |
| `docs-rag-chatbot` | FastAPI, FAISS + local TF-IDF (optional hosted embeddings/LLM) |
| `sheets-crm-mcp` | MCP streamable HTTP, Google Sheets or CSV mock mode |
| `python-web-scraper` | BeautifulSoup → CSV / Excel / JSON summary |

### Run all tests

From the repo root, after each project's `requirements-dev.txt` is installed in that folder's `.venv` (or your active interpreter):

```bash
make test
```

**76 / 76** pytest cases at last count:

| Suite | Cases |
| --- | ---: |
| `sheets-crm-mcp` | 17 |
| `docs-rag-chatbot` | 7 |
| `n8n-lead-workflow` | 11 |
| `python-web-scraper` | 8 |
| `whatsapp-ai-booking-agent` | 10 |
| `agent-ready-web-optimizer` | 12 |
| `multi-agent-lead-researcher` | 11 |
| **Total** | **76** |

### Per-app quick start

Use a separate virtualenv in each folder.

```bash
cd sheets-crm-mcp && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest && python run.py
# CRM http://127.0.0.1:8000  ·  MCP http://127.0.0.1:8000/mcp

cd docs-rag-chatbot && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest && python run.py
# http://127.0.0.1:8080/

cd n8n-lead-workflow && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest
# Import workflow.json into n8n; replace YOUR_* placeholders first

cd python-web-scraper && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest
python scraper.py --input sample_catalog.html --outdir output

cd whatsapp-ai-booking-agent && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest && python demo.py && python server.py
# http://127.0.0.1:8090/
```

Hosted-model, Google Sheets, Slack, WhatsApp, and Telegram paths are documented where relevant and stay unused until you add credentials.

### Regenerating README screenshots

With both interactive apps running on ports 8100 and 8110:

```bash
pip install playwright && playwright install chromium
python scripts/capture_portfolio_screenshots.py
```

Writes `docs/screenshots/*.png` at a 1280×800 viewport.

## Licence

[MIT](LICENSE). Copyright (c) 2026 Waqas Nasir.
