import pytest
from app.agent.tools.base import Tool, ToolResult
from app.agent.tools.wiki_query import WikiReadTool, WikiGrepTool, WikiDescribeTool


class MockWikiStore:
    def __init__(self):
        self.pages = {
            "prog/python-async": "# Python Async\n\nContent about [[asyncio]].",
            "prog/rust-memory": "# Rust Memory\n\nSafe memory management.",
        }

    def read_page(self, category, page_id, level):
        return self.pages.get(f"{category}/{page_id}")

    def list_pages(self, category):
        return ["python-async", "rust-memory"]

    def _get_categories(self):
        return ["prog"]


def test_tool_base_interface():
    tool = WikiReadTool(wiki_store=MockWikiStore())
    assert tool.name == "wiki_read"
    assert tool.is_readonly() is True
    assert tool.is_concurrency_safe({}) is True


def test_wiki_read_tool():
    tool = WikiReadTool(wiki_store=MockWikiStore())
    result = tool.call({"category": "prog", "page_id": "python-async"})
    assert "Python Async" in result.content
    assert result.is_error is False


def test_wiki_read_not_found():
    tool = WikiReadTool(wiki_store=MockWikiStore())
    result = tool.call({"category": "prog", "page_id": "nonexistent"})
    assert result.is_error is True


def test_wiki_grep_tool():
    tool = WikiGrepTool(wiki_store=MockWikiStore())
    result = tool.call({"pattern": "asyncio"})
    assert "asyncio" in result.content


def test_wiki_describe_tool():
    tool = WikiDescribeTool(wiki_store=MockWikiStore())
    result = tool.call({"category": "prog", "page_id": "python-async"})
    assert result.is_error is False


def test_tool_result_dataclass():
    tr = ToolResult(content="test", is_error=False)
    assert tr.content == "test"
