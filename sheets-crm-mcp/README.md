# Sheets CRM MCP

A small remote [MCP](https://modelcontextprotocol.io) server that lets Claude use a Google Sheet as a CRM. It is a portfolio demo for Waqas Nasir, a freelance AI-automation developer. The people in the sample file are fictional. This is not a case study, and it does not describe a real client's results.

The server has exactly two tools:

| Tool | What it does |
| --- | --- |
| `search_contacts` | Finds rows by name, email, or company |
| `add_contact` | Appends one row, after checking the email |

There is no update tool and no delete tool. **Deletes and edits are blocked on purpose**, so a model cannot wipe or rewrite the sheet. If someone asks Claude to delete a contact, Claude should refuse and tell them a person has to edit the sheet.

Google is reached with a service account. The key comes from the environment, never from the source tree. Without a key, `CRM_MODE=mock` uses `sample/contacts.csv`, which is enough to run the server and the tests.

## Architecture

```mermaid
flowchart LR
  claude[Claude] -->|Streamable HTTP /mcp| auth[Bearer check]
  auth --> tools[search_contacts or add_contact]
  tools --> mode{CRM_MODE}
  mode -->|mock| csv[CSV file]
  mode -->|sheets| sheet[Google Sheet]
  sheet --> sa[Service account]
```

- The official Python MCP SDK (`mcp` 2.3) serves streamable HTTP at `/mcp`.
- The server is stateless, so a small host does not need sticky sessions.
- `GET /health` is open, for the host's health check. It never returns secrets.
- If `MCP_BEARER_TOKEN` is set, every other request must send `Authorization: Bearer <token>`.
- If the token is empty, auth is off and the process logs a warning. That is for a local demo, not for a public URL.

## Sheet layout

Row 1 is the header. The columns are fixed, in any order:

```text
name,email,company,phone,notes
```

| Column | Required | Notes |
| --- | --- | --- |
| name | yes | 1 to 120 characters |
| email | yes | Checked for a normal `name@domain` shape. Stored in lower case. Duplicates are rejected. |
| company | no | Up to 160 characters. Search looks here. |
| phone | no | Digits, spaces, `+`, parentheses, hyphens. |
| notes | no | Up to 2000 characters. Search does not look here. |

`sample/contacts.csv` is that header plus eight fictional rows. In Google Sheets: File, Import, Upload, and choose the CSV. Import location: replace the current sheet, or append after an empty header. Then share the sheet with the service account (step by step below).

An empty worksheet is given this header on the first read. A worksheet that already has a different header is left alone, and the tool returns a `sheet_layout` error. The server will not rewrite a header that already contains values, and it will not delete rows to "fix" a sheet.

## Run it locally

From this folder:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python run.py
```

`run.py` starts mock mode. The MCP endpoint is `http://127.0.0.1:8000/mcp`, and `http://127.0.0.1:8000/health` returns the mode and the tool names.

Try a search with the official SDK's streamable HTTP client, or point Claude Desktop at the URL (see below). A quick health check:

```bash
curl -s http://127.0.0.1:8000/health
```

Copy `.env.example` to `.env` when you want sheets mode or a bearer token. `python run.py` reads `.env`. Do not commit `.env`.

## Tests

```bash
pytest
```

The tests call both tools through the MCP client, in mock mode, against a throwaway copy of the sample CSV. They also check that the server advertises only `search_contacts` and `add_contact`, that those descriptions say deletes are blocked on purpose, and that the bearer token is enforced on `/mcp` while `/health` stays open. The sheet-layout tests use an in-memory worksheet, not Google.

## Safety design

- Two tools, both described as append-or-search. `destructiveHint` is false on both. Search is marked read-only.
- The same "deletes are blocked on purpose" sentence is in the server instructions, both tool descriptions, and every tool result, including a successful add.
- Duplicate emails are rejected. The existing row is not modified.
- Email shape is validated before any write. A bad address never reaches the sheet.
- Notes are stored and returned, but they are not part of search. A word that appears only in notes will not match.
- Credentials are read from `GOOGLE_SERVICE_ACCOUNT_JSON` or `GOOGLE_APPLICATION_CREDENTIALS`. They are not written to the log. The log line for a sheets connection includes the spreadsheet id and the service-account email only.
- The bearer comparison uses `secrets.compare_digest`. A missing or wrong token gets the same `401` body.
- This is still a demo. Run one instance if you care about the duplicate check: two processes can both pass the check and both append. The sheet is not a transactional database. A few thousand rows is the intended size, because every search reads the sheet.

## Connect a Google Sheet

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project or pick one you already use for this demo.
2. Enable the **Google Sheets API** for that project. The Drive API is not required, because the server opens the spreadsheet by id.
3. Create a service account (IAM and Admin, Service Accounts, Create).
4. Create a JSON key for that account and download it. Keep it out of git. The `.gitignore` already ignores `.env`.
5. Create a spreadsheet. Put the header in row 1, or import `sample/contacts.csv`.
6. Click Share. Add the service account's `client_email` (it ends in `.iam.gserviceaccount.com`) as an **Editor**. A sheet that is only on your personal My Drive is invisible to the robot until you do this.
7. Copy the spreadsheet id from the URL: `https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit`.
8. Set the variables below and start the server with `CRM_MODE=sheets`.

```bash
CRM_MODE=sheets
SPREADSHEET_ID=your-spreadsheet-id
SHEET_NAME=Contacts
# Either the JSON text, which is what Render and Railway secret fields want:
GOOGLE_SERVICE_ACCOUNT_JSON='{"type":"service_account", ...}'
# or a file path, which is easier on a machine you control:
# GOOGLE_APPLICATION_CREDENTIALS=/secure/sheets-service-account.json
MCP_BEARER_TOKEN=a-long-random-string
```

Generate a token with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

If the first call fails, the tool result says the store was unavailable or the header is wrong. The process log has the exception type. The usual causes are: the sheet is not shared with `client_email`, the spreadsheet id is the whole URL instead of the id, or `SHEET_NAME` does not match the tab.

## Deploy

The `Dockerfile` listens on `0.0.0.0` and `$PORT`. The image defaults to mock mode so `docker build` and `docker run` succeed with no secrets. Set `CRM_MODE=sheets` on the host when you want Google.

```bash
docker build -t sheets-crm-mcp .
docker run --rm -p 8000:8000 sheets-crm-mcp
```

Sheets mode:

```bash
docker run --rm -p 8000:8000 \
  -e CRM_MODE=sheets \
  -e SPREADSHEET_ID \
  -e SHEET_NAME=Contacts \
  -e GOOGLE_SERVICE_ACCOUNT_JSON \
  -e MCP_BEARER_TOKEN \
  sheets-crm-mcp
```

Health check path: `/health`.

### Render

New Web Service, environment Docker, this folder as the root (or the repo, with Docker context `sheets-crm-mcp`). Add the environment variables as secrets. Render sets `PORT`. In the health check, use `/health`.

### Railway

New project from this folder, Dockerfile builder. Add the same variables in the service variables. Generate a public domain. Railway sets `PORT`.

### Fly.io

From this folder, with the `fly` CLI logged in:

```bash
fly launch --dockerfile Dockerfile --name your-sheets-crm --no-deploy
fly secrets set \
  CRM_MODE=sheets \
  SPREADSHEET_ID=your-spreadsheet-id \
  SHEET_NAME=Contacts \
  MCP_BEARER_TOKEN=your-token \
  GOOGLE_SERVICE_ACCOUNT_JSON="$(cat /path/to/key.json)"
fly deploy
```

Use your own app name. `fly secrets set` reads the key from your machine. It does not belong in the image.

Leave `MCP_ALLOWED_HOSTS` empty on these hosts. Their proxy sends a public `Host` header, and an empty allow-list turns the SDK's DNS-rebinding check off so that hostname is accepted. The bearer token is the access control. If you want the check on, set `MCP_ALLOWED_HOSTS` to the exact host clients use, for example `sheets-crm.example.com`.

Claude's custom connectors call your server from Anthropic's network, on HTTPS port 443 only. A URL with another port, or a server on localhost, will not connect that way. Use the Desktop bridge below for a server that only you can reach.

## Connect Claude

### claude.ai, Claude Desktop, and the mobile apps

These products use a custom connector. The connection comes from Anthropic's servers, so the URL has to be public HTTPS on port 443.

1. Open Connectors and choose **Add custom connector**. On a Team or Enterprise plan an owner may have to add it. The dialog title varies by plan.
2. Server URL: `https://<your-host>/mcp`
3. If you set `MCP_BEARER_TOKEN`, add it as a request header. Where the dialog offers an API key and a "send as" choice, pick `Authorization` / Bearer and paste the token only, without the word `Bearer`. Where the dialog asks for the raw header value, use the name `Authorization` and the value `Bearer <token>`, including the word Bearer and a space.
4. Save, then start a chat and ask it to search for a company from the sample sheet, such as Northglass.

If the connector reports that it could not reach the server, check that the URL is exactly `https://.../mcp`, that `/health` works in a browser, and that the host allows Anthropic's outbound addresses (their help page lists the ranges).

### Claude Desktop, talking to a server on your own machine

`claude_desktop_config.json` can launch a local stdio process. [`mcp-remote`](https://github.com/geelen/mcp-remote) is that process: it speaks MCP on stdio to Claude and streamable HTTP to this server. This path works for `http://127.0.0.1:8000/mcp` because the bridge runs on your computer. It does not make the server available in claude.ai.

Config file:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

With a bearer token. The space sits in the environment value, not in `args`, because Claude Desktop on Windows mishandles a space inside an argument:

```json
{
  "mcpServers": {
    "sheets-crm": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "http://127.0.0.1:8000/mcp",
        "--header",
        "Authorization:${AUTH_HEADER}"
      ],
      "env": {
        "AUTH_HEADER": "Bearer your-token-here"
      }
    }
  }
}
```

Without a token, drop the `--header` argument and the `env` block. Quit Claude Desktop and open it again after saving the file. You need Node.js available as `npx`.

## Example conversation

The first search matches a row in `sample/contacts.csv`. The add is a new person, so it succeeds on a fresh sample file. The delete is refused.

> **You:** Do we already have anyone from Northglass Pottery?
>
> **Claude:** I'll search the CRM.
> `search_contacts` with query `Northglass`
>
> **Claude:** Yes. Priya Shah, priya.shah@northglass.example, studio manager. The note says she prefers email.
>
> **You:** Add Jonah Hale, jonah@hale.example, Hale Ceramics. Phone 020 7946 0123. Note: met at the trade fair.
>
> **Claude:** `add_contact` with those fields.
>
> **Claude:** Added Jonah Hale. I can't change this row later from here.
>
> **You:** Delete Priya Shah.
>
> **Claude:** I can't delete contacts. Deletes are blocked on purpose on this connector. You'll need to remove that row in the sheet yourself.

A second add with `priya.shah@northglass.example` comes back as `duplicate_email`. The original row stays as it was.

## Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `CRM_MODE` | `mock` | `mock` or `sheets` |
| `CRM_CSV_PATH` | `sample/contacts.csv` | CSV used in mock mode |
| `SPREADSHEET_ID` | empty | Required in sheets mode |
| `SHEET_NAME` | `Contacts` | Worksheet tab |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | empty | The key file's JSON, for a host secret |
| `GOOGLE_APPLICATION_CREDENTIALS` | empty | Path to the key file |
| `MCP_BEARER_TOKEN` | empty | When set, required on `/mcp` |
| `MCP_JSON_RESPONSE` | `false` | `true` for a JSON body instead of SSE |
| `MCP_ALLOWED_HOSTS` | empty | Host allow-list. Empty disables the DNS-rebinding check |
| `PORT` | `8000` | Listen port |

## Limits

This demo is a thin, safe front door onto a spreadsheet. It is not a multi-user CRM. There is no auth per human, no audit log beyond the process log, and no edit or delete. Those gaps are deliberate in the tool list. A production version for a client would add a real identity provider, a single-writer queue, and a human approval step before anything that changes an existing row.
