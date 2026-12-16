"""Field checks for new contacts. Kept separate from the sheet I/O."""

from __future__ import annotations

import re
from typing import TypedDict

# A practical address check: one @, a dotted domain, and a letter TLD of 2+.
# This is not a full RFC parser. It rejects the shapes that usually mean a typo.
_EMAIL_RE = re.compile(
    r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?)+$"
)
_PHONE_RE = re.compile(r"^[0-9+().\-\s]{3,40}$")

COLUMNS: tuple[str, ...] = ("name", "email", "company", "phone", "notes")


class Contact(TypedDict):
    name: str
    email: str
    company: str
    phone: str
    notes: str


class FieldError(TypedDict):
    code: str
    message: str


def _clean(value: str) -> str:
    """Collapse whitespace and reject control characters."""
    cleaned = " ".join(value.split())
    if any(ord(char) < 32 for char in cleaned):
        raise ValueError("control character")
    return cleaned


def valid_email(value: str) -> bool:
    if not value or len(value) > 254 or not _EMAIL_RE.fullmatch(value):
        return False
    tld = value.rsplit(".", 1)[-1]
    return len(tld) >= 2 and tld.isalpha()


def valid_phone(value: str) -> bool:
    if value == "":
        return True
    digits = sum(char.isdigit() for char in value)
    return _PHONE_RE.fullmatch(value) is not None and 3 <= digits <= 20


def validate_contact(
    name: str,
    email: str,
    company: str = "",
    phone: str = "",
    notes: str = "",
) -> tuple[Contact | None, FieldError | None]:
    """Return a normalised contact, or one error describing the first problem."""
    try:
        cleaned_name = _clean(name)
        cleaned_email = _clean(email).lower()
        cleaned_company = _clean(company)
        cleaned_phone = _clean(phone)
        cleaned_notes = _clean(notes)
    except ValueError:
        return None, {
            "code": "invalid_text",
            "message": "Contact fields cannot contain line breaks or other control characters.",
        }

    if not cleaned_name or len(cleaned_name) > 120:
        return None, {
            "code": "invalid_name",
            "message": "A contact needs a name of 1 to 120 characters.",
        }
    if not valid_email(cleaned_email):
        return None, {
            "code": "invalid_email",
            "message": (
                f"'{email.strip()}' is not a usable email address. "
                "Use a normal address such as name@company.example."
            ),
        }
    if len(cleaned_company) > 160:
        return None, {
            "code": "invalid_company",
            "message": "Company must be 160 characters or fewer.",
        }
    if not valid_phone(cleaned_phone):
        return None, {
            "code": "invalid_phone",
            "message": "Phone must be empty or 3 to 20 digits, with spaces, +, parentheses, or hyphens only.",
        }
    if len(cleaned_notes) > 2000:
        return None, {
            "code": "invalid_notes",
            "message": "Notes must be 2000 characters or fewer.",
        }

    contact: Contact = {
        "name": cleaned_name,
        "email": cleaned_email,
        "company": cleaned_company,
        "phone": cleaned_phone,
        "notes": cleaned_notes,
    }
    return contact, None
