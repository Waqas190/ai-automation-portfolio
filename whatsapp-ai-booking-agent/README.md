# WhatsApp & Telegram AI lead & booking agent

A portfolio demo of a messaging agent that answers FAQs, qualifies leads, books appointment slots, hands complex requests to a human, and logs leads/bookings to CSV and JSON. It is built for Waqas Nasir, a freelance AI-automation developer. **Harbour Light Studio is fictional.** Every phone number and email uses dummy values (`example.com`, `+39 333 000 0xxx`). This is not a case study.

The demo runs in an **offline deterministic mock mode** with **zero API keys**. WhatsApp and Telegram webhooks are accepted and answered in-process; nothing is sent to Meta or Telegram.

## What it does

| Capability | Behaviour |
| --- | --- |
| FAQ | Hours, prices, location, parking, cancellation from `sample_data/business.json` |
| Qualify | Captures name/email from the chat and logs a lead row |
| Book | Lists open slots, books by slot id, refuses double-booking |
| Hand-off | Keywords like “manager”, “wholesale”, “human” escalate to a person |
| Log | Writes `output/bookings.json`, `output/leads.csv`, `output/transcripts.json`, `output/summary.json` |

## Architecture

```mermaid
flowchart LR
  wa[WhatsApp webhook mock] --> router[channels.py]
  tg[Telegram webhook mock] --> router
  web[Web chat widget] --> server[server.py]
  cli[Terminal / demo.py] --> agent[BookingAgent]
  router --> agent
  server --> agent
  agent --> slots[slots.json]
  agent --> out[output CSV/JSON]
```

- `agent.py` — deterministic rules for FAQ, booking, hand-off, and persistence
- `channels.py` — parse mock WhatsApp / Telegram webhook payloads
- `demo.py` — replay `sample_data/conversations.json` and regenerate `output/`
- `server.py` — stdlib `http.server` with `/`, `/chat`, `/webhook/whatsapp`, `/webhook/telegram`, `/health`

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python demo.py
python server.py
```

Open http://127.0.0.1:8090/ for the chat widget. Terminal chat without the server:

```bash
python - <<'PY'
from agent import BookingAgent
agent = BookingAgent()
print(agent.handle("What are your hours?", channel="cli", sender="you").text)
PY
```

## Sample data

| File | Contents |
| --- | --- |
| `sample_data/business.json` | Studio profile, services, FAQs, hand-off keywords |
| `sample_data/slots.json` | Open and pre-booked appointment slots |
| `sample_data/conversations.json` | Multi-turn WhatsApp / Telegram / web scripts for `demo.py` |

## Mock webhooks

```bash
# After python server.py
curl -s http://127.0.0.1:8090/health

curl -s -X POST http://127.0.0.1:8090/webhook/whatsapp \
  -H 'Content-Type: application/json' \
  -d '{"entry":[{"changes":[{"value":{"contacts":[{"wa_id":"393330000606","profile":{"name":"Elena Rossi"}}],"messages":[{"from":"393330000606","id":"wamid.1","type":"text","text":{"body":"What are your opening hours?"}}]}}]}]}'
```

## Tests

```bash
pytest
```

Coverage includes FAQ answers, slot booking, double-booking prevention, human hand-off, lead logging, and mock webhook handling. No network calls.

## Going live later

Point real WhatsApp Cloud API / Telegram Bot webhooks at `/webhook/whatsapp` and `/webhook/telegram`, replace the mock outbound envelopes in `channels.py` with API calls, and keep credentials in environment variables — never in this repo. The offline path stays as the CI and portfolio default.

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
