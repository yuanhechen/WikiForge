import hashlib
from typing import Any

import pytest
from chromadb.api.types import EmbeddingFunction

from app.storage.vector_store import VectorStore

_DIM = 384


class DummyEmbeddingFunction(EmbeddingFunction[Any]):
    """Bag-of-words embedding for tests — texts sharing vocabulary produce
    similar vectors so cosine similarity works, without any network calls."""

    def __init__(self) -> None:
        self._vocab: dict[str, int] = {}

    def _tokenize(self, text: str) -> list[str]:
        return text.lower().split()

    def _vec_for_text(self, text: str) -> list[float]:
        tokens = self._tokenize(text)
        vec = [0.0] * _DIM
        for token in tokens:
            if token not in self._vocab:
                self._vocab[token] = len(self._vocab) % _DIM
            idx = self._vocab[token]
            vec[idx] += 1.0
        # L2-normalise so cosine works properly
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]

    def __call__(self, input: Any) -> Any:  # noqa: A002 — ChromaDB API name
        texts = input if isinstance(input, list) else [input]
        return [self._vec_for_text(t) for t in texts]


@pytest.fixture
def vector_store(tmp_path):
    return VectorStore(
        persist_dir=str(tmp_path / "chroma"),
        embedding_function=DummyEmbeddingFunction(),
    )


def test_index_and_search(vector_store):
    vector_store.index("page-001", "l0", "Python is a high-level programming language", {"category": "prog"})
    vector_store.index("page-002", "l0", "Rust is a systems programming language", {"category": "prog"})
    results = vector_store.search("Python programming", top_k=2)
    assert len(results) >= 1
    assert results[0]["id"] == "page-001"


def test_search_empty(vector_store):
    results = vector_store.search("anything", top_k=5)
    assert len(results) == 0
