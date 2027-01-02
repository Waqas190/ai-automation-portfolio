"""Load multi-channel sample / import payloads into Enquiry objects."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .models import Enquiry
from .normalise import (
    clean_text,
    infer_region,
    normalise_email,
    normalise_phone,
    parse_timestamp,
)


def _enquiry_from_mapping(item: dict[str, Any], *, source: str, index: int) -> Enquiry:
    region_hint = clean_text(item.get("region") or item.get("country") or "")
    raw_phone = item.get("phone") or item.get("phone_number") or item.get("from") or ""
    phone = normalise_phone(raw_phone, region_hint=region_hint)
    region = infer_region(phone, explicit=region_hint, source_hint=clean_text(item.get("market") or ""))
    if not phone and region_hint:
        phone = normalise_phone(raw_phone, region_hint=region_hint)

    name = clean_text(
        item.get("full_name")
        or item.get("name")
        or item.get("profile_name")
        or item.get("username")
        or ""
    )
    return Enquiry(
        source=source,
        raw_id=clean_text(
            item.get("id")
            or item.get("lead_id")
            or item.get("leadgen_id")
            or item.get("message_id")
            or item.get("form_id")
            or f"{source}_{index}"
        ),
        name=name,
        email=normalise_email(item.get("email")),
        phone=phone,
        message=clean_text(item.get("message") or item.get("text") or item.get("body") or item.get("notes")),
        received_at=parse_timestamp(
            item.get("submitted_at")
            or item.get("received_at")
            or item.get("timestamp")
            or item.get("created_time")
            or item.get("created_at")
            or item.get("sent_at")
        ).isoformat(),
        interest=clean_text(item.get("interest") or item.get("service") or item.get("job_type")),
        company=clean_text(item.get("company") or item.get("business")),
        region=region,
        channel_meta={
            k: v
            for k, v in item.items()
            if k
            in {
                "form_id",
                "page_id",
                "ad_id",
                "campaign",
                "subject",
                "thread_id",
            }
        },
    )


def _rows_from_json(path: Path, list_keys: tuple[str, ...]) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    for key in list_keys:
        if isinstance(data.get(key), list):
            return data[key]
    return []


def load_website_forms(path: Path) -> list[Enquiry]:
    rows = _rows_from_json(path, ("enquiries", "leads", "forms"))
    return [_enquiry_from_mapping(item, source="website_form", index=i) for i, item in enumerate(rows, 1)]


def load_email_enquiries(path: Path) -> list[Enquiry]:
    rows = _rows_from_json(path, ("emails", "enquiries", "messages"))
    return [_enquiry_from_mapping(item, source="email", index=i) for i, item in enumerate(rows, 1)]


def load_whatsapp_messages(path: Path) -> list[Enquiry]:
    rows = _rows_from_json(path, ("messages", "enquiries"))
    return [_enquiry_from_mapping(item, source="whatsapp", index=i) for i, item in enumerate(rows, 1)]


def load_meta_lead_ads(path: Path) -> list[Enquiry]:
    """Facebook / Instagram lead ads — supports flat and field_data shapes."""
    rows = _rows_from_json(path, ("leads", "enquiries"))
    out: list[Enquiry] = []
    for i, item in enumerate(rows, 1):
        if isinstance(item.get("field_data"), list):
            flat: dict[str, Any] = {
                "leadgen_id": item.get("leadgen_id") or item.get("lead_id"),
                "created_time": item.get("created_time"),
                "form_id": item.get("form_id"),
                "page_id": item.get("page_id"),
                "region": item.get("region"),
                "source": "meta_lead_ads",
            }
            for field in item["field_data"]:
                name = clean_text(field.get("name")).lower()
                values = field.get("values") or field.get("value") or []
                value = values[0] if isinstance(values, list) and values else values
                flat[name] = value
            # Map common Meta field names
            if "full_name" not in flat and "name" in flat:
                flat["full_name"] = flat["name"]
            if "phone" not in flat and "phone_number" in flat:
                flat["phone"] = flat["phone_number"]
            out.append(_enquiry_from_mapping(flat, source="meta_lead_ads", index=i))
        else:
            item = dict(item)
            item.setdefault("source", "meta_lead_ads")
            out.append(_enquiry_from_mapping(item, source="meta_lead_ads", index=i))
    return out


def load_csv_enquiries(path: Path, *, default_source: str = "csv_import") -> list[Enquiry]:
    out: list[Enquiry] = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader, start=1):
            source = clean_text(row.get("source")) or default_source
            out.append(_enquiry_from_mapping(row, source=source, index=i))
    return out


def load_all_enquiries(sample_dir: Path) -> list[Enquiry]:
    enquiries: list[Enquiry] = []
    mapping = {
        "website_forms.json": load_website_forms,
        "email_enquiries.json": load_email_enquiries,
        "whatsapp_messages.json": load_whatsapp_messages,
        "meta_lead_ads.json": load_meta_lead_ads,
    }
    for name, loader in mapping.items():
        path = sample_dir / name
        if path.exists():
            enquiries.extend(loader(path))
    return enquiries


def _flatten_meta_field_data(item: dict[str, Any]) -> dict[str, Any]:
    flat: dict[str, Any] = {
        "leadgen_id": item.get("leadgen_id") or item.get("lead_id"),
        "created_time": item.get("created_time"),
        "form_id": item.get("form_id"),
        "page_id": item.get("page_id"),
        "region": item.get("region"),
        "source": clean_text(item.get("source")) or "meta_lead_ads",
    }
    for field in item.get("field_data") or []:
        name = clean_text(field.get("name")).lower()
        values = field.get("values") or field.get("value") or []
        value = values[0] if isinstance(values, list) and values else values
        flat[name] = value
    if "full_name" not in flat and "name" in flat:
        flat["full_name"] = flat["name"]
    if "phone" not in flat and "phone_number" in flat:
        flat["phone"] = flat["phone_number"]
    return flat


def enquiries_from_dicts(rows: list[dict[str, Any]]) -> list[Enquiry]:
    """Accept pasted JSON / form rows for CLI and tests."""
    out: list[Enquiry] = []
    for i, row in enumerate(rows, 1):
        if isinstance(row.get("field_data"), list):
            flat = _flatten_meta_field_data(row)
            out.append(_enquiry_from_mapping(flat, source="meta_lead_ads", index=i))
            continue
        source = clean_text(row.get("source")) or "manual"
        out.append(_enquiry_from_mapping(row, source=source, index=i))
    return out
