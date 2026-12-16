"""Score a question set against the index. Used by scripts/evaluate.py and the tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.engine import KnowledgeIndex


def load_questions(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise RuntimeError(f"{path} must be a non-empty list of questions.")
    return raw


def evaluate(index: KnowledgeIndex, questions: list[dict[str, Any]], k: int = 3) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    top1 = 0
    topk = 0
    section_hits = 0
    for item in questions:
        hits = index.search(str(item["question"]), k=k)
        sources = [hit.chunk.source for hit in hits]
        sections = [hit.chunk.section for hit in hits]
        expected = str(item["source"])
        expected_section = str(item.get("section", ""))
        ok1 = bool(sources) and sources[0] == expected
        okk = expected in sources
        section_ok = bool(expected_section) and bool(sections) and sections[0] == expected_section
        top1 += int(ok1)
        topk += int(okk)
        section_hits += int(section_ok)
        rows.append(
            {
                "id": item.get("id"),
                "question": item["question"],
                "expected_source": expected,
                "expected_section": expected_section,
                "top_source": sources[0] if sources else None,
                "top_section": sections[0] if sections else None,
                "top_score": round(hits[0].score, 4) if hits else 0.0,
                "sources": sources,
                "top1": ok1,
                "topk": okk,
                "section": section_ok,
            }
        )
    total = len(questions)
    return {
        "questions": total,
        "k": k,
        "top1_correct": top1,
        "topk_correct": topk,
        "section_correct": section_hits,
        "top1_accuracy": round(top1 / total, 4) if total else 0.0,
        "topk_accuracy": round(topk / total, 4) if total else 0.0,
        "section_accuracy": round(section_hits / total, 4) if total else 0.0,
        "rows": rows,
    }


def format_report(result: dict[str, Any]) -> str:
    total = result["questions"]
    lines = [
        f"Questions: {total}",
        f"Top-1 accuracy: {result['top1_correct']}/{total} ({result['top1_accuracy']:.0%})",
        f"Top-{result['k']} accuracy: {result['topk_correct']}/{total} ({result['topk_accuracy']:.0%})",
        f"Top section accuracy: {result['section_correct']}/{total} ({result['section_accuracy']:.0%})",
        "",
        f"{'OK':<4} {'Expected':<32} {'Top hit':<32} Question",
    ]
    for row in result["rows"]:
        mark = "yes" if row["top1"] else ("top" if row["topk"] else "no")
        lines.append(
            f"{mark:<4} {row['expected_source']:<32} {str(row['top_source']):<32} {row['question']}"
        )
    return "\n".join(lines)
