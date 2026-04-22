"""Embedding-based vector store backed by SQLite.

Stores document text + embedding vectors in SQLite.
Search uses cosine similarity computed in Python (suitable for moderate scale).
Calls an OpenAI-compatible /v1/embeddings endpoint for embedding generation.
"""

import json
import math
import sqlite3
from pathlib import Path

import httpx


class VectorStore:
    def __init__(self, db_path: str, embedding_base_url: str = "http://localhost:8084/v1",
                 embedding_model: str = "Qwen3-Embedding", embedding_dim: int = 1024,
                 embedding_api_key: str = ""):
        self._db_path = db_path
        self._embedding_base_url = embedding_base_url
        self._embedding_model = embedding_model
        self._embedding_dim = embedding_dim
        self._embedding_api_key = embedding_api_key
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS search_docs (
                doc_id TEXT PRIMARY KEY,
                page_id TEXT NOT NULL,
                level TEXT NOT NULL,
                text TEXT NOT NULL,
                metadata TEXT NOT NULL DEFAULT '{}',
                embedding BLOB
            )
        """)
        self._conn.commit()

    # ── Embedding ──────────────────────────────────────────────

    def _embed(self, text: str) -> list[float]:
        """Call embedding API and return a float vector."""
        try:
            headers = {}
            if self._embedding_api_key:
                headers["Authorization"] = f"Bearer {self._embedding_api_key}"
            resp = httpx.post(
                f"{self._embedding_base_url}/embeddings",
                json={"model": self._embedding_model, "input": text},
                headers=headers or None,
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["data"][0]["embedding"]
        except Exception as e:
            raise RuntimeError(f"Embedding API call failed: {e}") from e

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Call embedding API with a batch of texts."""
        if not texts:
            return []
        try:
            headers = {}
            if self._embedding_api_key:
                headers["Authorization"] = f"Bearer {self._embedding_api_key}"
            resp = httpx.post(
                f"{self._embedding_base_url}/embeddings",
                json={"model": self._embedding_model, "input": texts},
                headers=headers or None,
                timeout=60,
            )
            resp.raise_for_status()
            data = resp.json()
            # Results may not be in order; sort by index
            sorted_data = sorted(data["data"], key=lambda d: d.get("index", 0))
            return [d["embedding"] for d in sorted_data]
        except Exception as e:
            raise RuntimeError(f"Embedding API batch call failed: {e}") from e

    @staticmethod
    def _cosine_sim(a: list[float], b: list[float]) -> float:
        """Compute cosine similarity between two vectors."""
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    # ── Index ──────────────────────────────────────────────────

    def index(self, page_id: str, level: str, text: str, metadata: dict | None = None) -> None:
        """Index a document: compute embedding and store text + vector."""
        doc_id = f"{level}::{page_id}"
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)

        # Compute embedding (truncate text to avoid huge payloads)
        embed_text = text[:2000] if len(text) > 2000 else text
        embedding = self._embed(embed_text)
        embedding_blob = json.dumps(embedding).encode("utf-8")

        self._conn.execute(
            """INSERT INTO search_docs (doc_id, page_id, level, text, metadata, embedding)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(doc_id) DO UPDATE SET
                 text=excluded.text, metadata=excluded.metadata,
                 embedding=excluded.embedding""",
            (doc_id, page_id, level, text, meta_json, embedding_blob),
        )
        self._conn.commit()

    def index_batch(self, items: list[dict]) -> None:
        """Batch index multiple documents. Each item: {page_id, level, text, metadata}."""
        if not items:
            return

        # Compute all embeddings in one API call
        texts = [it["text"][:2000] for it in items]
        embeddings = self._embed_batch(texts)

        for it, emb in zip(items, embeddings):
            doc_id = f"{it['level']}::{it['page_id']}"
            meta_json = json.dumps(it.get("metadata") or {}, ensure_ascii=False)
            embedding_blob = json.dumps(emb).encode("utf-8")
            self._conn.execute(
                """INSERT INTO search_docs (doc_id, page_id, level, text, metadata, embedding)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(doc_id) DO UPDATE SET
                     text=excluded.text, metadata=excluded.metadata,
                     embedding=excluded.embedding""",
                (doc_id, it["page_id"], it["level"], it["text"], meta_json, embedding_blob),
            )
        self._conn.commit()

    # ── Search ─────────────────────────────────────────────────

    def search(self, query: str, top_k: int = 10, filter_meta: dict | None = None) -> list[dict]:
        """Search by embedding cosine similarity."""
        query_embedding = self._embed(query)

        # Build SQL to fetch candidates
        sql = "SELECT doc_id, page_id, level, text, metadata, embedding FROM search_docs WHERE embedding IS NOT NULL"
        params: list = []

        if filter_meta:
            for key, value in filter_meta.items():
                sql += f" AND json_extract(metadata, '$.{key}') = ?"
                params.append(value)

        cursor = self._conn.execute(sql, params)
        rows = cursor.fetchall()

        # Compute cosine similarity for each
        scored = []
        for row in rows:
            doc_id, page_id, level, text, meta_json, embedding_blob = row
            try:
                stored_emb = json.loads(embedding_blob)
            except (json.JSONDecodeError, TypeError):
                continue
            sim = self._cosine_sim(query_embedding, stored_emb)
            scored.append((sim, page_id, level, text, meta_json))

        # Sort by similarity descending, take top_k
        scored.sort(key=lambda x: x[0], reverse=True)
        scored = scored[:top_k]

        results = []
        for sim, page_id, level, text, meta_json in scored:
            metadata = json.loads(meta_json)
            # Convert similarity to distance (0 = identical, 2 = opposite)
            distance = 1.0 - sim
            results.append({
                "id": page_id,
                "level": level,
                "distance": distance,
                "text": text,
                "metadata": metadata,
            })
        return results

    # ── Lifecycle ──────────────────────────────────────────────

    def close(self) -> None:
        self._conn.close()
