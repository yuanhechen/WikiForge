import pytest
from app.retriever.hierarchical import HierarchicalRetriever
from app.models.wiki import ContextLevel


class MockVectorStore:
    """Mock vector store with metadata-enriched results."""
    def search(self, query, top_k=10, filter_meta=None):
        return [
            {
                "id": "python-async",
                "level": "l0",
                "distance": 0.3,
                "text": "Python async patterns",
                "metadata": {"category": "programming", "page_id": "python-async"},
            },
            {
                "id": "rust-memory",
                "level": "l0",
                "distance": 0.5,
                "text": "Rust memory safety",
                "metadata": {"category": "programming", "page_id": "rust-memory"},
            },
        ]


class MockVectorStoreNoMetadata:
    """Mock vector store without metadata (legacy format)."""
    def search(self, query, top_k=10, filter_meta=None):
        return [
            {"id": "python-async", "level": "L0", "distance": 0.3, "text": "Python async patterns"},
            {"id": "rust-memory", "level": "L0", "distance": 0.5, "text": "Rust memory safety"},
        ]


class MockVectorStoreEmpty:
    """Mock vector store with no results."""
    def search(self, query, top_k=10, filter_meta=None):
        return []


class MockWikiStore:
    """Mock wiki store that returns content for python-async."""
    def read_page(self, category, page_id, level):
        if page_id == "python-async":
            if level == ContextLevel.ABSTRACT:
                return "Python async patterns. Tags: python, async"
            if level == ContextLevel.OVERVIEW:
                return "## Overview\n- asyncio\n- async/await"
            if level == ContextLevel.DETAIL:
                return "# Python Async\n\nFull detailed content about async programming."
        if page_id == "rust-memory":
            if level == ContextLevel.ABSTRACT:
                return "Rust memory safety. Tags: rust, memory"
            if level == ContextLevel.OVERVIEW:
                return "## Overview\n- ownership\n- borrowing"
            if level == ContextLevel.DETAIL:
                return "# Rust Memory\n\nFull detailed content about Rust memory safety."
        # Category overview page
        if page_id == "_overview" and category == "programming":
            return "Programming languages and patterns overview."
        return None

    def list_pages(self, category):
        return ["python-async", "rust-memory"]


class MockWikiStoreNoOverview:
    """Mock wiki store without category overview."""
    def read_page(self, category, page_id, level):
        if page_id == "python-async":
            if level == ContextLevel.ABSTRACT:
                return "Python async patterns."
            if level == ContextLevel.OVERVIEW:
                return "## Overview\n- asyncio"
            if level == ContextLevel.DETAIL:
                return "# Python Async\nFull content."
        return None  # No _overview page

    def list_pages(self, category):
        return ["python-async"]


@pytest.mark.asyncio
async def test_3stage_retrieval_with_metadata():
    """3-stage retrieval extracts category from metadata and reads all levels."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStore(), wiki_store=MockWikiStore(), alpha=0.5
    )
    results = await retriever.retrieve("How does Python async work?", top_k=3)

    assert len(results) >= 1
    # First result should be python-async (lower distance = higher score)
    assert results[0]["page_id"] == "python-async"
    assert results[0]["category"] == "programming"
    # Should have all three levels
    assert results[0]["l0"] != ""
    assert results[0]["l1"] != ""
    assert results[0]["l2"] != ""


@pytest.mark.asyncio
async def test_retriever_scores_ordered():
    """Results are sorted by score descending."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStore(), wiki_store=MockWikiStore(), alpha=0.5
    )
    results = await retriever.retrieve("Python async", top_k=3)
    if len(results) >= 2:
        assert results[0]["score"] >= results[1]["score"]


@pytest.mark.asyncio
async def test_retriever_deduplication():
    """Same page at different levels should be deduplicated."""
    class DupVectorStore:
        def search(self, query, top_k=10, filter_meta=None):
            return [
                {"id": "python-async", "level": "l0", "distance": 0.3, "text": "Python async",
                 "metadata": {"category": "prog", "page_id": "python-async"}},
                {"id": "python-async", "level": "l1", "distance": 0.4, "text": "Python async overview",
                 "metadata": {"category": "prog", "page_id": "python-async"}},
            ]

    retriever = HierarchicalRetriever(
        vector_store=DupVectorStore(), wiki_store=MockWikiStore(), alpha=0.5
    )
    results = await retriever.retrieve("Python async", top_k=5)
    # Should only have 1 unique page (deduped by category/page_id)
    assert len(results) == 1


@pytest.mark.asyncio
async def test_retriever_empty_results():
    """Empty vector store returns empty list."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStoreEmpty(), wiki_store=MockWikiStore(), alpha=0.5
    )
    results = await retriever.retrieve("anything", top_k=5)
    assert results == []


@pytest.mark.asyncio
async def test_retriever_category_from_metadata():
    """Category is properly extracted from vector store metadata."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStore(), wiki_store=MockWikiStore(), alpha=0.5
    )
    results = await retriever.retrieve("Python", top_k=5)
    for r in results:
        assert r["category"] == "programming"


@pytest.mark.asyncio
async def test_retriever_parent_score_with_overview():
    """Parent score should be 0.5 when category overview exists."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStore(), wiki_store=MockWikiStore(), alpha=0.5
    )
    # MockWikiStore returns _overview for "programming" category
    score = retriever._compute_parent_score("programming", "python-async")
    assert score == 0.5


@pytest.mark.asyncio
async def test_retriever_parent_score_without_overview():
    """Parent score should be 0.3 when no category overview exists."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStore(), wiki_store=MockWikiStoreNoOverview(), alpha=0.5
    )
    score = retriever._compute_parent_score("unknown-cat", "python-async")
    assert score == 0.3


@pytest.mark.asyncio
async def test_retriever_top_k_limit():
    """Results are limited to top_k."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStore(), wiki_store=MockWikiStore(), alpha=0.5
    )
    results = await retriever.retrieve("Python", top_k=1)
    assert len(results) <= 1


@pytest.mark.asyncio
async def test_retriever_legacy_format_no_metadata():
    """Retriever handles legacy vector store results without metadata."""
    retriever = HierarchicalRetriever(
        vector_store=MockVectorStoreNoMetadata(), wiki_store=MockWikiStore(), alpha=0.5
    )
    results = await retriever.retrieve("Python async", top_k=3)
    # Should still return results (with empty category)
    assert len(results) >= 1
    assert results[0]["page_id"] == "python-async"
