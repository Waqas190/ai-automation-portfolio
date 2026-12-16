"""FAISS index of help-centre passages. Rebuild when the files or the embedder change."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass

import faiss
import numpy as np

from app.config import Settings
from app.embeddings import Embedder, create_embedder, embedder_from_payload
from app.ingest import Chunk, corpus_signature, load_documents


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


class KnowledgeIndex:
    def __init__(self, embedder: Embedder, index: faiss.Index, chunks: list[Chunk]) -> None:
        self.embedder = embedder
        self.index = index
        self.chunks = chunks

    def search(self, query: str, k: int = 4) -> list[Hit]:
        if not self.chunks:
            return []
        vector = self.embedder.transform([query])
        if vector.ndim != 2 or vector.shape[1] != self.index.d:
            raise RuntimeError(
                "The query embedding does not match this index. "
                "Run scripts/reindex.py after changing the embeddings provider or model."
            )
        neighbours = min(k, len(self.chunks))
        scores, ids = self.index.search(np.ascontiguousarray(vector), neighbours)
        hits: list[Hit] = []
        for score, identifier in zip(scores[0], ids[0], strict=False):
            if int(identifier) < 0:
                continue
            hits.append(Hit(chunk=self.chunks[int(identifier)], score=float(score)))
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits

    def save(self, settings: Settings, signature: str) -> None:
        directory = settings.index_dir
        temporary = directory.parent / (directory.name + ".building")
        if temporary.exists():
            shutil.rmtree(temporary)
        temporary.mkdir(parents=True)
        faiss.write_index(self.index, str(temporary / "index.faiss"))
        chunks_path = temporary / "chunks.json"
        chunks_path.write_text(
            json.dumps([chunk.to_dict() for chunk in self.chunks], indent=2),
            encoding="utf-8",
        )
        embedder_path = temporary / "embedder.json"
        embedder_path.write_text(json.dumps(self.embedder.dump()), encoding="utf-8")
        meta = {
            "provider": self.embedder.provider,
            "model": self.embedder.model_name,
            "signature": signature,
            "chunks": len(self.chunks),
        }
        (temporary / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        if directory.exists():
            shutil.rmtree(directory)
        temporary.rename(directory)

    @classmethod
    def build(cls, settings: Settings) -> KnowledgeIndex:
        chunks = load_documents(settings.docs_dir)
        embedder = create_embedder(settings)
        vectors = embedder.fit_transform([chunk.text for chunk in chunks])
        index = faiss.IndexFlatIP(int(vectors.shape[1]))
        index.add(np.ascontiguousarray(vectors))
        built = cls(embedder, index, chunks)
        built.save(settings, corpus_signature(settings.docs_dir))
        return built

    @classmethod
    def load(cls, settings: Settings) -> KnowledgeIndex:
        directory = settings.index_dir
        meta_path = directory / "meta.json"
        if not meta_path.exists():
            raise RuntimeError(f"No index at {directory}. Run scripts/reindex.py.")
        embedder_payload = json.loads((directory / "embedder.json").read_text(encoding="utf-8"))
        raw_chunks = json.loads((directory / "chunks.json").read_text(encoding="utf-8"))
        chunks = [Chunk.from_dict(item) for item in raw_chunks]
        embedder = embedder_from_payload(embedder_payload, settings)
        index = faiss.read_index(str(directory / "index.faiss"))
        return cls(embedder, index, chunks)


def open_or_build(settings: Settings) -> KnowledgeIndex:
    """Load a current index, or build one when the documents or embedder changed."""
    meta_path = settings.index_dir / "meta.json"
    signature = corpus_signature(settings.docs_dir)
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        same_corpus = meta.get("signature") == signature
        same_provider = meta.get("provider") == settings.embeddings_provider
        same_model = meta.get("model") == settings.embedding_model_name
        if same_corpus and same_provider and same_model:
            return KnowledgeIndex.load(settings)
    return KnowledgeIndex.build(settings)
