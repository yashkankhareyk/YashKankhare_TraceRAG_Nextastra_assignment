from __future__ import annotations

import hashlib
import logging
import math
import re
from functools import lru_cache
from typing import Any

from ..core.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingProvider:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._model = None
        self._use_hash = self.settings.use_hash_embeddings

    @staticmethod
    def _hash_vector(text: str, dimensions: int = 384) -> list[float]:
        vector = [0.0] * dimensions
        for token in re.findall(r"[\w'-]+", text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def _load_model(self):
        if self._model is None and not self._use_hash:
            try:
                from fastembed import TextEmbedding

                self._model = TextEmbedding(model_name=self.settings.embedding_model)
            except Exception as exc:
                logger.warning("Falling back to deterministic hash embeddings: %s", exc)
                self._use_hash = True
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._load_model()
        if model is None:
            return [self._hash_vector(text) for text in texts]
        vectors = list(model.embed(texts))
        return [vector.tolist() for vector in vectors]


class VectorStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.embeddings = EmbeddingProvider()
        self._collection = None
        self._memory: dict[str, dict[str, Any]] = {}

    def _get_collection(self):
        if self._collection is None:
            try:
                import chromadb

                client = chromadb.PersistentClient(path=str(self.settings.chroma_path))
                self._collection = client.get_or_create_collection(
                    name="tracerag_chunks",
                    metadata={"hnsw:space": "cosine"},
                )
            except Exception as exc:
                logger.warning("Chroma unavailable; using process-memory retrieval: %s", exc)
        return self._collection

    def upsert(self, records: list[dict[str, Any]]) -> None:
        if not records:
            return
        texts = [record["text"] for record in records]
        vectors = self.embeddings.embed(texts)
        collection = self._get_collection()
        if collection is not None:
            collection.upsert(
                ids=[record["id"] for record in records],
                embeddings=vectors,
                documents=texts,
                metadatas=[record["metadata"] for record in records],
            )
        for record, vector in zip(records, vectors, strict=True):
            self._memory[record["id"]] = {**record, "embedding": vector}

    def query(
        self,
        query: str,
        *,
        collection_id: str,
        document_ids: list[str] | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        vector = self.embeddings.embed([query])[0]
        collection = self._get_collection()
        where: dict[str, Any] = {"collection_id": collection_id}
        if document_ids:
            where = {"$and": [where, {"document_id": {"$in": document_ids}}]}
        if collection is not None:
            result = collection.query(
                query_embeddings=[vector],
                n_results=limit,
                where=where,
                include=["documents", "metadatas", "distances"],
            )
            items = []
            for index, chunk_id in enumerate(result["ids"][0]):
                items.append(
                    {
                        "id": chunk_id,
                        "text": result["documents"][0][index],
                        "metadata": result["metadatas"][0][index],
                        "score": 1.0 - float(result["distances"][0][index]),
                    }
                )
            return items

        candidates = [
            record
            for record in self._memory.values()
            if record["metadata"].get("collection_id") == collection_id
            and (
                not document_ids or record["metadata"].get("document_id") in document_ids
            )
        ]
        for record in candidates:
            record["score"] = sum(
                left * right
                for left, right in zip(vector, record["embedding"], strict=True)
            )
        return sorted(candidates, key=lambda item: item["score"], reverse=True)[:limit]

    def delete_document(self, document_id: str) -> None:
        collection = self._get_collection()
        if collection is not None:
            collection.delete(where={"document_id": document_id})
        for chunk_id in [
            key
            for key, value in self._memory.items()
            if value["metadata"].get("document_id") == document_id
        ]:
            self._memory.pop(chunk_id, None)

    def heartbeat(self) -> bool:
        try:
            collection = self._get_collection()
            return collection is not None or isinstance(self._memory, dict)
        except Exception:
            return False


@lru_cache(maxsize=1)
def get_vector_store() -> VectorStore:
    return VectorStore()
