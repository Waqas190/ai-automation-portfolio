"""Uvicorn entrypoint. Loads a local .env file if one exists, then builds the app."""

from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()

from sheets_crm_mcp.server import create_app

app = create_app()
