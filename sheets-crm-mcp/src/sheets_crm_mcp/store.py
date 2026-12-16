"""Contact storage: a CSV file for the demo, or a Google Sheet for a real key.

Both stores implement the same two operations the tools need: list, and
append-if-the-email-is-new. There is no update method and no delete method.
"""

from __future__ import annotations

import csv
import logging
import threading
from pathlib import Path
from typing import Protocol

from sheets_crm_mcp.config import Settings
from sheets_crm_mcp.validation import COLUMNS, Contact

logger = logging.getLogger(__name__)


class SheetLayoutError(Exception):
    """The worksheet exists but row 1 is not the expected header."""


class ContactStore(Protocol):
    def list_contacts(self) -> list[Contact]:
        """Return every contact row. Does not create, edit, or remove rows."""

    def add_if_absent(self, contact: Contact) -> bool:
        """Append the contact. Return False when the email is already present."""


def _blank_contact() -> Contact:
    return {column: "" for column in COLUMNS}  # type: ignore[misc]


def _row_to_contact(raw: dict[str, object]) -> Contact | None:
    lowered = {
        str(key).strip().lower(): "" if value is None else str(value).strip()
        for key, value in raw.items()
    }
    contact: Contact = {column: lowered.get(column, "") for column in COLUMNS}  # type: ignore[misc]
    if not any(contact.values()):
        return None
    return contact


class CsvContactStore:
    """A UTF-8 CSV with the header row name,email,company,phone,notes.

    Writes are atomic (temp file, then replace) and serialised with a lock
    so two overlapping adds in one process cannot corrupt the file or both
    pass the duplicate check.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def list_contacts(self) -> list[Contact]:
        with self._lock:
            return self._read()

    def add_if_absent(self, contact: Contact) -> bool:
        with self._lock:
            rows = self._read()
            email = contact["email"].lower()
            if any(row["email"].lower() == email for row in rows):
                return False
            rows.append(contact)
            self._write(rows)
            return True

    def _read(self) -> list[Contact]:
        if not self.path.exists() or self.path.stat().st_size == 0:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write([])
            return []
        with self.path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            contacts: list[Contact] = []
            for raw in reader:
                contact = _row_to_contact(raw)
                if contact is not None:
                    contacts.append(contact)
            return contacts

    def _write(self, contacts: list[Contact]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        with temporary.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(COLUMNS), extrasaction="ignore")
            writer.writeheader()
            for contact in contacts:
                writer.writerow({column: contact.get(column, "") for column in COLUMNS})
        temporary.replace(self.path)


class SheetsContactStore:
    """Google Sheets backend. The worksheet object is injected so tests can pass a fake.

    Credentials are loaded only in from_settings(), from environment variables.
    """

    def __init__(self, worksheet: object) -> None:
        self._ws = worksheet
        self._lock = threading.Lock()

    @classmethod
    def from_settings(cls, settings: Settings) -> SheetsContactStore:
        if not settings.spreadsheet_id:
            raise RuntimeError(
                "CRM_MODE=sheets requires SPREADSHEET_ID. "
                "It is the long id in the sheet URL, between /d/ and /edit."
            )
        info = _service_account_info()
        # Imported here so mock mode does not need a network or a key.
        import gspread
        from google.oauth2.service_account import Credentials

        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        credentials = Credentials.from_service_account_info(info, scopes=scopes)
        client = gspread.authorize(credentials)
        spreadsheet = client.open_by_key(settings.spreadsheet_id)
        try:
            worksheet = spreadsheet.worksheet(settings.sheet_name)
        except gspread.WorksheetNotFound as exc:
            raise RuntimeError(
                f"The spreadsheet has no worksheet named '{settings.sheet_name}'. "
                "Create that tab, or set SHEET_NAME to the tab you already have. "
                "Row 1 must be: " + ",".join(COLUMNS)
            ) from exc
        # Log the service-account email only. Never log the private key.
        email = str(info.get("client_email", ""))
        logger.info("Connected to Google Sheet %s as %s", settings.spreadsheet_id, email)
        return cls(worksheet)

    def list_contacts(self) -> list[Contact]:
        with self._lock:
            self._ensure_header()
            return self._records()

    def add_if_absent(self, contact: Contact) -> bool:
        with self._lock:
            headers = self._ensure_header()
            email = contact["email"].lower()
            if any(row["email"].lower() == email for row in self._records()):
                return False
            values = [contact.get(header, "") for header in headers]
            from gspread.utils import ValueInputOption

            # RAW keeps phone numbers as text. USER_ENTERED would turn them into numbers.
            self._ws.append_row(values, value_input_option=ValueInputOption.raw)  # type: ignore[attr-defined]
            return True

    def _ensure_header(self) -> list[str]:
        raw = [str(cell).strip() for cell in self._ws.row_values(1)]  # type: ignore[attr-defined]
        headers = [cell.lower() for cell in raw]
        if not any(headers):
            self._ws.update([list(COLUMNS)], "A1:E1")  # type: ignore[attr-defined]
            return list(COLUMNS)
        missing = [column for column in COLUMNS if column not in headers]
        if missing:
            raise SheetLayoutError(
                "The sheet header is missing "
                + ", ".join(missing)
                + ". Row 1 must be: "
                + ",".join(COLUMNS)
                + ". This server will not rewrite a header that already has values."
            )
        return headers

    def _records(self) -> list[Contact]:
        contacts: list[Contact] = []
        for raw in self._ws.get_all_records():  # type: ignore[attr-defined]
            contact = _row_to_contact(raw)
            if contact is not None:
                contacts.append(contact)
        return contacts


def _service_account_info() -> dict[str, object]:
    """Load a service-account JSON from the environment. Do not print it."""
    import json
    import os

    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "GOOGLE_SERVICE_ACCOUNT_JSON is set but is not valid JSON. "
                "Paste the whole key file, or unset it and use GOOGLE_APPLICATION_CREDENTIALS."
            ) from exc
    elif path:
        try:
            with open(path, encoding="utf-8") as handle:
                parsed = json.load(handle)
        except OSError as exc:
            raise RuntimeError(
                "GOOGLE_APPLICATION_CREDENTIALS does not point at a readable key file."
            ) from exc
    else:
        raise RuntimeError(
            "Google Sheets mode needs credentials in GOOGLE_SERVICE_ACCOUNT_JSON "
            "(the JSON text itself, for a host's secret store) or "
            "GOOGLE_APPLICATION_CREDENTIALS (a path to the key file). "
            "Neither is set. For a local demo without Google, use CRM_MODE=mock."
        )
    if not isinstance(parsed, dict) or "client_email" not in parsed or "private_key" not in parsed:
        raise RuntimeError(
            "The service-account JSON is missing client_email or private_key. "
            "Download a new key from Google Cloud, and do not commit it."
        )
    return parsed


def build_store(settings: Settings) -> ContactStore:
    if settings.mode == "mock":
        logger.info("CRM mock mode, CSV at %s", settings.csv_path)
        return CsvContactStore(settings.csv_path)
    if settings.mode == "sheets":
        return SheetsContactStore.from_settings(settings)
    raise RuntimeError(f"Unknown CRM_MODE '{settings.mode}'.")
