# Connect Vapi or Retell (live phone number)

These steps are for going live. The browser demo and pytest suite do **not** need a paid account.

## Shared backend

1. Deploy or tunnel `voice_webhook.py` so it has a public HTTPS URL:

   ```bash
   cd ai-receptionist
   python voice_webhook.py
   # then expose https://YOUR_PUBLIC_HOST → 127.0.0.1:8091
   ```

2. Set `VOICE_WEBHOOK_SECRET` in the environment and the same value in the platform config.
3. Optionally set Google Calendar and Twilio env vars from `.env.example`.

## Vapi

1. Create an assistant and paste the system prompt / tools from `vapi_assistant.json`.
2. Set **Server URL** to `https://YOUR_PUBLIC_HOST/webhook/vapi`.
3. Buy or import a phone number in Vapi and assign the assistant.
4. Place a test call; confirm the AI disclosure plays first and a booking appears in your calendar adapter.

Public pricing (check [vapi.ai/pricing](https://vapi.ai/pricing)): roughly **US$0.05/min** Vapi hosting plus speech/LLM/voice pass-through — often about **US$0.08–0.13/min** all-in on common defaults. Usage-only plans include a small free credit; optional Success Packages start around **US$29/month** (Core).

## Retell

1. Create an agent using `retell_agent.json` as the checklist (prompt, begin message, custom tools).
2. Point each tool URL at `https://YOUR_PUBLIC_HOST/tool` (or `/webhook/retell` if you prefer the Retell-shaped payload).
3. Attach a Retell or SIP phone number and call it.

Public pricing (check [retellai.com/pricing](https://www.retellai.com/pricing)): published range about **US$0.07–0.44/min** depending on model and voice; a typical Tell-1 setup is near **US$0.10/min** before telephony. Pay-as-you-go with starter credits on new accounts.

## Missed-call text-back alongside voice

- **Python path:** call `MissedCallTextBack.handle_missed_call` from your “no-answer” webhook.
- **n8n path:** import `n8n/missed-call-textback.json`, replace `YOUR_*` placeholders, and point Twilio’s call-status callback at the workflow webhook.
