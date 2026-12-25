# Agent-Ready Web Optimizer

Interactive small-business demo for **Agent-Native Web** and **scoped Agent Identity & Permissions** — practical 2027 trends for shops, clinics, and local agencies that want AI agents to discover accurate pages without over-permissioned access.

Built for Waqas Nasir, a freelance AI-automation developer. **Northbridge Dental** and **Cedar Lane Agency** are fictional fixture businesses. This is not a case study and does not describe real clients, ratings, or results.

## What it does

| Surface | Behaviour |
| --- | --- |
| Web UI (`GET /`) | Paste HTML or 1-click load a sample clinic/agency, run a 0–100 Agent-Native readiness audit, generate/copy/download `llms.txt`, `llms-full.txt`, and Schema.org JSON-LD |
| Audit API | `POST /audit` scores llms.txt, AI crawler robots rules, JSON-LD, semantic HTML, text quality, and discovery hints |
| Generator API | `POST /generate` builds deployable agent-discovery artifacts |
| Agent Dual Interface | `GET /agent/manifest` + `POST /agent/execute` with scoped tokens; forbidden actions return **403** and still appear in the provenance log |
| CLI | `python -m agent_ready_web_optimizer audit\|generate` for offline scripts |

## Architecture

```mermaid
flowchart LR
  ui[Web UI] --> api[FastAPI]
  cli[CLI] --> core[Auditor + Generator]
  api --> core
  api --> host[AgentHost scopes]
  host --> log[Provenance audit log]
  fixtures[Fixture HTML / robots / llms] --> core
```

## Run the interactive app

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python run.py
```

Open http://127.0.0.1:8100/

- **Agent-Native Audit** — load the dental or agency sample, run the score, read prioritized fixes
- **Generate artifacts** — copy or download `llms.txt` / `llms-full.txt` / JSON-LD
- **Agent Dual Interface** — call `check_availability` / `create_booking` with `agent_booking_writer`; try `cancel_booking` or `issue_refund` and watch the **403** + provenance row

## CLI

```bash
python -m agent_ready_web_optimizer audit --sample good_site
python -m agent_ready_web_optimizer generate --sample good_site --outdir output
```

## Sample audit (dental fixture)

See [examples/sample-audit-report.md](examples/sample-audit-report.md). The dental sample typically scores in the A/B range; the weak sample scores F and lists concrete fixes.

## Agent permissions (demo tokens)

| Token | Allowed | Denied |
| --- | --- | --- |
| `agent_booking_writer` | `check_availability`, `create_booking` | `cancel_booking`, `issue_refund` |
| `agent_booking_reader` | `check_availability` | booking writes and refunds |
| `agent_admin_denied` | `check_availability` | everything else |

Every execute call is appended to `GET /agent/provenance` (in-memory).

## Tests

```bash
pytest
```

Coverage includes deterministic offline scoring, artifact generation, CLI smoke checks, and **end-to-end FastAPI** flows: UI HTML, sample load, audit/generate, manifest, scoped allow/deny (403), and provenance logging. No live network in tests.

## Licence

[MIT](../LICENSE). Copyright (c) 2026 Waqas Nasir.
