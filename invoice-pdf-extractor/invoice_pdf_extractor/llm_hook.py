"""Optional OpenAI-compatible LLM extraction hook (OFF by default).

Enable only when INVOICE_EXTRACTOR_LLM=1 and OPENAI_API_KEY (or
INVOICE_EXTRACTOR_API_KEY) is set. The default offline path never calls this.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from .models import ExtractedDocument, FieldValue, LineItem, money

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"


def llm_enabled() -> bool:
    flag = os.environ.get("INVOICE_EXTRACTOR_LLM", "").strip().lower()
    return flag in {"1", "true", "yes", "on"}


def _api_key() -> str | None:
    return (
        os.environ.get("INVOICE_EXTRACTOR_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or None
    )


def _base_url() -> str:
    return (
        os.environ.get("INVOICE_EXTRACTOR_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or DEFAULT_BASE_URL
    ).rstrip("/")


def _model() -> str:
    return os.environ.get("INVOICE_EXTRACTOR_MODEL") or DEFAULT_MODEL


def enrich_with_llm(doc: ExtractedDocument, text: str | None = None) -> ExtractedDocument:
    """Optionally fill missing / low-confidence fields via an OpenAI-compatible API.

    Raises RuntimeError if enabled but misconfigured. When disabled, returns doc unchanged.
    """
    if not llm_enabled():
        return doc
    key = _api_key()
    if not key:
        raise RuntimeError(
            "INVOICE_EXTRACTOR_LLM is enabled but no OPENAI_API_KEY / "
            "INVOICE_EXTRACTOR_API_KEY is set"
        )
    payload_text = text or doc.raw_text
    if not payload_text:
        return doc

    system = (
        "Extract invoice/quote fields as JSON with keys: supplier, invoice_number, "
        "invoice_date (YYYY-MM-DD), due_date (YYYY-MM-DD), currency (GBP|AUD|SGD|USD), "
        "line_items (array of {description, quantity, unit_amount, line_total}), "
        "subtotal, tax_label, tax_amount, tax_rate, total, doc_type (invoice|quote). "
        "Reply with JSON only."
    )
    body: dict[str, Any] = {
        "model": _model(),
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": payload_text[:12000]},
        ],
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        f"{_base_url()}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LLM request failed: {exc}") from exc

    try:
        content = raw["choices"][0]["message"]["content"]
        data = json.loads(content)
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"LLM response was not usable JSON: {exc}") from exc

    def set_field(attr: str, value: Any, conf: float = 0.8) -> None:
        if value in (None, ""):
            return
        current = getattr(doc, attr)
        if current is None or current.confidence < conf:
            setattr(doc, attr, FieldValue(value=value, confidence=conf, source="llm"))

    set_field("supplier", data.get("supplier"))
    set_field("invoice_number", data.get("invoice_number"))
    set_field("invoice_date", data.get("invoice_date"))
    set_field("due_date", data.get("due_date"))
    set_field("currency", data.get("currency"))
    set_field("tax_label", data.get("tax_label"))
    if data.get("doc_type") in {"invoice", "quote"}:
        doc.doc_type = data["doc_type"]
    for attr, key in (
        ("subtotal", "subtotal"),
        ("tax_amount", "tax_amount"),
        ("tax_rate", "tax_rate"),
        ("total", "total"),
    ):
        parsed = money(data.get(key))
        if parsed is not None:
            set_field(attr, parsed)

    if isinstance(data.get("line_items"), list) and (
        not doc.line_items
        or min((i.confidence for i in doc.line_items), default=0) < 0.7
    ):
        rebuilt: list[LineItem] = []
        for raw_item in data["line_items"]:
            rebuilt.append(
                LineItem(
                    description=str(raw_item.get("description", "")),
                    quantity=float(raw_item.get("quantity", 0) or 0),
                    unit_amount=float(money(raw_item.get("unit_amount")) or 0),
                    line_total=float(money(raw_item.get("line_total")) or 0),
                    confidence=0.8,
                )
            )
        if rebuilt:
            doc.line_items = rebuilt
    return doc
