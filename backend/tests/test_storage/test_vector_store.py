import pytest
from unittest.mock import patch
import math

from app.storage.vector_store import VectorStore


def _mock_embedding(text: str) -> list[float]:
    """Deterministic mock embedding based on text hash for testing."""
    # Create a simple deterministic vector from text
    dim = 1024
    vec = [0.0] * dim
    for i, ch in enumerate(text[:dim]):
        vec[i % dim] += ord(ch) / 1000.0
    # Add some variation so different texts produce different vectors
    for i in range(min(len(text), dim)):
        vec[i] += (hash(text) % 100) / 10000.0
    # Normalize
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def _mock_embed_batch(texts: list[str]) -> list[list[float]]:
    return [_mock_embedding(t) for t in texts]


@pytest.fixture
def vector_store(tmp_path):
    vs = VectorStore(db_path=str(tmp_path / "search.db"))
    with patch.object(vs, '_embed', side_effect=_mock_embedding), \
         patch.object(vs, '_embed_batch', side_effect=_mock_embed_batch):
        yield vs


def test_index_and_search(vector_store):
    vector_store.index("page-001", "l0", "Python is a high-level programming language", {"category": "prog", "page_id": "page-001"})
    vector_store.index("page-002", "l0", "Rust is a systems programming language", {"category": "prog", "page_id": "page-002"})
    results = vector_store.search("Python programming", top_k=2)
    assert len(results) >= 1


def test_search_empty(vector_store):
    results = vector_store.search("anything", top_k=5)
    assert len(results) == 0


def test_search_returns_metadata(vector_store):
    vector_store.index("p1", "l0", "Machine learning overview", {"category": "ai", "page_id": "ml-intro"})
    results = vector_store.search("machine learning", top_k=5)
    assert len(results) == 1
    assert results[0]["metadata"]["category"] == "ai"
    assert results[0]["metadata"]["page_id"] == "ml-intro"
    assert results[0]["level"] == "l0"


def test_search_chinese(vector_store):
    vector_store.index("p1", "l0", "剪烛夜行是一款剧本杀游戏", {"category": "剧本杀", "page_id": "剪烛夜行"})
    vector_store.index("p2", "l0", "林森是一名艺术学院的学生", {"category": "剧本杀", "page_id": "林森"})
    results = vector_store.search("艺术学院", top_k=5)
    assert len(results) >= 1


def test_upsert_overwrites(vector_store):
    vector_store.index("p1", "l0", "old content", {"category": "test"})
    vector_store.index("p1", "l0", "new content about Python", {"category": "test"})
    results = vector_store.search("Python", top_k=5)
    assert len(results) == 1
    assert "Python" in results[0]["text"]


def test_search_top_k_limits(vector_store):
    for i in range(10):
        vector_store.index(f"p{i}", "l0", f"Document number {i} about Python", {"category": "test"})
    results = vector_store.search("Python", top_k=3)
    assert len(results) <= 3


def test_search_filter_by_metadata(vector_store):
    vector_store.index("p1", "l0", "Python web framework Django", {"category": "web", "page_id": "django"})
    vector_store.index("p2", "l0", "Python data science Pandas", {"category": "data", "page_id": "pandas"})
    results = vector_store.search("Python", top_k=5, filter_meta={"category": "data"})
    assert len(results) >= 1
    assert results[0]["id"] == "p2"


def test_cosine_similarity():
    """Verify cosine similarity computation."""
    a = [1.0, 0.0, 0.0]
    b = [1.0, 0.0, 0.0]
    assert VectorStore._cosine_sim(a, b) == pytest.approx(1.0)

    c = [0.0, 1.0, 0.0]
    assert VectorStore._cosine_sim(a, c) == pytest.approx(0.0)

    d = [-1.0, 0.0, 0.0]
    assert VectorStore._cosine_sim(a, d) == pytest.approx(-1.0)
