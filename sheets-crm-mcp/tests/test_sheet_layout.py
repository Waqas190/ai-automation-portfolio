"""Sheet-layout behaviour with an in-memory worksheet. No Google credentials."""

from __future__ import annotations

import pytest

from sheets_crm_mcp.service import ContactService
from sheets_crm_mcp.store import SheetLayoutError, SheetsContactStore
from sheets_crm_mcp.validation import COLUMNS, Contact


class FakeWorksheet:
    def __init__(self, rows: list[list[str]] | None = None) -> None:
        self.rows: list[list[str]] = rows if rows is not None else []

    def row_values(self, index: int) -> list[str]:
        if index < 1 or index > len(self.rows):
            return []
        return list(self.rows[index - 1])

    def update(self, values, range_name=None, **kwargs) -> None:
        if not self.rows:
            self.rows.append([])
        self.rows[0] = [str(cell) for cell in values[0]]

    def get_all_records(self, **kwargs):
        if not self.rows:
            return []
        headers = self.rows[0]
        records = []
        for row in self.rows[1:]:
            padded = list(row) + [""] * (len(headers) - len(row))
            records.append(dict(zip(headers, padded[: len(headers)], strict=False)))
        return records

    def append_row(self, values, **kwargs) -> None:
        self.rows.append([str(cell) for cell in values])


def _contact() -> Contact:
    return {
        "name": "Jonah Hale",
        "email": "jonah@hale.example",
        "company": "Hale Ceramics",
        "phone": "020 7946 0123",
        "notes": "New row",
    }


def test_empty_sheet_gets_a_header_and_then_a_row() -> None:
    worksheet = FakeWorksheet()
    store = SheetsContactStore(worksheet)
    assert store.add_if_absent(_contact()) is True
    assert worksheet.rows[0] == list(COLUMNS)
    listed = store.list_contacts()
    assert listed == [_contact()]
    assert store.add_if_absent(_contact()) is False
    assert len(worksheet.rows) == 2


def test_reordered_headers_are_written_back_in_sheet_order() -> None:
    worksheet = FakeWorksheet([["email", "name", "notes", "phone", "company"]])
    store = SheetsContactStore(worksheet)
    assert store.add_if_absent(_contact()) is True
    assert worksheet.rows[1] == [
        "jonah@hale.example",
        "Jonah Hale",
        "New row",
        "020 7946 0123",
        "Hale Ceramics",
    ]


def test_missing_header_is_rejected_without_writing() -> None:
    worksheet = FakeWorksheet([["name", "email"]])
    store = SheetsContactStore(worksheet)
    with pytest.raises(SheetLayoutError):
        store.list_contacts()
    # The service turns that into a tool error instead of a stack trace.
    result = ContactService(store).add("Jonah Hale", "jonah@hale.example")
    assert result["ok"] is False
    assert result["error"] == "sheet_layout"
    assert worksheet.rows == [["name", "email"]]
