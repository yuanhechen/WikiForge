from typing import Any

import chromadb
from chromadb.api.types import EmbeddingFunction


class VectorStore:
    def __init__(self, persist_dir: str, embedding_function: EmbeddingFunction[Any] | None = None):
        self._client = chromadb.PersistentClient(path=persist_dir)
        kwargs: dict[str, Any] = {
            "name": "wikiforge_l0l1",
            "metadata": {"hnsw:space": "cosine"},
        }
        if embedding_function is not None:
            kwargs["embedding_function"] = embedding_function
        self._collection = self._client.get_or_create_collection(**kwargs)

    def index(self, page_id: str, level: str, text: str, metadata: dict | None = None) -> None:
        self._collection.upsert(
            ids=[f"{level}::{page_id}"],
            documents=[text],
            metadatas=[metadata or {}],
        )

    def search(self, query: str, top_k: int = 10, filter_meta: dict | None = None) -> list[dict]:
        count = self._collection.count()
        if count == 0:
            return []
        where = filter_meta if filter_meta else None
        results = self._collection.query(
            query_texts=[query],
            n_results=min(top_k, count),
            where=where,
        )
        if not results["ids"] or not results["ids"][0]:
            return []
        return [
            {"id": rid.split("::", 1)[1], "level": rid.split("::", 1)[0], "distance": dist, "text": doc}
            for rid, dist, doc in zip(results["ids"][0], results["distances"][0], results["documents"][0])
        ]
