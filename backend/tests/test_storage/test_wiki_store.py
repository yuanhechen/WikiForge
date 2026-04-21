import pytest
from app.storage.wiki_store import WikiStore
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel

@pytest.fixture
def wiki_store(tmp_path):
    return WikiStore(base_path=str(tmp_path / "wiki"))

def test_write_l2_page(wiki_store):
    page = WikiPage(
        meta=WikiPageMeta(
            page_id="python-async",
            category="programming",
            title="Python Async",
            context_level=ContextLevel.DETAIL,
            tags=["python"],
        ),
        content="# Python Async\n\nDetailed content here.",
    )
    path = wiki_store.write_page(page)
    assert "topics/programming/python-async/content.md" in path

def test_read_l2_page(wiki_store):
    page = WikiPage(
        meta=WikiPageMeta(
            page_id="python-async",
            category="programming",
            title="Python Async",
            context_level=ContextLevel.DETAIL,
        ),
        content="# Test",
    )
    wiki_store.write_page(page)
    loaded = wiki_store.read_page("programming", "python-async", ContextLevel.DETAIL)
    assert loaded is not None
    assert "# Test" in loaded

def test_write_and_read_l0(wiki_store):
    page = WikiPage(
        meta=WikiPageMeta(
            page_id="python-async",
            category="programming",
            title="Python Async",
            context_level=ContextLevel.ABSTRACT,
        ),
        content="Python async programming patterns.",
    )
    wiki_store.write_page(page)
    loaded = wiki_store.read_page("programming", "python-async", ContextLevel.ABSTRACT)
    assert "Python async programming patterns." in loaded

def test_list_pages(wiki_store):
    for pid in ["a", "b"]:
        wiki_store.write_page(WikiPage(
            meta=WikiPageMeta(page_id=pid, category="prog", title=pid, context_level=ContextLevel.DETAIL),
            content=f"# {pid}",
        ))
    pages = wiki_store.list_pages("prog")
    assert len(pages) == 2
