# Run all demo test suites. Prefer each folder's .venv when present;
# otherwise use the active interpreter (install requirements-dev.txt first).
.PHONY: test test-crm test-rag test-n8n test-scraper test-booking test-optimizer test-swarm test-lead-followup test-bilingual

test: test-crm test-rag test-n8n test-scraper test-booking test-optimizer test-swarm test-lead-followup test-bilingual

test-crm:
	cd sheets-crm-mcp && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-rag:
	cd docs-rag-chatbot && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-n8n:
	cd n8n-lead-workflow && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-scraper:
	cd python-web-scraper && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-booking:
	cd whatsapp-ai-booking-agent && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-optimizer:
	cd agent-ready-web-optimizer && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-swarm:
	cd multi-agent-lead-researcher && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-lead-followup:
	cd lead-followup-automation && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)

test-bilingual:
	cd bilingual-enquiry-assistant && (test -x .venv/bin/python && .venv/bin/python -m pytest || python -m pytest)
