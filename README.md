# Portfolio demos

Two small projects for Waqas Nasir, a freelance AI-automation developer. They are demos you can read, run, and link from a proposal. They are not case studies. They do not describe real clients, and they do not report results from client work.

Both run without API keys or a Google account. The hosted and Google paths are wired up and documented, and they stay empty until you add credentials.

| Demo | What it shows | Start here |
| --- | --- | --- |
| [sheets-crm-mcp](sheets-crm-mcp/README.md) | A remote MCP server so Claude can search a Google Sheet CRM and append contacts. Deletes are blocked on purpose. | `cd sheets-crm-mcp && pip install -r requirements-dev.txt && pytest && python run.py` |
| [docs-rag-chatbot](docs-rag-chatbot/README.md) | A help-centre chatbot that answers from PDF, Word, text, and Markdown, and cites the file and section or page. | `cd docs-rag-chatbot && pip install -r requirements-dev.txt && pytest && python run.py` |

The chatbot listens on port 8080. The CRM listens on port 8000. Run each in its own virtualenv, from its own folder, so the dependency sets stay separate.

![Lumenfield Studio help chat, a fictional demo, answering with citations](docs-rag-chatbot/docs/screenshot.png)

## Test both

Install each project's `requirements-dev.txt` into the interpreter you want to use (one virtualenv with both files is fine; the sets do not conflict). From the repo root:

```bash
make test
```

That runs `pytest` in both folders. The chatbot check includes retrieval on the 15 sample questions. Details are in the project READMEs.

## Licence

[MIT](LICENSE). Copyright (c) 2026 Waqas Nasir.
