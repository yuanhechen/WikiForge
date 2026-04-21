import pytest
from app.compiler.link_engine import LinkEngine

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
