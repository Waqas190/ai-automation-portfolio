# Bilingual Arabic + English enquiry assistant

A portfolio demo of an offline FAQ / booking helper for a fictional Dubai car hire desk, **Sand & Sea Car Hire**. It answers common questions in Arabic or English from a small knowledge base using rule-based retrieval. An optional LLM hook exists in code but is **disabled by default** and unused unless you wire a client. Built for Waqas Nasir, a freelance AI-automation developer. Sample data only — not a real client or case study.

## Business problem

Gulf service businesses often get the same questions on WhatsApp and web chat in two languages: prices, documents, airport pickup, cancellation. Staff waste time repeating answers. A small offline assistant can handle the routine ones and hand off the rest.

## What it does

| Capability | Behaviour |
| --- | --- |
| Language detect | Chooses Arabic or English from the question text |
| Retrieve | Keyword / synonym overlap against the knowledge base |
| Answer | Returns the matching bilingual answer with a confidence score |
| Unknown | Says it does not know instead of inventing prices |
| Handoff | Phrases like “human agent” / “موظف” escalate to a person |
| Optional LLM | `optional_llm_complete(..., enabled=False)` — off unless you opt in |

## Architecture

```mermaid
flowchart LR
  q[Question EN/AR] --> detect[Detect language]
  detect --> retrieve[Retrieve from KB]
  retrieve -->|hit| answer[Return KB answer]
  retrieve -->|miss| unknown[Honest fallback]
  unknown -.->|optional, off by default| llm[LLM hook]
```

- `assistant.py` — detection, retrieval, answers, CLI (stdlib only)
- `sample_data/knowledge_base.json` — fictional FAQs in English and Arabic
- `sample_data/sample_questions.json` — scripted demo questions
- `demo/` — static chat UI for GitHub Pages
- `tests/` — pytest coverage including the disabled LLM path

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python assistant.py "How much is an economy car per day?"
python assistant.py "كم سعر السيارة الرباعية لليوم؟"
python assistant.py --script sample_data/sample_questions.json
```

Browser demo (no backend):

```bash
cd demo
python -m http.server 8766
# → http://127.0.0.1:8766/
```

Live demo on GitHub Pages (after merge):  
https://waqas190.github.io/ai-automation-portfolio/demos/bilingual-enquiry-assistant/

## Tests

```bash
pytest
```

Coverage includes bilingual KB shape, language detection, English/Arabic retrieval, handoff, unknown questions, empty input, scripted batch runs, and the LLM hook staying off by default.

## What this demo does not do

- It does not call OpenAI or any paid API unless you deliberately enable and supply a client.
- It does not take payments or create live bookings.
- It does not claim real customer results.

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
