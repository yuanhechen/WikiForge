import pytest
from app.retriever.hierarchical import HierarchicalRetriever
from app.models.wiki import ContextLevel


class MockVectorStore:
    def search(self, query, top_k=10):
        return [
            {"id": "python-async", "level": "L0", "distance": 0.3, "text": "Python async patterns"},
            {"id": "rust-memory", "level": "L0", "distance": 0.5, "text": "Rust memory safety"},
        ]


class MockWikiStore:
    def read_page(self, category, page_id, level):
        if page_id == "python-async":
            if level == ContextLevel.ABSTRACT:
                return "Python async patterns. Tags: python, async"
            if level == ContextLevel.OVERVIEW:
                return "## Overview\n- asyncio\n- async/await"
            if level == ContextLevel.DETAIL:
                return "# Python Async\n\nFull detailed content..."
        return None

    def list_pages(self, category):
        return ["python-async"]


def test_retriever_returns_l2_for_relevant_query():
    retriever = HierarchicalRetriever(vector_store=MockVectorStore(), wiki_store=MockWikiStore(), alpha=0.5)
    results = retriever.retrieve("How does Python async work?", top_k=3)
    assert len(results) >= 1
    assert any(r["level"] == "L2" for r in results)


def test_retriever_scores_ordered():
    retriever = HierarchicalRetriever(vector_store=MockVectorStore(), wiki_store=MockWikiStore(), alpha=0.5)
    results = retriever.retrieve("Python async", top_k=3)
    if len(results) >= 2:
        assert results[0]["score"] >= results[1]["score"]
