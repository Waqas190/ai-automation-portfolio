"""The two operations the MCP tools are allowed to perform."""

from __future__ import annotations

import logging
from typing import Any

from sheets_crm_mcp.safety import DELETES_BLOCKED
from sheets_crm_mcp.store import ContactStore, SheetLayoutError
from sheets_crm_mcp.validation import validate_contact

logger = logging.getLogger(__name__)


class ContactService:
    def __init__(self, store: ContactStore) -> None:
        self._store = store

    def search(self, query: str, limit: int = 10) -> dict[str, Any]:
        cleaned = " ".join(query.split())
        if not cleaned:
            return _error("invalid_query", "Provide a name, email, or company to search for.")
        try:
            limit_value = int(limit)
        except (TypeError, ValueError):
            return _error("invalid_limit", "limit must be a whole number.")
        limit_value = max(1, min(limit_value, 25))
        needle = cleaned.casefold()

        try:
            contacts = self._store.list_contacts()
        except SheetLayoutError as exc:
            return _error("sheet_layout", str(exc))
        except Exception:
            logger.exception("Contact store failed during search")
            return _error(
                "store_unavailable",
                "The contact store could not be read. Nothing was changed.",
            )

        matches: list[dict[str, Any]] = []
        for contact in contacts:
            # Notes are deliberately not searchable. The tool contract is name, email, company.
            matched = [
                field
                for field in ("name", "email", "company")
                if needle in contact[field].casefold()
            ]
            if matched:
                matches.append({**contact, "matched_on": matched})
        matches.sort(key=lambda row: (0 if "email" in row["matched_on"] else 1, row["name"].casefold()))
        window = matches[:limit_value]
        return {
            "ok": True,
            "query": cleaned,
            "count": len(window),
            "total_matches": len(matches),
            "contacts": window,
            "safety": DELETES_BLOCKED,
        }

    def add(
        self,
        name: str,
        email: str,
        company: str = "",
        phone: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        contact, error = validate_contact(name, email, company, phone, notes)
        if error is not None or contact is None:
            assert error is not None
            return _error(error["code"], error["message"])
        try:
            inserted = self._store.add_if_absent(contact)
        except SheetLayoutError as exc:
            return _error("sheet_layout", str(exc))
        except Exception:
            logger.exception("Contact store failed while appending a row")
            return _error(
                "store_unavailable",
                "The contact could not be saved. Nothing was deleted.",
            )
        if not inserted:
            return _error(
                "duplicate_email",
                (
                    f"A contact with the email {contact['email']} already exists. "
                    "This server cannot update that row. "
                    + DELETES_BLOCKED
                ),
            )
        logger.info("Appended a contact")
        return {"ok": True, "contact": contact, "safety": DELETES_BLOCKED}


def _error(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": code, "message": message, "safety": DELETES_BLOCKED}
