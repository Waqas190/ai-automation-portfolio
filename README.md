# Practical software & automation for small businesses

I'm **Waqas Nasir**, a software engineer based in Italy and working remotely worldwide. I help small service businesses and agencies — especially in the UK, Ireland, Singapore and Australia — save time with reliable automations that capture, follow up and process work.

Everything in this repository is **working, tested code you can run on your own laptop**. Sample businesses in the screenshots are **invented example data**, never client data.

**Portfolio site:** [waqas190.github.io/ai-automation-portfolio](https://waqas190.github.io/ai-automation-portfolio/)

## Find what fits your business

| Everyday problem | Who it helps | Project |
| --- | --- | --- |
| Enquiries from many channels need one CRM record and calm follow-ups | Service businesses, agencies | [`lead-to-crm-engine`](lead-to-crm-engine/) · [demo](https://waqas190.github.io/ai-automation-portfolio/demos/lead-to-crm-engine/) |
| Invoice and quote PDFs need tidy CSV for accounting, with human review | Bookkeepers, ops teams | [`invoice-pdf-extractor`](invoice-pdf-extractor/) · [demo](https://waqas190.github.io/ai-automation-portfolio/demos/invoice-pdf-extractor/) |
| Missed calls and common bookings leak work after hours | Clinics, local services | [`ai-receptionist`](ai-receptionist/) · [demo](https://waqas190.github.io/ai-automation-portfolio/demos/ai-receptionist/) |
| Customers ask the same FAQs in Arabic and English | Any team serving both languages | [`bilingual-enquiry-assistant`](bilingual-enquiry-assistant/) · [live demo](https://waqas190.github.io/ai-automation-portfolio/demos/bilingual-enquiry-assistant/) |
| Your website is hard for AI tools and search assistants to understand | Clinics, agencies, local shops | [`agent-ready-web-optimizer`](agent-ready-web-optimizer/) · [walkthrough](https://waqas190.github.io/ai-automation-portfolio/demos/agent-ready-web-optimizer/) |
| You research leads and draft outreach, but want a person to approve first | Founders, sales/service teams, agencies | [`multi-agent-lead-researcher`](multi-agent-lead-researcher/) · [walkthrough](https://waqas190.github.io/ai-automation-portfolio/demos/multi-agent-lead-researcher/) |
| Customers message on WhatsApp or Telegram to ask questions and book | Clinics, studios, local services | [`whatsapp-ai-booking-agent`](whatsapp-ai-booking-agent/) · [walkthrough](https://waqas190.github.io/ai-automation-portfolio/demos/whatsapp-ai-booking-agent/) |
| Staff keep answering the same questions from your PDFs and guides | Any team with a help centre or FAQs | [`docs-rag-chatbot`](docs-rag-chatbot/) · [walkthrough](https://waqas190.github.io/ai-automation-portfolio/demos/docs-rag-chatbot/) |
| You want Claude (or similar) to look up and add contacts in a spreadsheet — without deleting anything | Founders and ops teams using Google Sheets | [`sheets-crm-mcp`](sheets-crm-mcp/) · [walkthrough](https://waqas190.github.io/ai-automation-portfolio/demos/sheets-crm-mcp/) |
| You need clean product or listing data from HTML into CSV/Excel | Catalogues, price lists, offline exports | [`python-web-scraper`](python-web-scraper/) · [walkthrough](https://waqas190.github.io/ai-automation-portfolio/demos/python-web-scraper/) |

### Earlier lead-pipeline experiments

Superseded for new work by the Lead-to-CRM & Follow-Up Engine, kept for reference:

| Everyday problem | Project |
| --- | --- |
| Multi-channel enquiries need one scored follow-up sheet | [`lead-followup-automation`](lead-followup-automation/) · [live demo](https://waqas190.github.io/ai-automation-portfolio/demos/lead-followup-automation/) |
| New leads need logging, a quick reply and a team nudge in n8n | [`n8n-lead-workflow`](n8n-lead-workflow/) · [walkthrough](https://waqas190.github.io/ai-automation-portfolio/demos/n8n-lead-workflow/) |

## Visual walkthrough of the interactive web apps

These demos open in your browser. The screenshots below were taken from the apps running locally. **The businesses shown are fictional examples.**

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

## Work with me

Tell me about a repetitive task — I’ll reply with how I’d automate it: [waqaskhan190@gmail.com](mailto:waqaskhan190@gmail.com)

- [Upwork](https://www.upwork.com/freelancers/~01efe8fca8215cae8d)
- [Fiverr](https://www.fiverr.com/waqasnasir190)
- [Contra](https://contra.com/waqasnasir)
- [GitHub](https://github.com/Waqas190)

Proposed marketplace profile wording (review only, not live): [`docs/profile-copy.md`](docs/profile-copy.md)

## For developers: technical stack & verification

Details below are for engineers reviewing the code. Business readers can stop above.

### Stack (by project)

| Project | Stack |
| --- | --- |
| `lead-to-crm-engine` | n8n, Google Sheets, HubSpot, multi-channel follow-up (when present) |
| `invoice-pdf-extractor` | PDF extraction → Xero/QuickBooks CSV with human review (when present) |
| `ai-receptionist` | Booking helper, Twilio missed-call text-back, n8n (when present) |
| `bilingual-enquiry-assistant` | Pure Python retrieval assistant + static HTML/JS chat (GitHub Pages); optional LLM hook off by default |
| `agent-ready-web-optimizer` | FastAPI, Pydantic, offline auditor/generator, scoped agent host + provenance log, CLI |
| `multi-agent-lead-researcher` | FastAPI, multi-stage pipeline, checkpoints, budgets, mock LLM (optional OpenAI-compatible) |
| `whatsapp-ai-booking-agent` | Pure Python agent, mock WhatsApp/Telegram webhooks, local chat widget |
| `docs-rag-chatbot` | FastAPI, FAISS + local TF-IDF (optional hosted embeddings/LLM) |
| `sheets-crm-mcp` | MCP streamable HTTP, Google Sheets or CSV mock mode |
| `python-web-scraper` | BeautifulSoup → CSV / Excel / JSON summary |
| `lead-followup-automation` | Pure Python stdlib pipeline + static HTML/JS demo (GitHub Pages) |
| `n8n-lead-workflow` | Importable `workflow.json` + pytest schema checks (no live n8n required for tests) |

### Run all tests

From the repo root, after each project's `requirements-dev.txt` is installed in that folder's `.venv` (or your active interpreter):

```bash
make test
```

Existing suites currently total **102** pytest cases. `make test` also runs `lead-to-crm-engine`, `invoice-pdf-extractor` and `ai-receptionist` when those folders exist, and skips them gracefully when they do not.

| Suite | Cases |
| --- | ---: |
| `sheets-crm-mcp` | 17 |
| `docs-rag-chatbot` | 7 |
| `n8n-lead-workflow` | 11 |
| `python-web-scraper` | 8 |
| `whatsapp-ai-booking-agent` | 10 |
| `agent-ready-web-optimizer` | 12 |
| `multi-agent-lead-researcher` | 11 |
| `lead-followup-automation` | 12 |
| `bilingual-enquiry-assistant` | 14 |
| **Total (present on main)** | **102** |

### Per-app quick start

Use a separate virtualenv in each folder. See each project README for setup. Browser walkthroughs for projects without a full interactive UI live under [`docs/demos/`](docs/demos/).

### Regenerating README screenshots

With both interactive apps running on ports 8100 and 8110:

```bash
pip install playwright && playwright install chromium
python scripts/capture_portfolio_screenshots.py
```

Writes `docs/screenshots/*.png` at a 1280×800 viewport.

## Licence

[MIT](LICENSE). Copyright (c) 2027 Waqas Nasir.
