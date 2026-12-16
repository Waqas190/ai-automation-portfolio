"""Tool tests against the in-memory MCP client, in CSV mock mode."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from mcp.client import Client

from sheets_crm_mcp.safety import DELETES_BLOCKED
from sheets_crm_mcp.server import build_mcp
from sheets_crm_mcp.service import ContactService
from sheets_crm_mcp.store import CsvContactStore

SAMPLE = Path(__file__).resolve().parents[1] / "sample" / "contacts.csv"


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    destination = tmp_path / "contacts.csv"
    shutil.copy(SAMPLE, destination)
    return destination


@pytest.fixture
def mcp_server(csv_path: Path):
    return build_mcp(ContactService(CsvContactStore(csv_path)))


def body(result) -> dict:
    assert result.is_error is False
    assert result.content
    return json.loads(result.content[0].text)


async def test_only_two_tools_and_deletes_are_blocked(mcp_server) -> None:
    async with Client(mcp_server) as client:
        listed = await client.list_tools()
    names = sorted(tool.name for tool in listed.tools)
    assert names == ["add_contact", "search_contacts"]
    for tool in listed.tools:
        assert "blocked on purpose" in (tool.description or "")
        assert tool.annotations is not None
        assert tool.annotations.destructive_hint is False
    assert "blocked on purpose" in mcp_server.instructions
    assert DELETES_BLOCKED in mcp_server.instructions
    # The server object itself has no update or delete tool registered.
    assert all("delete" not in name and "update" not in name for name in names)


async def test_search_by_name_email_and_company(mcp_server) -> None:
    async with Client(mcp_server) as client:
        by_name = body(await client.call_tool("search_contacts", {"query": "Adaeze"}))
        by_email = body(await client.call_tool("search_contacts", {"query": "samir@qureshi.example"}))
        by_company = body(await client.call_tool("search_contacts", {"query": "northglass"}))
        accent = body(await client.call_tool("search_contacts", {"query": "Marco"}))
        missing = body(await client.call_tool("search_contacts", {"query": "nobody-at-all"}))

    assert by_name["ok"] is True
    assert by_name["contacts"][0]["email"] == "adaeze@okafortable.example"
    assert "name" in by_name["contacts"][0]["matched_on"]

    assert by_email["contacts"][0]["name"] == "Samir Qureshi"
    assert by_email["contacts"][0]["matched_on"] == ["email"]

    assert by_company["count"] == 1
    assert by_company["contacts"][0]["company"] == "Northglass Pottery"

    assert accent["contacts"][0]["company"] == "Rio Clay Co"
    assert missing["ok"] is True
    assert missing["count"] == 0
    assert missing["contacts"] == []


async def test_search_ignores_notes_and_blank_queries(mcp_server) -> None:
    async with Client(mcp_server) as client:
        added = body(
            await client.call_tool(
                "add_contact",
                {
                    "name": "Nora Quinn",
                    "email": "nora@quinn.example",
                    "notes": "zephyr-keyword-only-in-notes",
                },
            )
        )
        by_note = body(await client.call_tool("search_contacts", {"query": "zephyr-keyword-only-in-notes"}))
        blank = body(await client.call_tool("search_contacts", {"query": "   "}))

    assert added["ok"] is True
    assert by_note["count"] == 0
    assert blank["ok"] is False
    assert blank["error"] == "invalid_query"


async def test_add_contact_then_find_it(mcp_server) -> None:
    async with Client(mcp_server) as client:
        created = body(
            await client.call_tool(
                "add_contact",
                {
                    "name": "Jonah Hale",
                    "email": "Jonah@Hale.example",
                    "company": "Hale Ceramics",
                    "phone": "020 7946 0123",
                    "notes": "Met at the trade fair.",
                },
            )
        )
        found = body(await client.call_tool("search_contacts", {"query": "Hale Ceramics"}))

    assert created["ok"] is True
    assert created["contact"]["email"] == "jonah@hale.example"
    assert created["safety"] == DELETES_BLOCKED
    assert found["contacts"][0]["name"] == "Jonah Hale"
    assert found["contacts"][0]["phone"] == "020 7946 0123"


async def test_add_contact_rejects_duplicate_emails(mcp_server) -> None:
    async with Client(mcp_server) as client:
        duplicate = body(
            await client.call_tool(
                "add_contact",
                {
                    "name": "Priya Again",
                    "email": "Priya.Shah@Northglass.example",
                    "company": "Somewhere Else",
                },
            )
        )
        original = body(await client.call_tool("search_contacts", {"query": "priya.shah@northglass.example"}))

    assert duplicate["ok"] is False
    assert duplicate["error"] == "duplicate_email"
    assert "blocked on purpose" in duplicate["message"]
    # The original row is unchanged because this server cannot update it.
    assert original["count"] == 1
    assert original["contacts"][0]["name"] == "Priya Shah"
    assert original["contacts"][0]["company"] == "Northglass Pottery"


@pytest.mark.parametrize(
    "email",
    ["priya", "priya@", "priya@northglass", "priya @northglass.example", "a@b.c", ""],
)
async def test_add_contact_rejects_bad_emails(mcp_server, email: str) -> None:
    async with Client(mcp_server) as client:
        result = body(
            await client.call_tool(
                "add_contact",
                {"name": "Bad Email", "email": email},
            )
        )
    assert result["ok"] is False
    assert result["error"] == "invalid_email"


async def test_add_contact_rejects_bad_name_and_phone(mcp_server) -> None:
    async with Client(mcp_server) as client:
        nameless = body(await client.call_tool("add_contact", {"name": "  ", "email": "ok@example.com"}))
        bad_phone = body(
            await client.call_tool(
                "add_contact",
                {"name": "Ok Name", "email": "ok2@example.com", "phone": "call me"},
            )
        )
        good_phone = body(
            await client.call_tool(
                "add_contact",
                {"name": "Ok Name", "email": "ok2@example.com", "phone": "+44 7700 900444"},
            )
        )
    assert nameless["error"] == "invalid_name"
    assert bad_phone["error"] == "invalid_phone"
    assert good_phone["ok"] is True
