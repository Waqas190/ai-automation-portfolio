#!/usr/bin/env python3
"""Lead follow-up automation for a fictional UAE estate agency demo.

Normalises enquiries from website forms, WhatsApp-style messages, and Instagram
DMs; deduplicates; scores; assigns an agent; drafts a first reply; and builds a
day-0 / day-2 / day-5 follow-up schedule with overdue alerts.

Sample data only — Palm Grove Properties is fictional.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent
SAMPLE_DIR = ROOT / "sample_data"
DEFAULT_OUTDIR = ROOT / "output"

PHONE_RE = re.compile(r"[^\d+]")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

HOT_KEYWORDS = (
    "urgent",
    "asap",
    "today",
    "this week",
    "viewing",
    "budget",
    "ready to move",
    "cash buyer",
    "mortgage approved",
    "investor",
)
WARM_KEYWORDS = (
    "interested",
    "looking",
    "rent",
    "buy",
    "villa",
    "apartment",
    "studio",
    "price",
    "available",
)

AGENTS = (
    {"id": "agent_sara", "name": "Sara Al Maktoum", "focus": "sales"},
    {"id": "agent_omar", "name": "Omar Haddad", "focus": "rentals"},
    {"id": "agent_leila", "name": "Leila Farouk", "focus": "general"},
)


@dataclass
class Enquiry:
    source: str
    raw_id: str
    name: str
    email: str
    phone: str
    message: str
    received_at: str
    interest: str = ""
    language: str = "en"


@dataclass
class LeadRow:
    lead_id: str
    name: str
    email: str
    phone: str
    source: str
    sources_merged: str
    interest: str
    message: str
    received_at: str
    score: int
    priority: str
    assigned_agent_id: str
    assigned_agent_name: str
    draft_reply: str
    followup_day0: str
    followup_day2: str
    followup_day5: str
    overdue_alerts: str
    duplicate_of: str = ""
    status: str = "new"
    notes: str = ""


@dataclass
class PipelineResult:
    leads: list[LeadRow] = field(default_factory=list)
    duplicates_skipped: int = 0
    source_counts: dict[str, int] = field(default_factory=dict)
    priority_counts: dict[str, int] = field(default_factory=dict)


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def normalise_phone(value: Any) -> str:
    raw = _clean_text(value)
    if not raw:
        return ""
    digits = PHONE_RE.sub("", raw)
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    if digits.startswith("971") and not digits.startswith("+"):
        digits = "+" + digits
    if digits.startswith("05") and len(re.sub(r"\D", "", digits)) == 10:
        digits = "+971" + digits[1:]
    return digits


def normalise_email(value: Any) -> str:
    email = _clean_text(value).lower()
    if email and not EMAIL_RE.match(email):
        return email  # keep for visibility; scoring will penalise
    return email


def parse_timestamp(value: Any, fallback: datetime | None = None) -> datetime:
    text = _clean_text(value)
    if not text:
        return fallback or datetime(2026, 3, 10, 9, 0, tzinfo=timezone.utc)
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
    ):
        try:
            normalised = text.replace("Z", "+0000") if text.endswith("Z") and "%z" in fmt else text
            if text.endswith("Z") and fmt.endswith("Z"):
                return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
            dt = datetime.strptime(normalised.replace("+00:00", "+0000"), fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return fallback or datetime(2026, 3, 10, 9, 0, tzinfo=timezone.utc)


def load_website_forms(path: Path) -> list[Enquiry]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("enquiries", [])
    out: list[Enquiry] = []
    for item in rows:
        out.append(
            Enquiry(
                source="website_form",
                raw_id=_clean_text(item.get("id") or item.get("form_id") or f"web_{len(out)+1}"),
                name=_clean_text(item.get("full_name") or item.get("name")),
                email=normalise_email(item.get("email")),
                phone=normalise_phone(item.get("phone") or item.get("phone_number")),
                message=_clean_text(item.get("message") or item.get("notes")),
                received_at=parse_timestamp(item.get("submitted_at") or item.get("created_at")).isoformat(),
                interest=_clean_text(item.get("interest") or item.get("property_interest")),
                language=_clean_text(item.get("language") or "en").lower()[:2] or "en",
            )
        )
    return out


def load_whatsapp_messages(path: Path) -> list[Enquiry]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("messages", [])
    out: list[Enquiry] = []
    for item in rows:
        out.append(
            Enquiry(
                source="whatsapp",
                raw_id=_clean_text(item.get("message_id") or item.get("id") or f"wa_{len(out)+1}"),
                name=_clean_text(item.get("profile_name") or item.get("name")),
                email=normalise_email(item.get("email")),
                phone=normalise_phone(item.get("from") or item.get("phone")),
                message=_clean_text(item.get("text") or item.get("body")),
                received_at=parse_timestamp(item.get("timestamp") or item.get("received_at")).isoformat(),
                interest=_clean_text(item.get("interest")),
                language=_clean_text(item.get("language") or "en").lower()[:2] or "en",
            )
        )
    return out


def load_instagram_dms(path: Path) -> list[Enquiry]:
    out: list[Enquiry] = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader, start=1):
            out.append(
                Enquiry(
                    source="instagram_dm",
                    raw_id=_clean_text(row.get("dm_id") or f"ig_{i}"),
                    name=_clean_text(row.get("username") or row.get("name")),
                    email=normalise_email(row.get("email")),
                    phone=normalise_phone(row.get("phone")),
                    message=_clean_text(row.get("message") or row.get("text")),
                    received_at=parse_timestamp(row.get("sent_at") or row.get("timestamp")).isoformat(),
                    interest=_clean_text(row.get("interest")),
                    language=_clean_text(row.get("language") or "en").lower()[:2] or "en",
                )
            )
    return out


def load_all_enquiries(sample_dir: Path = SAMPLE_DIR) -> list[Enquiry]:
    enquiries: list[Enquiry] = []
    enquiries.extend(load_website_forms(sample_dir / "website_forms.json"))
    enquiries.extend(load_whatsapp_messages(sample_dir / "whatsapp_messages.json"))
    enquiries.extend(load_instagram_dms(sample_dir / "instagram_dms.csv"))
    return enquiries


def dedupe_key(enquiry: Enquiry) -> str:
    if enquiry.email:
        return f"email:{enquiry.email}"
    if enquiry.phone:
        return f"phone:{enquiry.phone}"
    return f"name:{enquiry.name.lower()}|{enquiry.message[:40].lower()}"


def score_enquiry(enquiry: Enquiry) -> tuple[int, str]:
    text = f"{enquiry.message} {enquiry.interest}".lower()
    score = 20
    if enquiry.email and EMAIL_RE.match(enquiry.email):
        score += 15
    if enquiry.phone:
        score += 15
    if enquiry.name:
        score += 10
    if any(k in text for k in HOT_KEYWORDS):
        score += 35
    elif any(k in text for k in WARM_KEYWORDS):
        score += 20
    if enquiry.source == "whatsapp":
        score += 5
    if enquiry.source == "website_form":
        score += 8
    score = max(0, min(100, score))
    if score >= 75:
        priority = "hot"
    elif score >= 50:
        priority = "warm"
    else:
        priority = "cold"
    return score, priority


def choose_agent(enquiry: Enquiry, index: int) -> dict[str, str]:
    text = f"{enquiry.message} {enquiry.interest}".lower()
    if any(word in text for word in ("rent", "rental", "lease", "tenant")):
        return AGENTS[1]
    if any(word in text for word in ("buy", "purchase", "investor", "mortgage", "sale")):
        return AGENTS[0]
    return AGENTS[index % len(AGENTS)]


def draft_reply(enquiry: Enquiry, agent_name: str) -> str:
    interest = enquiry.interest or "your enquiry"
    first = enquiry.name.split()[0] if enquiry.name else "there"
    return (
        f"Hello {first}, thank you for contacting Palm Grove Properties about {interest}. "
        f"I’m {agent_name}. I can share current options and arrange a viewing that suits you. "
        f"When would be a good time for a quick call?"
    )


def followup_dates(received_at: str, as_of: date | None = None) -> tuple[str, str, str, str]:
    received = parse_timestamp(received_at).date()
    day0 = received
    day2 = received + timedelta(days=2)
    day5 = received + timedelta(days=5)
    today = as_of or date(2026, 3, 15)
    alerts: list[str] = []
    if today > day0:
        alerts.append("day0_overdue")
    if today > day2:
        alerts.append("day2_overdue")
    if today > day5:
        alerts.append("day5_overdue")
    return day0.isoformat(), day2.isoformat(), day5.isoformat(), "|".join(alerts)


def process_enquiries(
    enquiries: Iterable[Enquiry],
    *,
    as_of: date | None = None,
) -> PipelineResult:
    result = PipelineResult()
    seen: dict[str, str] = {}
    kept = 0
    for enquiry in enquiries:
        result.source_counts[enquiry.source] = result.source_counts.get(enquiry.source, 0) + 1
        key = dedupe_key(enquiry)
        if key in seen:
            result.duplicates_skipped += 1
            # Record a lightweight duplicate marker row? Skip — only count.
            continue
        score, priority = score_enquiry(enquiry)
        agent = choose_agent(enquiry, kept)
        day0, day2, day5, overdue = followup_dates(enquiry.received_at, as_of=as_of)
        lead_id = f"lead_{kept + 1:04d}"
        seen[key] = lead_id
        row = LeadRow(
            lead_id=lead_id,
            name=enquiry.name or "Unknown",
            email=enquiry.email,
            phone=enquiry.phone,
            source=enquiry.source,
            sources_merged=enquiry.source,
            interest=enquiry.interest,
            message=enquiry.message,
            received_at=enquiry.received_at,
            score=score,
            priority=priority,
            assigned_agent_id=agent["id"],
            assigned_agent_name=agent["name"],
            draft_reply=draft_reply(enquiry, agent["name"]),
            followup_day0=day0,
            followup_day2=day2,
            followup_day5=day5,
            overdue_alerts=overdue,
            status="new",
            notes="Sample demo lead — fictional",
        )
        result.leads.append(row)
        result.priority_counts[priority] = result.priority_counts.get(priority, 0) + 1
        kept += 1

    result.leads.sort(key=lambda r: (-r.score, r.received_at))
    return result


def write_csv(leads: list[LeadRow], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(leads[0]).keys()) if leads else [
        "lead_id",
        "name",
        "email",
        "phone",
        "source",
        "sources_merged",
        "interest",
        "message",
        "received_at",
        "score",
        "priority",
        "assigned_agent_id",
        "assigned_agent_name",
        "draft_reply",
        "followup_day0",
        "followup_day2",
        "followup_day5",
        "overdue_alerts",
        "duplicate_of",
        "status",
        "notes",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for lead in leads:
            writer.writerow(asdict(lead))


def write_summary(result: PipelineResult, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "business": "Palm Grove Properties (fictional demo)",
        "leads_kept": len(result.leads),
        "duplicates_skipped": result.duplicates_skipped,
        "source_counts": result.source_counts,
        "priority_counts": result.priority_counts,
        "overdue_lead_ids": [l.lead_id for l in result.leads if l.overdue_alerts],
        "disclaimer": "Sample / demo data only. Not a real client or case study.",
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def run(
    sample_dir: Path = SAMPLE_DIR,
    outdir: Path = DEFAULT_OUTDIR,
    as_of: date | None = None,
) -> PipelineResult:
    enquiries = load_all_enquiries(sample_dir)
    result = process_enquiries(enquiries, as_of=as_of)
    write_csv(result.leads, outdir / "leads.csv")
    write_summary(result, outdir / "summary.json")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Palm Grove Properties lead follow-up demo (sample data)")
    parser.add_argument("--sample-dir", type=Path, default=SAMPLE_DIR)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR)
    parser.add_argument(
        "--as-of",
        type=str,
        default="2026-03-15",
        help="ISO date used to mark overdue follow-ups (default: 2026-03-15)",
    )
    args = parser.parse_args(argv)
    as_of = date.fromisoformat(args.as_of)
    result = run(sample_dir=args.sample_dir, outdir=args.outdir, as_of=as_of)
    print(
        f"Processed {sum(result.source_counts.values())} enquiries → "
        f"{len(result.leads)} leads, {result.duplicates_skipped} duplicates skipped."
    )
    print(f"Wrote {args.outdir / 'leads.csv'} and {args.outdir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
