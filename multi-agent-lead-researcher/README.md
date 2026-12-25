# Multi-Agent Lead Researcher

Interactive small-business demo for **AI-native agent swarms**, **long-horizon checkpoints**, and **Human–AI pairing** — the production guardrails side of 2027 agentic workflows.

Built for Waqas Nasir, a freelance AI-automation developer. Sample companies (Northbridge Dental, Harbour Comb Salon, Cedar Lane Agency) are **fictional fixtures**. This is not a case study and invents no clients, ratings, or results.

## What it does

| Stage | Role |
| --- | --- |
| `ResearchAgent` | Builds a structured business profile, channels, and automation pain points |
| `QualificationAgent` | Scores fit 0–100 with a transparent rubric and rationale |
| `OutreachDraftAgent` | Drafts a short personalised outreach message |
| `HumanApprovalGate` | `pending_review` → `approved` / `rejected` / `revision_requested` — **nothing is ever sent automatically** |

Also included: typed Pydantic models, step/token/cost budget caps, retry with fallback, structured audit log, deterministic offline mock LLM (zero API keys), pluggable OpenAI-compatible provider, CLI + Markdown/JSON export, and a FastAPI **Human–AI pairing workspace**.

## Architecture

```mermaid
flowchart LR
  ui[Web UI] --> api[FastAPI]
  api --> swarm[Research to Outreach]
  swarm --> cp[Checkpoint store]
  swarm --> gate[HumanApprovalGate]
  gate -->|edit / revise / approve / reject| ui
  mock[MockLLMProvider] --> swarm
```

## Run the interactive app

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python run.py
```

Open http://127.0.0.1:8110/

1. Pick an example lead and run the swarm  
2. Inspect budget usage and per-stage checkpoints  
3. Edit the draft inline, request a revision, approve, or reject  
4. Resume from a saved checkpoint if you leave mid-flow  

## CLI

```bash
python -m multi_agent_lead_researcher list-leads
python -m multi_agent_lead_researcher run --lead-id lead_dental_01 --approve
```

`--approve` only flips the approval state in the demo export. It still does **not** send email or WhatsApp.

## Guardrails

- **Budgets** — step, token, and USD caps stop the run with `status=capped`
- **Approval** — terminal states refuse further decisions; revision regenerates a draft then returns to `pending_review`
- **Honesty** — every sample lead is labeled as example fixture data

## Tests

```bash
pytest
```

Coverage includes stage transitions, budget enforcement, approval state machine, checkpoint resume, Markdown export, and **end-to-end HTTP** flows for the UI + API. No API keys and no live LLM calls.

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
