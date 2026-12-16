"""Rebuild the local vector index from the document folder."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.config import get_settings
from app.engine import KnowledgeIndex


def main() -> None:
    settings = get_settings()
    index = KnowledgeIndex.build(settings)
    print(f"Indexed {len(index.chunks)} passages into {settings.index_dir}")
    print(f"Embeddings: {settings.embeddings_provider}")


if __name__ == "__main__":
    main()
