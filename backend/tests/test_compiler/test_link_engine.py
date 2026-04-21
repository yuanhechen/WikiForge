import pytest
from app.compiler.link_engine import LinkEngine
from app.agent.llm_provider import AgentResponse


def test_extract_wikilinks():
    engine = LinkEngine()
    content = "See [[Python Async]] and [[Rust Memory Safety]] for details."
    links = engine.extract_wikilinks(content)
    assert "Python Async" in links
    assert "Rust Memory Safety" in links


def test_find_entity_cooccurrence():
    engine = LinkEngine()
    pages = {
        "a": "Python and [[asyncio]] are great for concurrency.",
        "b": "The [[asyncio]] library supports async patterns.",
    }
    pairs = engine.find_cooccurrences(pages)
    assert any("asyncio" in str(p) for p in pairs)


def test_no_cooccurrence():
    engine = LinkEngine()
    pages = {
        "a": "Python and [[asyncio]] are great.",
        "b": "Rust and [[ownership]] are great.",
    }
    pairs = engine.find_cooccurrences(pages)
    assert len(pairs) == 0


class MockLLM:
    def __init__(self, responses=None):
        self._responses = responses or {}
        self._call_count = 0

    async def complete(self, messages, **kwargs):
        self._call_count += 1
        content = messages[0].content if messages else ""
        # Check if asking about contradictions
        if "contradiction" in content.lower() or "CONTRADICTION" in content:
            # Return contradiction for entities that appear in multiple pages
            if "asyncio" in content.lower():
                return AgentResponse(
                    content="CONTRADICTION: asyncio is described as single-threaded in one page but multi-threaded in another",
                    tool_calls=[], finish_reason="stop",
                )
            else:
                return AgentResponse(
                    content="NO_CONTRADICTION",
                    tool_calls=[], finish_reason="stop",
                )
        return AgentResponse(content="Generic response", tool_calls=[], finish_reason="stop")


class MockWikiStore:
    def __init__(self, pages=None):
        self._pages = pages or {}

    def list_pages(self, category):
        page_ids = set()
        for (cat, pid) in self._pages:
            if cat == category:
                page_ids.add(pid)
        return list(page_ids)

    def read_page(self, category, page_id, level):
        from app.models.wiki import ContextLevel
        key = (category, page_id)
        if level == ContextLevel.DETAIL:
            return self._pages.get(key)
        if level == ContextLevel.ABSTRACT:
            return f"Abstract for {page_id}"
        return None


class MockVectorStore:
    def __init__(self, results=None):
        self._results = results or []

    def search(self, query, top_k=10, filter_meta=None):
        return self._results


@pytest.mark.asyncio
async def test_find_semantic_similar_from_pages():
    engine = LinkEngine()

    wiki_store = MockWikiStore(pages={
        ("tech", "python"): "Python is a high-level programming language. It supports async programming.",
        ("tech", "rust"): "Rust is a systems programming language. It focuses on memory safety.",
    })

    vector_store = MockVectorStore(results=[
        {"id": "rust", "distance": 0.1, "text": "Abstract for rust"},
    ])

    candidates = await engine.find_semantic_similar_from_pages(
        vector_store, wiki_store, "tech", threshold=0.8,
    )
    # With distance 0.1, similarity = 0.9, which is > 0.8
    assert len(candidates) >= 1
    assert candidates[0]["similarity"] >= 0.8


@pytest.mark.asyncio
async def test_find_semantic_similar_from_pages_empty():
    engine = LinkEngine()
    wiki_store = MockWikiStore()
    vector_store = MockVectorStore()

    candidates = await engine.find_semantic_similar_from_pages(
        vector_store, wiki_store, "empty-cat", threshold=0.8,
    )
    assert len(candidates) == 0


@pytest.mark.asyncio
async def test_detect_contradictions():
    engine = LinkEngine()
    llm = MockLLM()
    wiki_store = MockWikiStore(pages={
        ("tech", "page-a"): "The [[asyncio]] library uses a single-threaded event loop for concurrency.",
        ("tech", "page-b"): "The [[asyncio]] library supports multi-threaded async patterns for parallelism.",
    })

    contradictions = await engine.detect_contradictions(llm, wiki_store, "tech")
    assert len(contradictions) >= 1
    assert contradictions[0]["entity"] == "asyncio"
    assert len(contradictions[0]["pages"]) >= 2


@pytest.mark.asyncio
async def test_detect_contradictions_no_shared_entities():
    engine = LinkEngine()
    llm = MockLLM()
    wiki_store = MockWikiStore(pages={
        ("tech", "page-a"): "Python and [[asyncio]] are great.",
        ("tech", "page-b"): "Rust and [[ownership]] are great.",
    })

    contradictions = await engine.detect_contradictions(llm, wiki_store, "tech")
    assert len(contradictions) == 0  # No shared entities


@pytest.mark.asyncio
async def test_detect_contradictions_no_llm():
    engine = LinkEngine()
    wiki_store = MockWikiStore(pages={
        ("tech", "page-a"): "The [[asyncio]] library is single-threaded.",
        ("tech", "page-b"): "The [[asyncio]] library is multi-threaded.",
    })

    contradictions = await engine.detect_contradictions(None, wiki_store, "tech")
    assert len(contradictions) == 0  # No LLM means no contradiction detection


@pytest.mark.asyncio
async def test_detect_contradictions_empty_category():
    engine = LinkEngine()
    llm = MockLLM()
    wiki_store = MockWikiStore()

    contradictions = await engine.detect_contradictions(llm, wiki_store, "empty")
    assert len(contradictions) == 0


def test_generate_contradictions_md_with_items():
    engine = LinkEngine()
    contradictions = [
        {"entity": "asyncio", "pages": ["page-a", "page-b"], "description": "Conflicting thread model"},
        {"entity": "GIL", "pages": ["page-c", "page-d"], "description": "Inconsistent GIL behavior"},
    ]
    md = engine.generate_contradictions_md(contradictions)
    assert "# Contradictions" in md
    assert "asyncio" in md
    assert "GIL" in md
    assert "[[page-a]]" in md
    assert "Conflicting thread model" in md


def test_generate_contradictions_md_empty():
    engine = LinkEngine()
    md = engine.generate_contradictions_md([])
    assert "# Contradictions" in md
    assert "No contradictions" in md


def test_extract_relevant_sentences():
    engine = LinkEngine()
    content = "Python is great. The asyncio library handles concurrency. Asyncio uses an event loop. Rust is different."
    result = engine._extract_relevant_sentences(content, "asyncio")
    assert "asyncio" in result.lower()


def test_extract_relevant_sentences_wikilink():
    engine = LinkEngine()
    content = "Python is great. The [[asyncio]] library handles concurrency. Asyncio uses an event loop."
    result = engine._extract_relevant_sentences(content, "asyncio")
    assert "asyncio" in result.lower()
