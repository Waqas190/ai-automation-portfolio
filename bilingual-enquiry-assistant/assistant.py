#!/usr/bin/env python3
"""Bilingual Arabic + English enquiry assistant for a fictional Dubai car hire.

Answers FAQs, prices, and booking questions from a small offline knowledge base
using rule-based / keyword retrieval. An optional LLM hook is present but
disabled by default and never called unless explicitly enabled with credentials.

Sand & Sea Car Hire is fictional sample data only.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent
SAMPLE_DIR = ROOT / "sample_data"
DEFAULT_KB = SAMPLE_DIR / "knowledge_base.json"

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
TOKEN_RE = re.compile(r"[a-z0-9\u0600-\u06FF]+", re.IGNORECASE)

STOPWORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "am",
    "was",
    "were",
    "be",
    "to",
    "of",
    "and",
    "or",
    "in",
    "on",
    "for",
    "with",
    "do",
    "does",
    "did",
    "what",
    "which",
    "how",
    "when",
    "where",
    "who",
    "can",
    "i",
    "you",
    "we",
    "my",
    "your",
    "me",
    "please",
    "عن",
    "في",
    "من",
    "على",
    "هل",
    "ما",
    "هذا",
    "هذه",
}

# Lightweight bilingual synonym map for retrieval (demo only).
SYNONYMS: dict[str, set[str]] = {
    "price": {"price", "prices", "cost", "rate", "rates", "fee", "aed", "سعر", "اسعار", "أسعار", "تكلفة"},
    "booking": {"book", "booking", "reserve", "reservation", "حجز", "احجز", "أحجز"},
    "documents": {"document", "documents", "licence", "license", "passport", "visa", "وثائق", "رخصة", "جواز"},
    "hours": {"hour", "hours", "open", "opening", "time", "ساعات", "مواعيد", "وقت"},
    "airport": {"airport", "dxb", "terminal", "مطار"},
    "deposit": {"deposit", "security", "تأمين", "عربون"},
    "cancel": {"cancel", "cancellation", "refund", "الغاء", "إلغاء", "استرجاع"},
    "suv": {"suv", "four", "4x4", "دفع", "رباعي", "رباعية"},
    "economy": {"economy", "cheap", "small", "اقتصادي", "اقتصادية", "رخيص"},
    "delivery": {"delivery", "deliver", "drop", "hotel", "توصيل", "فندق"},
}


@dataclass
class Hit:
    id: str
    category: str
    score: float
    question_en: str
    question_ar: str
    answer_en: str
    answer_ar: str


@dataclass
class AssistantReply:
    language: str
    intent: str
    answer: str
    matched_id: str | None
    confidence: float
    sources: list[str]
    used_llm: bool = False


def detect_language(text: str) -> str:
    arabic_chars = len(ARABIC_RE.findall(text or ""))
    latin_chars = len(re.findall(r"[A-Za-z]", text or ""))
    if arabic_chars > latin_chars:
        return "ar"
    return "en"


def normalise_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.lower().strip()
    text = re.sub(r"[^\w\u0600-\u06FF\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _strip_arabic_article(token: str) -> str:
    if token.startswith("ال") and len(token) > 3:
        return token[2:]
    return token


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in TOKEN_RE.findall(normalise_text(text)):
        token = _strip_arabic_article(raw)
        if token in STOPWORDS or len(token) <= 1:
            continue
        tokens.append(token)
    return tokens


def expand_tokens(tokens: list[str]) -> set[str]:
    expanded: set[str] = set(tokens)
    for token in tokens:
        for group in SYNONYMS.values():
            if token in group:
                expanded |= group
    return expanded


def load_knowledge_base(path: Path = DEFAULT_KB) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if "entries" not in data:
        raise ValueError("knowledge base must contain an 'entries' list")
    return data


def score_entry(query_tokens: set[str], entry: dict[str, Any]) -> float:
    blob = " ".join(
        [
            entry.get("category", ""),
            entry.get("question_en", ""),
            entry.get("question_ar", ""),
            " ".join(entry.get("keywords", [])),
            entry.get("answer_en", ""),
            entry.get("answer_ar", ""),
        ]
    )
    entry_tokens = expand_tokens(tokenize(blob))
    if not query_tokens or not entry_tokens:
        return 0.0
    overlap = query_tokens & entry_tokens
    if not overlap:
        return 0.0
    # Weight keyword field hits a little higher via category/keyword presence.
    keyword_tokens = expand_tokens(tokenize(" ".join(entry.get("keywords", []))))
    bonus = 0.15 * len(overlap & keyword_tokens)
    return (len(overlap) / max(len(query_tokens), 1)) + bonus


def retrieve(query: str, kb: dict[str, Any], *, limit: int = 3) -> list[Hit]:
    tokens = expand_tokens(tokenize(query))
    scored: list[Hit] = []
    for entry in kb.get("entries", []):
        score = score_entry(tokens, entry)
        if score <= 0:
            continue
        scored.append(
            Hit(
                id=entry["id"],
                category=entry.get("category", ""),
                score=round(score, 4),
                question_en=entry.get("question_en", ""),
                question_ar=entry.get("question_ar", ""),
                answer_en=entry.get("answer_en", ""),
                answer_ar=entry.get("answer_ar", ""),
            )
        )
    scored.sort(key=lambda h: (-h.score, h.id))
    return scored[:limit]


def _fallback(language: str, business_name: str) -> str:
    if language == "ar":
        return (
            f"عذراً، لا أملك إجابة مؤكدة في قاعدة معرفة {business_name}. "
            "يمكنني المساعدة بخصوص الأسعار، الحجز، الوثائق، المطار، أو الإلغاء. "
            "أو اطلب التحدث مع موظف."
        )
    return (
        f"Sorry — I do not have a confident answer in the {business_name} knowledge base. "
        "I can help with prices, booking, documents, airport pickup, or cancellation. "
        "Or ask to speak with a person."
    )


def optional_llm_complete(prompt: str, *, enabled: bool = False, client: Callable[[str], str] | None = None) -> str | None:
    """Optional LLM hook — disabled by default. Never called unless enabled."""
    if not enabled:
        return None
    if client is None:
        raise RuntimeError("LLM hook enabled but no client provided (demo keeps this off by default)")
    return client(prompt)


def answer_query(
    query: str,
    kb: dict[str, Any] | None = None,
    *,
    language: str | None = None,
    min_score: float = 0.35,
    use_llm: bool = False,
    llm_client: Callable[[str], str] | None = None,
) -> AssistantReply:
    kb = kb or load_knowledge_base()
    business = kb.get("business", {}).get("name", "Sand & Sea Car Hire")
    lang = language or detect_language(query)
    text = (query or "").strip()
    lowered = normalise_text(text)

    if not text:
        return AssistantReply(
            language=lang,
            intent="empty",
            answer=_fallback(lang, business) if lang == "ar" else "Please type a question about prices, booking, or documents.",
            matched_id=None,
            confidence=0.0,
            sources=[],
            used_llm=False,
        )

    handoff_en = ("human", "agent", "person", "manager", "staff", "call me")
    handoff_ar = ("موظف", "شخص", "بشري", "خدمة العملاء")
    if any(w in lowered for w in handoff_en) or any(w in text for w in handoff_ar):
        msg = (
            "حسناً — سأحوّل طلبك إلى موظف من فريق ساند آند سي. يرجى ترك اسمك ورقم هاتفك."
            if lang == "ar"
            else "Of course — I will flag this for a Sand & Sea team member. Please leave your name and mobile number."
        )
        return AssistantReply(
            language=lang,
            intent="handoff",
            answer=msg,
            matched_id=None,
            confidence=1.0,
            sources=[],
            used_llm=False,
        )

    hits = retrieve(text, kb)
    if not hits or hits[0].score < min_score:
        llm_text = optional_llm_complete(
            f"Answer for {business}: {text}",
            enabled=use_llm,
            client=llm_client,
        )
        if llm_text:
            return AssistantReply(
                language=lang,
                intent="llm",
                answer=llm_text,
                matched_id=None,
                confidence=0.4,
                sources=[],
                used_llm=True,
            )
        return AssistantReply(
            language=lang,
            intent="unknown",
            answer=_fallback(lang, business),
            matched_id=None,
            confidence=0.0,
            sources=[],
            used_llm=False,
        )

    best = hits[0]
    answer = best.answer_ar if lang == "ar" else best.answer_en
    return AssistantReply(
        language=lang,
        intent=best.category or "faq",
        answer=answer,
        matched_id=best.id,
        confidence=min(1.0, best.score),
        sources=[h.id for h in hits],
        used_llm=False,
    )


def run_scripted(
    questions_path: Path,
    kb_path: Path = DEFAULT_KB,
) -> list[dict[str, Any]]:
    kb = load_knowledge_base(kb_path)
    payload = json.loads(questions_path.read_text(encoding="utf-8"))
    questions = payload if isinstance(payload, list) else payload.get("questions", [])
    results: list[dict[str, Any]] = []
    for item in questions:
        q = item.get("text") if isinstance(item, dict) else str(item)
        lang = item.get("language") if isinstance(item, dict) else None
        reply = answer_query(q, kb, language=lang)
        results.append({"question": q, **asdict(reply)})
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sand & Sea Car Hire bilingual enquiry demo (offline)")
    parser.add_argument("question", nargs="?", help="Single question to answer")
    parser.add_argument("--lang", choices=("en", "ar"), default=None)
    parser.add_argument("--kb", type=Path, default=DEFAULT_KB)
    parser.add_argument("--script", type=Path, help="JSON file of sample questions to batch-answer")
    parser.add_argument("--use-llm", action="store_true", help="Enable optional LLM hook (requires a client; off by default)")
    args = parser.parse_args(argv)

    kb = load_knowledge_base(args.kb)

    if args.script:
        results = run_scripted(args.script, args.kb)
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    if not args.question:
        parser.error("Provide a question or --script path")

    if args.use_llm:
        print("LLM hook requested but no API client is configured in this demo; answering offline.")
    reply = answer_query(args.question, kb, language=args.lang, use_llm=False)
    print(json.dumps(asdict(reply), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
