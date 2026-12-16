"""Pluggable embeddings.

`local` is a small TF-IDF embedder. It needs no download and no API key, so
tests and CI can build the index. `openai` and `sentence-transformers` are
the alternatives. Anthropic does not offer embeddings; see config.py.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Protocol

import numpy as np

from app.config import Settings

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    """
    a an the and or of to for in on at by with from as is are was were be been being
    it this that these those i me my we our you your do does did so if then
    than too very can could should would will just about into over after before how
    what when where who why which who whom whose have has had having get got
    there here also only
    """.split()
)


class ProviderError(RuntimeError):
    """A hosted model or embedding API failed, or it was selected without a key."""


class Embedder(Protocol):
    provider: str
    model_name: str | None

    def fit_transform(self, texts: list[str]) -> np.ndarray: ...

    def transform(self, texts: list[str]) -> np.ndarray: ...

    def dump(self) -> dict[str, object]: ...


def tokenize(text: str) -> list[str]:
    return [token for token in _TOKEN.findall(text.casefold()) if token not in _STOP and len(token) > 1]


def token_overlap(query: str, passage: str) -> int:
    passage_tokens = set(tokenize(passage))
    return sum(1 for token in set(tokenize(query)) if token in passage_tokens)


def l2_normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class LocalTfidfEmbedder:
    """Bag-of-words TF-IDF. Cosine similarity is an inner product after L2 normalisation."""

    provider = "local"
    model_name = None

    def __init__(self) -> None:
        self.vocab: dict[str, int] = {}
        self.idf = np.zeros(0, dtype=np.float32)

    def fit_transform(self, texts: list[str]) -> np.ndarray:
        docs = [tokenize(text) for text in texts]
        document_frequency: Counter[str] = Counter()
        for tokens in docs:
            document_frequency.update(set(tokens))
        if not document_frequency:
            raise RuntimeError("The documents did not contain any indexable words.")
        self.vocab = {term: index for index, term in enumerate(sorted(document_frequency))}
        count = len(docs)
        self.idf = np.zeros(len(self.vocab), dtype=np.float32)
        for term, index in self.vocab.items():
            self.idf[index] = math.log((1 + count) / (1 + document_frequency[term])) + 1.0
        return self._matrix(docs)

    def transform(self, texts: list[str]) -> np.ndarray:
        if not self.vocab:
            raise RuntimeError("The local embedder has not been fitted. Reindex the documents.")
        return self._matrix([tokenize(text) for text in texts])

    def dump(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "model": None,
            "vocab": self.vocab,
            "idf": [float(value) for value in self.idf],
        }

    def _matrix(self, docs: list[list[str]]) -> np.ndarray:
        matrix = np.zeros((len(docs), len(self.vocab)), dtype=np.float32)
        for row, tokens in enumerate(docs):
            counts = Counter(tokens)
            for term, count in counts.items():
                index = self.vocab.get(term)
                if index is None:
                    continue
                tf = 1.0 + math.log(count)
                matrix[row, index] = tf * float(self.idf[index])
        return l2_normalize(matrix)


class OpenAIEmbedder:
    provider = "openai"

    def __init__(self, settings: Settings, model: str | None = None) -> None:
        self._settings = settings
        self.model_name = model or settings.openai_embedding_model

    def fit_transform(self, texts: list[str]) -> np.ndarray:
        return self.transform(texts)

    def transform(self, texts: list[str]) -> np.ndarray:
        if not self._settings.openai_api_key:
            raise ProviderError(
                "EMBEDDINGS_PROVIDER=openai requires OPENAI_API_KEY. "
                "For a local demo, set EMBEDDINGS_PROVIDER=local."
            )
        import httpx

        url = self._settings.openai_base_url + "/embeddings"
        vectors: list[list[float]] = []
        headers = {"Authorization": f"Bearer {self._settings.openai_api_key}"}
        with httpx.Client(timeout=60) as client:
            for start in range(0, len(texts), 64):
                batch = texts[start : start + 64]
                response = client.post(
                    url,
                    headers=headers,
                    json={"model": self.model_name, "input": batch},
                )
                if response.status_code >= 400:
                    raise ProviderError(
                        f"OpenAI embeddings returned HTTP {response.status_code}: {response.text[:300]}"
                    )
                data = response.json()["data"]
                data.sort(key=lambda item: item["index"])
                vectors.extend(item["embedding"] for item in data)
        return l2_normalize(np.asarray(vectors, dtype=np.float32))

    def dump(self) -> dict[str, object]:
        return {"provider": self.provider, "model": self.model_name}


class SentenceTransformerEmbedder:
    provider = "sentence-transformers"

    def __init__(self, model: str) -> None:
        self.model_name = model
        self._model = None

    def fit_transform(self, texts: list[str]) -> np.ndarray:
        return self.transform(texts)

    def transform(self, texts: list[str]) -> np.ndarray:
        model = self._load()
        vectors = model.encode(texts, normalize_embeddings=True)
        return np.asarray(vectors, dtype=np.float32)

    def dump(self) -> dict[str, object]:
        return {"provider": self.provider, "model": self.model_name}

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise ProviderError(
                    "sentence-transformers is not installed. "
                    "Install it, or set EMBEDDINGS_PROVIDER=local."
                ) from exc
            self._model = SentenceTransformer(self.model_name)
        return self._model


def create_embedder(settings: Settings) -> Embedder:
    if settings.embeddings_provider == "local":
        return LocalTfidfEmbedder()
    if settings.embeddings_provider == "openai":
        return OpenAIEmbedder(settings)
    if settings.embeddings_provider == "sentence-transformers":
        return SentenceTransformerEmbedder(settings.sentence_model)
    raise RuntimeError(f"Unknown embeddings provider '{settings.embeddings_provider}'.")


def embedder_from_payload(payload: dict[str, object], settings: Settings) -> Embedder:
    provider = str(payload.get("provider", ""))
    if provider == "local":
        embedder = LocalTfidfEmbedder()
        vocab = payload.get("vocab")
        idf = payload.get("idf")
        if not isinstance(vocab, dict) or not isinstance(idf, list):
            raise RuntimeError("The saved local embedder is missing vocab or idf. Run scripts/reindex.py.")
        embedder.vocab = {str(term): int(index) for term, index in vocab.items()}
        embedder.idf = np.asarray(idf, dtype=np.float32)
        return embedder
    if provider == "openai":
        model = payload.get("model")
        return OpenAIEmbedder(settings, model=str(model) if model else None)
    if provider == "sentence-transformers":
        model = payload.get("model") or settings.sentence_model
        return SentenceTransformerEmbedder(str(model))
    raise RuntimeError(f"Saved index uses an unknown embedder '{provider}'. Run scripts/reindex.py.")
