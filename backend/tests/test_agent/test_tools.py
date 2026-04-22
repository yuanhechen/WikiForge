import pytest
from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult
from app.agent.tools.wiki_query import WikiReadTool, WikiGrepTool, WikiDescribeTool
from app.models.wiki import ContextLevel


class MockWikiStore:
    def __init__(self):
        self.pages = {
            "prog/python-async": "# Python Async\n\nContent about [[asyncio]].",
            "prog/rust-memory": "# Rust Memory\n\nSafe memory management.",
        }
        # Level-aware store: _overview only has OVERVIEW level
        self.level_pages = {}

    def read_page(self, category, page_id, level):
        key = (category, page_id, level.value)
        if key in self.level_pages:
            return self.level_pages[key]
        return self.pages.get(f"{category}/{page_id}")

    def read_page_fallback(self, category, page_id, levels=None):
        if levels is None:
            levels = (ContextLevel.DETAIL, ContextLevel.OVERVIEW, ContextLevel.ABSTRACT)
        for level in levels:
            content = self.read_page(category, page_id, level)
            if content is not None:
                return content
        return None

    def list_pages(self, category):
        return ["python-async", "rust-memory"]

    def list_categories(self):
        return ["prog"]


def test_tool_base_interface():
    tool = WikiReadTool(wiki_store=MockWikiStore())
    assert tool.name == "wiki_read"
    assert tool.is_readonly() is True
    assert tool.is_concurrency_safe({}) is True


@pytest.mark.asyncio
async def test_wiki_read_tool():
    tool = WikiReadTool(wiki_store=MockWikiStore())
    result = await tool.call({"category": "prog", "page_id": "python-async"})
    assert "Python Async" in result.content
    assert result.is_error is False


@pytest.mark.asyncio
async def test_wiki_read_not_found():
    tool = WikiReadTool(wiki_store=MockWikiStore())
    result = await tool.call({"category": "prog", "page_id": "nonexistent"})
    assert result.is_error is True


@pytest.mark.asyncio
async def test_wiki_grep_tool():
    tool = WikiGrepTool(wiki_store=MockWikiStore())
    result = await tool.call({"pattern": "asyncio"})
    assert "asyncio" in result.content


@pytest.mark.asyncio
async def test_wiki_describe_tool():
    tool = WikiDescribeTool(wiki_store=MockWikiStore())
    result = await tool.call({"category": "prog", "page_id": "python-async"})
    assert result.is_error is False


def test_tool_result_dataclass():
    tr = ToolResult(tool_call_id="tc1", content="test", is_error=False)
    assert tr.content == "test"
    assert tr.tool_call_id == "tc1"


# --- WikiReadTool fallback for pages without DETAIL level ---

class LevelAwareWikiStore:
    """WikiStore where _overview only has OVERVIEW level (no DETAIL)."""
    def __init__(self):
        self.level_pages = {
            ("prog", "python-async", ContextLevel.DETAIL): "# Python Async Detail\n\nContent about [[asyncio]].",
            ("prog", "python-async", ContextLevel.OVERVIEW): "# Python Async Overview",
            ("prog", "python-async", ContextLevel.ABSTRACT): "Python async programming. Tags: python, async",
            ("prog", "_overview", ContextLevel.OVERVIEW): "# Prog Category Overview\n\nA synthesis of all pages.",
        }

    def read_page(self, category, page_id, level):
        return self.level_pages.get((category, page_id, level))

    def read_page_fallback(self, category, page_id, levels=None):
        if levels is None:
            levels = (ContextLevel.DETAIL, ContextLevel.OVERVIEW, ContextLevel.ABSTRACT)
        for level in levels:
            content = self.read_page(category, page_id, level)
            if content is not None:
                return content
        return None

    def list_pages(self, category):
        return ["python-async", "_overview"]

    def list_categories(self):
        return ["prog"]


@pytest.mark.asyncio
async def test_wiki_read_fallback_to_overview():
    """WikiReadTool should fall back to OVERVIEW when DETAIL is not available."""
    store = LevelAwareWikiStore()
    tool = WikiReadTool(wiki_store=store)
    result = await tool.call({"category": "prog", "page_id": "_overview"})
    assert result.is_error is False
    assert "Category Overview" in result.content


@pytest.mark.asyncio
async def test_wiki_read_fallback_to_abstract():
    """WikiReadTool should fall back to ABSTRACT when DETAIL and OVERVIEW are not available."""
    store = LevelAwareWikiStore()
    # Remove both DETAIL and OVERVIEW so the fallback reaches ABSTRACT
    del store.level_pages[("prog", "python-async", ContextLevel.DETAIL)]
    del store.level_pages[("prog", "python-async", ContextLevel.OVERVIEW)]
    tool = WikiReadTool(wiki_store=store)
    result = await tool.call({"category": "prog", "page_id": "python-async"})
    assert result.is_error is False
    assert "async programming" in result.content


@pytest.mark.asyncio
async def test_wiki_describe_fallback_for_overview_page():
    """WikiDescribeTool should fall back to OVERVIEW when ABSTRACT is not available."""
    store = LevelAwareWikiStore()
    tool = WikiDescribeTool(wiki_store=store)
    result = await tool.call({"category": "prog", "page_id": "_overview"})
    assert result.is_error is False
    assert "Category Overview" in result.content
