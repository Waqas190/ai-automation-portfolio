# Run all demo test suites. Prefer each folder's .venv when present;
# otherwise use the active interpreter (install requirements-dev.txt first).
# Flagship folders added by parallel work are tested only when present.
.PHONY: test test-crm test-rag test-n8n test-scraper test-booking test-optimizer test-swarm test-lead-followup test-bilingual test-lead-to-crm test-invoice-pdf test-ai-receptionist test-ui

test: test-crm test-rag test-n8n test-scraper test-booking test-optimizer test-swarm test-lead-followup test-bilingual test-lead-to-crm test-invoice-pdf test-ai-receptionist test-ui

define run_pytest
	cd $(1) && (test -x .venv/bin/python && .venv/bin/python -m pytest || python3 -m pytest || python -m pytest)
endef

define run_pytest_if_present
	@if [ -d "$(1)" ]; then \
		echo "==> $(1)"; \
		cd "$(1)" && (test -x .venv/bin/python && .venv/bin/python -m pytest || python3 -m pytest || python -m pytest); \
	else \
		echo "==> $(1) (skipped — folder not present)"; \
	fi
endef

test-crm:
	$(call run_pytest,sheets-crm-mcp)

test-rag:
	$(call run_pytest,docs-rag-chatbot)

test-n8n:
	$(call run_pytest,n8n-lead-workflow)

test-scraper:
	$(call run_pytest,python-web-scraper)

test-booking:
	$(call run_pytest,whatsapp-ai-booking-agent)

test-optimizer:
	$(call run_pytest,agent-ready-web-optimizer)

test-swarm:
	$(call run_pytest,multi-agent-lead-researcher)

test-lead-followup:
	$(call run_pytest,lead-followup-automation)

test-bilingual:
	$(call run_pytest,bilingual-enquiry-assistant)

test-lead-to-crm:
	$(call run_pytest_if_present,lead-to-crm-engine)

test-invoice-pdf:
	$(call run_pytest_if_present,invoice-pdf-extractor)

test-ai-receptionist:
	$(call run_pytest_if_present,ai-receptionist)

test-ui:
	python3 scripts/check_portfolio_ui.py
