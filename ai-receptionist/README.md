# AI receptionist + missed-call text-back

I'm **Waqas Nasir**. This project is a working receptionist for trades and home-services businesses that miss calls while they are on jobs — booking visits, escalating emergencies, and texting callers back when nobody could answer.

The sample business is **Riverside Plumbing & Heating**, an invented Greater Manchester plumbing and heating company. It is example data for the demo, not a real client.

## Business problem

When a plumber is under a sink, every missed enquiry is a cold lead. Callers hang up, ring a competitor, or forget to try again. An AI receptionist can:

1. Answer with a clear AI disclosure, take the job details, check the service area, and book a diary slot.
2. Escalate emergencies and “speak to a person” requests.
3. Leave the owner a short call summary.
4. When a call is still missed, send an SMS/WhatsApp text-back with a booking link and notify the owner.

## Architecture

```mermaid
flowchart LR
  caller[Caller phone] --> voice[Vapi or Retell]
  voice --> webhook[voice_webhook.py]
  webhook --> engine[ReceptionistEngine]
  engine --> cal[Calendar adapter]
  cal --> memory[In-memory diary]
  cal --> gcal[Google Calendar API]
  missed[Missed call] --> textback[MissedCallTextBack]
  textback --> twilio[Twilio SMS / WhatsApp]
  missed --> n8n[n8n workflow JSON]
  n8n --> sheet[Google Sheet log]
  n8n --> slack[Owner Slack notify]
  browser[GitHub Pages demo] --> enginejs[In-browser slot filler]
```

| Piece | Role |
| --- | --- |
| `receptionist.py` | Intent / slot-filling call flow (greeting + AI disclosure, emergency vs routine, name, phone, postcode/suburb, job, urgency, booking, handover, owner summary) |
| `calendar_store.py` | In-memory calendar by default; Google Calendar free/busy + event create when env credentials are set |
| `messaging.py` / `textback.py` | Twilio adapter (dry-run by default) and missed-call text-back with dedupe + quiet hours |
| `n8n/missed-call-textback.json` | Importable Twilio → dedupe → SMS → sheet → Slack flow |
| `integrations/` | Vapi / Retell assistant configs and voice setup notes |
| `voice_webhook.py` | Local webhook that maps platform tool calls onto the booking engine |
| `demo/` and `docs/demos/ai-receptionist/` | Static browser demo (type or speak, hear replies, mini calendar, simulate missed call) |

## Setup guide (first try)

### 1. Local run and tests

```bash
cd ai-receptionist
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
python3 demo.py
```

You should see a scripted booking and a dry-run text-back printed in the terminal. No API keys are required.

Optional voice webhook (still offline unless you add credentials):

```bash
python3 voice_webhook.py
# → http://127.0.0.1:8091/health
```

### 2. Browser demo (static, no backend)

From the repo root:

```bash
python3 -m http.server 8765 --directory docs/demos/ai-receptionist
```

Open http://127.0.0.1:8765/ — type a routine job through to a booking, watch slots fill, and click **Simulate missed call**. On supporting browsers, tap **Mic** to speak and turn **Voice** on to hear replies (`speechSynthesis`).

After merge, the same files are served at:
https://waqas190.github.io/ai-automation-portfolio/demos/ai-receptionist/

### 3. Connect Google Calendar

1. Create a Google Cloud project, enable the **Calendar API**, and create a service account (or OAuth token for a quick test).
2. Share the target calendar with the service account email (if using a service account).
3. Copy `.env.example` to `.env` and set:

   - `GOOGLE_CALENDAR_ID`
   - `GOOGLE_SERVICE_ACCOUNT_JSON` (path to the JSON key) **and/or**
   - `GOOGLE_ACCESS_TOKEN` (bearer token used by the HTTP adapter)

4. Restart `voice_webhook.py`. Without these variables the in-memory diary is used (demo + CI default).

Google Calendar itself has no per-event fee on ordinary Workspace/personal calendars; you only pay for the Google Cloud project if you exceed free API quotas. Check Google’s current Calendar API quotas in Cloud Console.

### 4. Connect Twilio (SMS / WhatsApp text-back)

1. Create a Twilio account and a phone number (or WhatsApp-enabled sender).
2. Set in `.env`:

   - `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`
   - `TWILIO_FROM_NUMBER` (and optionally `TWILIO_WHATSAPP_FROM`)
   - `TWILIO_DRY_RUN=false` only when you intend to send live messages

3. Point your “call no-answer / busy / failed” status callback at either:

   - a small wrapper that calls `MissedCallTextBack.handle_missed_call`, or
   - the n8n webhook below.

Rough public pricing (see [Twilio pricing](https://www.twilio.com/en-us/pricing)): SMS often starts around **US$0.0093** per message send/receive; WhatsApp from about **US$0.005** per message (use-case dependent); Voice around **US$0.0085/min** inbound. Always re-check the public page for your country.

### 5. Import the n8n workflow

1. Open n8n → **Workflows** → **Import from file** → `n8n/missed-call-textback.json`.
2. Replace every `YOUR_*` placeholder (sheet id, Twilio credential, Slack channel, etc.).
3. Activate the workflow and paste the production webhook URL into Twilio’s call-status callback.

The committed JSON is validated in tests: well-formed, nodes connected, placeholders only, no secrets.

### 6. Go live with a real phone number (Vapi or Retell)

Follow `integrations/SETUP_VOICE.md`. Short version:

1. Expose `voice_webhook.py` on HTTPS.
2. Create the assistant from `integrations/vapi_assistant.json` **or** `integrations/retell_agent.json`.
3. Attach a platform phone number and place a test call.
4. Confirm the AI disclosure plays first, a slot books, and the owner summary looks right.

Rough public pricing:

- **Vapi** ([vapi.ai/pricing](https://vapi.ai/pricing)): about **US$0.05/min** hosting plus speech/LLM/voice pass-through — commonly ~**US$0.08–0.13/min** all-in on defaults; usage-only with a small starter credit; optional Core Success Package around **US$29/month**.
- **Retell** ([retellai.com/pricing](https://www.retellai.com/pricing)): published about **US$0.07–0.44/min** depending on model/voice; a typical Tell-1 setup is near **US$0.10/min** before telephony; pay-as-you-go with starter credits on new accounts.

You do **not** need either account for the browser demo or CI.

## Compliance notes

- **EU AI Act Article 50 / good practice:** the first turn discloses that the caller is speaking to an AI.
- **Call recording:** the greeting includes a short recording notice; callers can refuse. Adjust wording with your solicitor for your jurisdiction.
- **GDPR / UK GDPR:** store only what you need for the job (name, phone, location, description), keep a retention period, and provide a way for callers to access or erase their data. Do not commit real personal data to this repository — demos use `example.com` and fictional numbers.

## Limits

- One language (British English) and rule-based slot filling — not a general LLM chat.
- Service-area check uses a static postcode/suburb allow-list in `sample_data/business.json`.
- In-memory calendar resets when the process stops; Google Calendar needs your credentials.
- Twilio and voice platforms stay dry-run / mocked unless you opt in with env vars.
- Browser speech recognition support varies by browser and requires microphone permission; typing always works.
- Quiet hours defer text-backs; they do not yet schedule a delayed send queue.

## 60-second test-call video script

1. **0–5s** — Show the browser demo (or dial the live number). Point out the invented Riverside branding.
2. **5–15s** — Start the call; highlight the AI disclosure line out loud.
3. **15–40s** — Walk a routine booking: name, phone, in-area postcode (`M14 5AB`), dripping tap, choose a slot, say yes. Show the mini calendar flip to “Booked”.
4. **40–50s** — Click **Simulate missed call**; show the SMS body and owner notice.
5. **50–60s** — End on the owner summary / “no API keys in the demo” line.

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
