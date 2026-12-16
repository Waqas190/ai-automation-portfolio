# Run both demo test suites. Install each project's requirements-dev.txt first.
.PHONY: test test-crm test-rag

test: test-crm test-rag

test-crm:
	cd sheets-crm-mcp && python -m pytest

test-rag:
	cd docs-rag-chatbot && python -m pytest
