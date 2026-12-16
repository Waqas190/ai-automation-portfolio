"""Paths and providers. Read from the environment on each call so tests can isolate themselves."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# app/config.py -> project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]

LLM_PROVIDERS = ("stub", "openai", "anthropic")
EMBEDDING_PROVIDERS = ("local", "openai", "sentence-transformers")


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _path(name: str, default: Path) -> Path:
    raw = os.environ.get(name, "").strip()
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    return path


@dataclass(frozen=True)
class Settings:
    docs_dir: Path
    index_dir: Path
    followups_path: Path
    llm_provider: str
    embeddings_provider: str
    openai_api_key: str
    openai_model: str
    openai_embedding_model: str
    openai_base_url: str
    anthropic_api_key: str
    anthropic_model: str
    anthropic_version: str
    sentence_model: str
    min_score: float
    min_overlap: int
    top_k: int
    cors_origins: tuple[str, ...]

    @property
    def embedding_model_name(self) -> str | None:
        if self.embeddings_provider == "openai":
            return self.openai_embedding_model
        if self.embeddings_provider == "sentence-transformers":
            return self.sentence_model
        return None


def get_settings() -> Settings:
    llm = os.environ.get("LLM_PROVIDER", "stub").strip().lower() or "stub"
    embeddings = os.environ.get("EMBEDDINGS_PROVIDER", "local").strip().lower() or "local"
    if llm not in LLM_PROVIDERS:
        raise RuntimeError(
            f"LLM_PROVIDER must be one of: {', '.join(LLM_PROVIDERS)}. Got '{llm}'."
        )
    if embeddings == "anthropic":
        raise RuntimeError(
            "Anthropic does not publish an embeddings API, so EMBEDDINGS_PROVIDER=anthropic "
            "is not available. Use local (no key), openai, or sentence-transformers. "
            "LLM_PROVIDER=anthropic still selects Claude for the written answer."
        )
    if embeddings not in EMBEDDING_PROVIDERS:
        raise RuntimeError(
            f"EMBEDDINGS_PROVIDER must be one of: {', '.join(EMBEDDING_PROVIDERS)}. Got '{embeddings}'."
        )

    index_dir = _path("INDEX_DIR", PROJECT_ROOT / "data" / "index")
    followups = os.environ.get("FOLLOWUPS_PATH", "").strip()
    followups_path = Path(followups) if followups else index_dir.parent / "followups.jsonl"
    if not followups_path.is_absolute():
        followups_path = (Path.cwd() / followups_path).resolve()

    origins = tuple(
        origin.strip()
        for origin in os.environ.get("CORS_ORIGINS", "*").split(",")
        if origin.strip()
    )
    return Settings(
        docs_dir=_path("DOCS_DIR", PROJECT_ROOT / "sample_docs"),
        index_dir=index_dir,
        followups_path=followups_path,
        llm_provider=llm,
        embeddings_provider=embeddings,
        openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
        # gpt-4o-mini shuts down in January 2027. gpt-6-luna is the listed replacement.
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip() or "gpt-6-luna",
        openai_embedding_model=os.environ.get("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small").strip()
        or "text-embedding-3-small",
        openai_base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
        anthropic_model=os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5").strip() or "claude-haiku-5-5",
        anthropic_version=os.environ.get("ANTHROPIC_VERSION", "2026-10-21").strip() or "2026-10-21",
        sentence_model=os.environ.get(
            "SENTENCE_TRANSFORMERS_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        ).strip(),
        min_score=float(os.environ.get("MIN_SCORE", "0.12")),
        min_overlap=int(os.environ.get("MIN_OVERLAP", "2")),
        top_k=max(1, int(os.environ.get("TOP_K", "4"))),
        cors_origins=origins or ("*",),
    )
