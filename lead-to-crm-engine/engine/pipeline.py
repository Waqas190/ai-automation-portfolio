"""End-to-end lead processing pipeline."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Iterable

from .adapters.alerts import AlertAdapter
from .adapters.hubspot import HubSpotAdapter
from .adapters.sheets import GoogleSheetsAdapter
from .dead_letter import DeadLetterQueue
from .dedupe import dedupe_key, idempotency_key
from .idempotency import IdempotencyStore
from .loaders import load_all_enquiries
from .models import Enquiry, LeadRecord, PipelineResult
from .reply import draft_reply
from .route import choose_owner
from .schedule import followup_dates
from .score import score_enquiry

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "sample_data"
DEFAULT_OUTDIR = ROOT / "output"


def process_enquiries(
    enquiries: Iterable[Enquiry],
    *,
    as_of: date | None = None,
    push: bool = True,
    dry_run: bool | None = None,
    idempotency_path: Path | None = None,
    dead_letter_path: Path | None = None,
    sheets: GoogleSheetsAdapter | None = None,
    hubspot: HubSpotAdapter | None = None,
    alerts: AlertAdapter | None = None,
) -> PipelineResult:
    result = PipelineResult()
    seen: dict[str, str] = {}
    store = IdempotencyStore(idempotency_path)
    dlq = DeadLetterQueue(dead_letter_path)
    sheets = sheets or GoogleSheetsAdapter(dry_run=dry_run, idempotency=store)
    hubspot = hubspot or HubSpotAdapter(dry_run=dry_run, idempotency=store)
    alerts = alerts or AlertAdapter(dry_run=dry_run)

    kept = 0
    for enquiry in enquiries:
        result.source_counts[enquiry.source] = result.source_counts.get(enquiry.source, 0) + 1
        key = dedupe_key(enquiry)
        if key in seen:
            result.duplicates_skipped += 1
            continue

        score, priority = score_enquiry(enquiry)
        owner = choose_owner(enquiry, kept)
        day0, day2, day5, overdue = followup_dates(enquiry.received_at, as_of=as_of)
        lead_id = f"lead_{kept + 1:04d}"
        seen[key] = lead_id
        record = LeadRecord(
            lead_id=lead_id,
            idempotency_key=idempotency_key(enquiry),
            name=enquiry.name or "Unknown",
            email=enquiry.email,
            phone=enquiry.phone,
            source=enquiry.source,
            sources_merged=enquiry.source,
            interest=enquiry.interest,
            company=enquiry.company,
            region=enquiry.region,
            message=enquiry.message,
            received_at=enquiry.received_at,
            score=score,
            priority=priority,
            assigned_owner_id=owner["id"],
            assigned_owner_name=owner["name"],
            draft_reply=draft_reply(enquiry, owner["name"]),
            followup_day0=day0,
            followup_day2=day2,
            followup_day5=day5,
            overdue_alerts=overdue,
            status="new",
            notes="Invented example data — Cedar & Key Home Services demo",
        )

        if overdue:
            alert_msg = (
                f"Overdue follow-up for {record.name} ({record.lead_id}): {overdue}"
            )
            alerts.send(alert_msg)
            result.alerts.append(alert_msg)

        if push:
            sheet_result = sheets.push(record)
            result.push_results.append(sheet_result)
            record.sheets_push = "ok" if sheet_result.ok else "failed"
            if not sheet_result.ok:
                entry = dlq.add(
                    adapter="google_sheets",
                    lead_id=record.lead_id,
                    reason=sheet_result.detail,
                    payload=record.to_dict(),
                )
                result.dead_letters.append(entry)
                fail_alert = f"Sheets push failed for {record.lead_id}: {sheet_result.detail}"
                alerts.send(fail_alert)
                result.alerts.append(fail_alert)

            hs_result = hubspot.push(record)
            result.push_results.append(hs_result)
            record.hubspot_push = "ok" if hs_result.ok else "failed"
            if not hs_result.ok:
                entry = dlq.add(
                    adapter="hubspot",
                    lead_id=record.lead_id,
                    reason=hs_result.detail,
                    payload=record.to_dict(),
                )
                result.dead_letters.append(entry)
                fail_alert = f"HubSpot push failed for {record.lead_id}: {hs_result.detail}"
                alerts.send(fail_alert)
                result.alerts.append(fail_alert)
        else:
            record.sheets_push = "skipped"
            record.hubspot_push = "skipped"

        result.leads.append(record)
        result.priority_counts[priority] = result.priority_counts.get(priority, 0) + 1
        kept += 1

    result.leads.sort(key=lambda r: (-r.score, r.received_at))
    result.dead_letters = list(dlq.entries)
    return result


def write_csv(leads: list[LeadRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(leads[0]).keys()) if leads else [
        "lead_id",
        "idempotency_key",
        "name",
        "email",
        "phone",
        "source",
        "score",
        "priority",
        "assigned_owner_name",
        "followup_day0",
        "followup_day2",
        "followup_day5",
        "overdue_alerts",
        "draft_reply",
        "sheets_push",
        "hubspot_push",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for lead in leads:
            writer.writerow(asdict(lead))


def write_summary(result: PipelineResult, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "business": "Cedar & Key Home Services (invented example)",
        "leads_kept": len(result.leads),
        "duplicates_skipped": result.duplicates_skipped,
        "source_counts": result.source_counts,
        "priority_counts": result.priority_counts,
        "overdue_lead_ids": [l.lead_id for l in result.leads if l.overdue_alerts],
        "push_ok": sum(1 for p in result.push_results if p.ok),
        "push_failed": sum(1 for p in result.push_results if not p.ok),
        "dead_letter_count": len(result.dead_letters),
        "alerts": result.alerts,
        "disclaimer": "Invented example data only. Not a real client or case study.",
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def run_pipeline(
    sample_dir: Path = SAMPLE_DIR,
    outdir: Path = DEFAULT_OUTDIR,
    as_of: date | None = None,
    *,
    push: bool = True,
    dry_run: bool | None = None,
) -> PipelineResult:
    enquiries = load_all_enquiries(sample_dir)
    idem_path = outdir / "idempotency.json"
    dlq_path = outdir / "dead_letters.json"
    result = process_enquiries(
        enquiries,
        as_of=as_of,
        push=push,
        dry_run=dry_run,
        idempotency_path=idem_path,
        dead_letter_path=dlq_path,
    )
    write_csv(result.leads, outdir / "leads.csv")
    write_summary(result, outdir / "summary.json")
    return result
