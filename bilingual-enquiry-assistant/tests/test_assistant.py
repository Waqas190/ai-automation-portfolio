"""Offline tests for the Sand & Sea bilingual enquiry assistant."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from assistant import (
    answer_query,
    detect_language,
    load_knowledge_base,
    normalise_text,
    optional_llm_complete,
    retrieve,
    run_scripted,
    tokenize,
)

ROOT = Path(__file__).resolve().parents[1]
KB_PATH = ROOT / "sample_data" / "knowledge_base.json"
QUESTIONS_PATH = ROOT / "sample_data" / "sample_questions.json"


@pytest.fixture(scope="module")
def kb() -> dict:
    return load_knowledge_base(KB_PATH)


def test_knowledge_base_has_bilingual_entries(kb: dict) -> None:
    assert kb["business"]["name"] == "Sand & Sea Car Hire"
    assert "fictional" in kb["disclaimer"].lower() or "sample" in kb["disclaimer"].lower()
    assert len(kb["entries"]) >= 8
    for entry in kb["entries"]:
        assert entry["answer_en"].strip()
        assert entry["answer_ar"].strip()
        assert entry["question_en"].strip()
        assert entry["question_ar"].strip()


def test_detect_language_english_and_arabic() -> None:
    assert detect_language("How much is an economy car?") == "en"
    assert detect_language("كم سعر السيارة الاقتصادية؟") == "ar"
    assert detect_language("SUV price سعر") == "ar" or detect_language("SUV price سعر") in {"ar", "en"}


def test_normalise_and_tokenize() -> None:
    assert "economy" in tokenize("Economy-car prices?")
    assert normalise_text("  Hello,  WORLD! ") == "hello world"


def test_retrieve_prices_economy(kb: dict) -> None:
    hits = retrieve("economy car daily price AED", kb)
    assert hits
    assert hits[0].id == "prices_economy"
    assert hits[0].score >= 0.35


def test_retrieve_arabic_airport(kb: dict) -> None:
    hits = retrieve("هل يمكنكم استقبالي في المطار؟", kb)
    assert hits
    assert hits[0].id == "airport"


def test_answer_english_documents(kb: dict) -> None:
    reply = answer_query("Which documents do I need to rent?", kb, language="en")
    assert reply.intent in {"documents", "faq"}
    assert reply.matched_id == "documents"
    assert "licence" in reply.answer.lower() or "license" in reply.answer.lower()
    assert reply.used_llm is False
    assert reply.confidence > 0


def test_answer_arabic_cancellation(kb: dict) -> None:
    reply = answer_query("ما سياسة الإلغاء؟", kb)
    assert reply.language == "ar"
    assert reply.matched_id == "cancellation"
    assert "24" in reply.answer or "إلغاء" in reply.answer or "الغاء" in reply.answer


def test_answer_arabic_suv_price(kb: dict) -> None:
    reply = answer_query("كم سعر السيارة الرباعية لليوم؟", kb)
    assert reply.language == "ar"
    assert reply.matched_id == "prices_suv"
    assert "280" in reply.answer


def test_unknown_question_says_so(kb: dict) -> None:
    reply = answer_query("What is the weather on Mars?", kb, language="en")
    assert reply.intent == "unknown"
    assert reply.matched_id is None
    assert "do not have" in reply.answer.lower() or "sorry" in reply.answer.lower()


def test_handoff_to_human(kb: dict) -> None:
    reply = answer_query("Can I speak to a human agent please?", kb, language="en")
    assert reply.intent == "handoff"
    assert "team member" in reply.answer.lower() or "staff" in reply.answer.lower()


def test_empty_query(kb: dict) -> None:
    reply = answer_query("   ", kb, language="en")
    assert reply.intent == "empty"
    assert reply.confidence == 0


def test_llm_hook_disabled_by_default(kb: dict) -> None:
    assert optional_llm_complete("hello", enabled=False) is None
    with pytest.raises(RuntimeError):
        optional_llm_complete("hello", enabled=True, client=None)

    called = {"n": 0}

    def fake_client(prompt: str) -> str:
        called["n"] += 1
        return "llm says hi"

    # Even with a client available, answer_query keeps use_llm False by default.
    reply = answer_query("totally unrelated cosmic banana query", kb, language="en")
    assert reply.used_llm is False
    assert called["n"] == 0

    llm_reply = answer_query(
        "totally unrelated cosmic banana query",
        kb,
        language="en",
        use_llm=True,
        llm_client=fake_client,
    )
    assert llm_reply.used_llm is True
    assert llm_reply.answer == "llm says hi"
    assert called["n"] == 1


def test_scripted_batch_runs(kb: dict) -> None:
    results = run_scripted(QUESTIONS_PATH, KB_PATH)
    assert len(results) == 8
    known = [r for r in results if r["intent"] not in {"unknown", "handoff"}]
    assert len(known) >= 5
    assert any(r["language"] == "ar" for r in results)


def test_hotel_delivery_intent(kb: dict) -> None:
    reply = answer_query("Do you deliver to hotels in Dubai Marina?", kb)
    assert reply.matched_id == "delivery"
    assert "40" in reply.answer
