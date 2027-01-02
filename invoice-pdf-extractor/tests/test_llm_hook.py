from __future__ import annotations

import pytest

from invoice_pdf_extractor.llm_hook import enrich_with_llm, llm_enabled
from invoice_pdf_extractor.models import ExtractedDocument, FieldValue


def test_enrich_noop_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("INVOICE_EXTRACTOR_LLM", raising=False)
    doc = ExtractedDocument(
        source_path="x.pdf",
        supplier=FieldValue("Acme", 0.9),
        raw_text="Supplier: Acme\nTotal: 10",
    )
    out = enrich_with_llm(doc)
    assert out.supplier and out.supplier.source == "regex"


def test_enrich_requires_key_when_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICE_EXTRACTOR_LLM", "1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("INVOICE_EXTRACTOR_API_KEY", raising=False)
    assert llm_enabled() is True
    doc = ExtractedDocument(source_path="x.pdf", raw_text="hello")
    with pytest.raises(RuntimeError, match="API_KEY"):
        enrich_with_llm(doc)
