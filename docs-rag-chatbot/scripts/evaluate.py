"""Retrieval accuracy for the sample help centre.

Run from this folder, after the sample PDF and Word file exist:
    python scripts/evaluate.py

Writes eval/latest-results.json. Exit code is 0 unless --fail-under is missed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.config import get_settings
from app.engine import open_or_build
from app.evaluate import evaluate, format_report, load_questions


def main() -> int:
    parser = argparse.ArgumentParser(description="Score retrieval against eval/questions.json")
    parser.add_argument("--questions", type=Path, default=ROOT / "eval" / "questions.json")
    parser.add_argument("--output", type=Path, default=ROOT / "eval" / "latest-results.json")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument(
        "--fail-under",
        type=float,
        default=None,
        help="Exit 1 when top-k accuracy is below this fraction, for example 0.8.",
    )
    args = parser.parse_args()
    settings = get_settings()
    index = open_or_build(settings)
    result = evaluate(index, load_questions(args.questions), k=args.k)
    result["embeddings_provider"] = settings.embeddings_provider
    result["llm_provider"] = settings.llm_provider
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(format_report(result))
    print(f"\nWrote {args.output}")
    if args.fail_under is not None and result["topk_accuracy"] < args.fail_under:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
