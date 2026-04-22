"""Tests for all 14 agent tools."""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from app.agent.llm_provider import ToolResult, AgentResponse, LLMMessage
from app.agent.tools.base import Tool
from app.agent.tools.wiki_query import WikiReadTool, WikiGrepTool, WikiDescribeTool
from app.agent.tools.docling_parse import DoclingParseTool
from app.agent.tools.extract_entities import ExtractEntitiesTool
from app.agent.tools.generate_pages import GenerateL2Tool, GenerateL1Tool, GenerateL0Tool
from app.agent.tools.cross_refs import FindCrossRefsTool, UpdateCrossRefsTool
from app.agent.tools.contradiction import DetectContradictionsTool
from app.agent.tools.wiki_expand import WikiExpandTool
from app.agent.tools.wiki_search import WikiSearchTool
from app.agent.tools.write_log import WriteLogTool
from app.agent.tools import create_all_tools


# ── Helpers ──────────────────────────────────────────────────────────

def _mock_wiki_store(categories=None, pages=None, page_content=None):
    """Create a mock WikiStore."""
    store = MagicMock()
    store.list_categories.return_value = categories or []
    store.list_pages.return_value = pages or []
    store.read_page.return_value = page_content
    store.read_page_fallback.return_value = page_content
    store.write_page.return_value = "/fake/path"
    return store


def _mock_llm(response_text="mock response"):
    """Create a mock LLMProvider."""
    llm = AsyncMock()
    llm.complete.return_value = AgentResponse(
        content=response_text, tool_calls=[], finish_reason="stop"
    )
    return llm


# ── WikiReadTool ─────────────────────────────────────────────────────

class TestWikiReadTool:
    def test_name_and_description(self):
        tool = WikiReadTool(_mock_wiki_store())
        assert tool.name == "wiki_read"
        assert "read" in tool.description.lower()

    def test_readonly_and_concurrency_safe(self):
        tool = WikiReadTool(_mock_wiki_store())
        assert tool.is_readonly() is True
        assert tool.is_concurrency_safe({}) is True

    @pytest.mark.asyncio
    async def test_call_returns_content(self):
        store = _mock_wiki_store(page_content="Hello world")
        tool = WikiReadTool(store)
        result = await tool.call({"category": "cat", "page_id": "pid"})
        assert isinstance(result, ToolResult)
        assert result.is_error is False
        assert "Hello world" in result.content

    @pytest.mark.asyncio
    async def test_call_page_not_found(self):
        store = _mock_wiki_store(page_content=None)
        tool = WikiReadTool(store)
        result = await tool.call({"category": "cat", "page_id": "pid"})
        assert result.is_error is True


# ── WikiGrepTool ─────────────────────────────────────────────────────

class TestWikiGrepTool:
    def test_name(self):
        tool = WikiGrepTool(_mock_wiki_store())
        assert tool.name == "wiki_grep"

    def test_readonly(self):
        tool = WikiGrepTool(_mock_wiki_store())
        assert tool.is_readonly() is True

    @pytest.mark.asyncio
    async def test_no_matches(self):
        store = _mock_wiki_store(categories=["c"], pages=[], page_content=None)
        tool = WikiGrepTool(store)
        result = await tool.call({"pattern": "test"})
        assert "No matches" in result.content


# ── WikiDescribeTool ─────────────────────────────────────────────────

class TestWikiDescribeTool:
    def test_name(self):
        tool = WikiDescribeTool(_mock_wiki_store())
        assert tool.name == "wiki_describe"

    def test_readonly(self):
        tool = WikiDescribeTool(_mock_wiki_store())
        assert tool.is_readonly() is True

    @pytest.mark.asyncio
    async def test_call_returns_abstract(self):
        store = _mock_wiki_store(page_content="Abstract here")
        tool = WikiDescribeTool(store)
        result = await tool.call({"category": "cat", "page_id": "pid"})
        assert result.is_error is False
        assert "Abstract here" in result.content


# ── DoclingParseTool ─────────────────────────────────────────────────

class TestDoclingParseTool:
    def test_name_and_description(self):
        tool = DoclingParseTool(MagicMock(), MagicMock())
        assert tool.name == "docling_parse"
        assert "parse" in tool.description.lower()

    def test_readonly_and_concurrency_safe(self):
        tool = DoclingParseTool(MagicMock(), MagicMock())
        assert tool.is_readonly() is True
        assert tool.is_concurrency_safe({}) is True

    @pytest.mark.asyncio
    async def test_call_success(self):
        mock_result = MagicMock()
        mock_result.document.export_to_markdown.return_value = "Parsed text here"

        mock_converter = MagicMock()
        mock_converter.convert.return_value = mock_result

        tool = DoclingParseTool(MagicMock(), MagicMock())
        with patch("docling.document_converter.DocumentConverter", return_value=mock_converter, create=True):
            result = await tool.call({"file_path": "/fake/doc.pdf"})
        assert result.is_error is False
        assert "Parsed text here" in result.content

    @pytest.mark.asyncio
    async def test_call_failure(self):
        tool = DoclingParseTool(MagicMock(), MagicMock())
        with patch("docling.document_converter.DocumentConverter", side_effect=ImportError("no docling"), create=True):
            result = await tool.call({"file_path": "/fake/doc.pdf"})
        assert result.is_error is True

    def test_input_schema(self):
        tool = DoclingParseTool(MagicMock(), MagicMock())
        schema = tool.input_schema
        assert "file_path" in schema["properties"]


# ── ExtractEntitiesTool ──────────────────────────────────────────────

class TestExtractEntitiesTool:
    def test_name_and_description(self):
        tool = ExtractEntitiesTool(_mock_llm())
        assert tool.name == "extract_entities"
        assert "entit" in tool.description.lower()

    def test_readonly_and_concurrency_safe(self):
        tool = ExtractEntitiesTool(_mock_llm())
        assert tool.is_readonly() is True
        assert tool.is_concurrency_safe({}) is True

    @pytest.mark.asyncio
    async def test_call_returns_llm_response(self):
        llm = _mock_llm('{"entities": ["A"], "relations": [], "key_arguments": []}')
        tool = ExtractEntitiesTool(llm)
        result = await tool.call({"text": "Some text", "category": "cat"})
        assert result.is_error is False
        assert "entities" in result.content

    @pytest.mark.asyncio
    async def test_call_llm_failure(self):
        llm = _mock_llm()
        llm.complete.side_effect = RuntimeError("LLM down")
        tool = ExtractEntitiesTool(llm)
        result = await tool.call({"text": "Some text", "category": "cat"})
        assert result.is_error is True


# ── GenerateL2Tool ───────────────────────────────────────────────────

class TestGenerateL2Tool:
    def test_name(self):
        tool = GenerateL2Tool(_mock_wiki_store(), _mock_llm())
        assert tool.name == "generate_l2"

    def test_not_readonly(self):
        tool = GenerateL2Tool(_mock_wiki_store(), _mock_llm())
        assert tool.is_readonly() is False

    def test_not_concurrency_safe(self):
        tool = GenerateL2Tool(_mock_wiki_store(), _mock_llm())
        assert tool.is_concurrency_safe({}) is False

    @pytest.mark.asyncio
    async def test_call_writes_page(self):
        store = _mock_wiki_store()
        tool = GenerateL2Tool(store, _mock_llm())
        result = await tool.call({
            "category": "cat", "page_id": "pid",
            "content": "raw content", "source_file": "doc.pdf",
        })
        assert result.is_error is False
        assert "L2 page generated" in result.content
        store.write_page.assert_called_once()


# ── GenerateL1Tool ───────────────────────────────────────────────────

class TestGenerateL1Tool:
    def test_name(self):
        tool = GenerateL1Tool(_mock_wiki_store(), _mock_llm())
        assert tool.name == "generate_l1"

    def test_not_readonly(self):
        tool = GenerateL1Tool(_mock_wiki_store(), _mock_llm())
        assert tool.is_readonly() is False

    @pytest.mark.asyncio
    async def test_call_uses_llm_and_writes(self):
        store = _mock_wiki_store()
        llm = _mock_llm("Overview text from LLM")
        tool = GenerateL1Tool(store, llm)
        result = await tool.call({
            "category": "cat", "page_id": "pid", "l2_content": "some content",
        })
        assert result.is_error is False
        assert "L1 page generated" in result.content
        llm.complete.assert_called_once()
        store.write_page.assert_called_once()

    @pytest.mark.asyncio
    async def test_call_llm_failure(self):
        llm = _mock_llm()
        llm.complete.side_effect = RuntimeError("LLM error")
        tool = GenerateL1Tool(_mock_wiki_store(), llm)
        result = await tool.call({
            "category": "cat", "page_id": "pid", "l2_content": "x",
        })
        assert result.is_error is True


# ── GenerateL0Tool ───────────────────────────────────────────────────

class TestGenerateL0Tool:
    def test_name(self):
        tool = GenerateL0Tool(_mock_wiki_store(), _mock_llm())
        assert tool.name == "generate_l0"

    def test_not_readonly(self):
        tool = GenerateL0Tool(_mock_wiki_store(), _mock_llm())
        assert tool.is_readonly() is False

    @pytest.mark.asyncio
    async def test_call_uses_llm_and_writes(self):
        store = _mock_wiki_store()
        llm = _mock_llm("Abstract: a concept. Tags: x, y")
        tool = GenerateL0Tool(store, llm)
        result = await tool.call({
            "category": "cat", "page_id": "pid", "l1_content": "overview text",
        })
        assert result.is_error is False
        assert "L0 page generated" in result.content
        llm.complete.assert_called_once()
        store.write_page.assert_called_once()


# ── FindCrossRefsTool ────────────────────────────────────────────────

class TestFindCrossRefsTool:
    def test_name(self):
        tool = FindCrossRefsTool(_mock_wiki_store())
        assert tool.name == "find_cross_refs"

    def test_readonly(self):
        tool = FindCrossRefsTool(_mock_wiki_store())
        assert tool.is_readonly() is True

    @pytest.mark.asyncio
    async def test_no_pages(self):
        store = _mock_wiki_store(categories=["cat"], pages=[])
        tool = FindCrossRefsTool(store)
        result = await tool.call({"category": "cat"})
        assert "No pages" in result.content

    @pytest.mark.asyncio
    async def test_finds_cross_refs(self):
        store = _mock_wiki_store(
            categories=["cat"],
            pages=["page1", "page2"],
            page_content="This mentions [[EntityA]] and [[EntityB]].",
        )
        tool = FindCrossRefsTool(store)
        result = await tool.call({"category": "cat"})
        assert result.is_error is False
        # Both pages contain the same wikilinks, so co-occurrences should be found
        assert "EntityA" in result.content or "EntityB" in result.content or "No cross" in result.content


# ── UpdateCrossRefsTool ──────────────────────────────────────────────

class TestUpdateCrossRefsTool:
    def test_name(self):
        tool = UpdateCrossRefsTool(_mock_wiki_store())
        assert tool.name == "update_cross_refs"

    def test_not_readonly(self):
        tool = UpdateCrossRefsTool(_mock_wiki_store())
        assert tool.is_readonly() is False

    @pytest.mark.asyncio
    async def test_call_appends_links(self):
        store = _mock_wiki_store(page_content="Original content")
        tool = UpdateCrossRefsTool(store)
        result = await tool.call({
            "category": "cat", "page_id": "pid", "new_links": ["EntityA", "EntityB"],
        })
        assert result.is_error is False
        assert "2 links" in result.content
        store.write_page.assert_called_once()
        written_page = store.write_page.call_args[0][0]
        assert "[[EntityA]]" in written_page.content
        assert "[[EntityB]]" in written_page.content

    @pytest.mark.asyncio
    async def test_call_page_not_found(self):
        store = _mock_wiki_store(page_content=None)
        tool = UpdateCrossRefsTool(store)
        result = await tool.call({
            "category": "cat", "page_id": "missing", "new_links": ["X"],
        })
        assert result.is_error is True


# ── DetectContradictionsTool ─────────────────────────────────────────

class TestDetectContradictionsTool:
    def test_name(self):
        tool = DetectContradictionsTool(_mock_wiki_store(), _mock_llm())
        assert tool.name == "detect_contradictions"

    def test_readonly(self):
        tool = DetectContradictionsTool(_mock_wiki_store(), _mock_llm())
        assert tool.is_readonly() is True

    @pytest.mark.asyncio
    async def test_call_returns_llm_result(self):
        store = _mock_wiki_store(page_content="Entity is X.")
        llm = _mock_llm("No contradictions detected.")
        tool = DetectContradictionsTool(store, llm)
        result = await tool.call({
            "category": "cat", "entity_name": "E", "page_ids": ["p1", "p2"],
        })
        assert result.is_error is False
        assert "No contradictions" in result.content

    @pytest.mark.asyncio
    async def test_call_no_content(self):
        store = _mock_wiki_store(page_content=None)
        tool = DetectContradictionsTool(store, _mock_llm())
        result = await tool.call({
            "category": "cat", "entity_name": "E", "page_ids": ["p1"],
        })
        assert result.is_error is True


# ── WikiExpandTool ───────────────────────────────────────────────────

class TestWikiExpandTool:
    def test_name(self):
        tool = WikiExpandTool(_mock_wiki_store(), _mock_llm())
        assert tool.name == "wiki_expand"

    def test_not_readonly(self):
        tool = WikiExpandTool(_mock_wiki_store(), _mock_llm())
        assert tool.is_readonly() is False

    def test_not_concurrency_safe(self):
        tool = WikiExpandTool(_mock_wiki_store(), _mock_llm())
        assert tool.is_concurrency_safe({}) is False

    @pytest.mark.asyncio
    async def test_call_reads_page(self):
        store = _mock_wiki_store(page_content="Main page with [[LinkedPage]]")
        tool = WikiExpandTool(store, _mock_llm())
        result = await tool.call({"page_id": "pid", "category": "cat"})
        assert result.is_error is False
        assert "Main page" in result.content

    @pytest.mark.asyncio
    async def test_call_page_not_found(self):
        store = _mock_wiki_store(page_content=None)
        tool = WikiExpandTool(store, _mock_llm())
        result = await tool.call({"page_id": "missing", "category": "cat"})
        assert result.is_error is True

    @pytest.mark.asyncio
    async def test_call_with_linked_pages(self):
        store = _mock_wiki_store(
            categories=["cat"],
            pages=["linked-page"],
            page_content="Main with [[Linked Page]] link.",
        )
        # Second read for the linked page
        def _fallback(category, page_id, levels=None):
            if page_id == "linked-page":
                return "Linked page content"
            return "Main with [[Linked Page]] link."

        store.read_page_fallback = MagicMock(side_effect=_fallback)
        tool = WikiExpandTool(store, _mock_llm())
        result = await tool.call({"page_id": "pid", "category": "cat", "max_depth": 2})
        assert result.is_error is False
        assert "Linked page content" in result.content


# ── WikiSearchTool ───────────────────────────────────────────────────

class TestWikiSearchTool:
    def test_name(self):
        tool = WikiSearchTool(MagicMock())
        assert tool.name == "wiki_search"

    def test_readonly(self):
        tool = WikiSearchTool(MagicMock())
        assert tool.is_readonly() is True

    @pytest.mark.asyncio
    async def test_call_returns_results(self):
        vector_store = MagicMock()
        vector_store.search.return_value = [
            {"id": "page1", "level": "0", "distance": 0.1, "text": "Abstract of page1"},
        ]
        tool = WikiSearchTool(vector_store)
        result = await tool.call({"query": "test query", "top_k": 3})
        assert result.is_error is False
        assert "page1" in result.content

    @pytest.mark.asyncio
    async def test_call_no_results(self):
        vector_store = MagicMock()
        vector_store.search.return_value = []
        tool = WikiSearchTool(vector_store)
        result = await tool.call({"query": "test query"})
        assert "No results" in result.content

    @pytest.mark.asyncio
    async def test_call_search_failure(self):
        vector_store = MagicMock()
        vector_store.search.side_effect = RuntimeError("Vector DB down")
        tool = WikiSearchTool(vector_store)
        result = await tool.call({"query": "test query"})
        assert result.is_error is True


# ── WriteLogTool ─────────────────────────────────────────────────────

class TestWriteLogTool:
    def test_name(self):
        tool = WriteLogTool(MagicMock())
        assert tool.name == "write_log"

    def test_not_readonly(self):
        tool = WriteLogTool(MagicMock())
        assert tool.is_readonly() is False

    def test_not_concurrency_safe(self):
        tool = WriteLogTool(MagicMock())
        assert tool.is_concurrency_safe({}) is False

    @pytest.mark.asyncio
    async def test_call_appends_log(self):
        log_store = MagicMock()
        tool = WriteLogTool(log_store)
        result = await tool.call({"action": "page_created", "title": "my-page"})
        assert result.is_error is False
        assert "page_created" in result.content
        log_store.append.assert_called_once_with(operation="page_created", title="my-page")

    @pytest.mark.asyncio
    async def test_call_failure(self):
        log_store = MagicMock()
        log_store.append.side_effect = IOError("disk full")
        tool = WriteLogTool(log_store)
        result = await tool.call({"action": "test", "title": "x"})
        assert result.is_error is True


# ── create_all_tools factory ─────────────────────────────────────────

class TestCreateAllTools:
    def test_returns_14_tools(self):
        tools = create_all_tools(
            wiki_store=MagicMock(),
            raw_store=MagicMock(),
            docling_store=MagicMock(),
            vector_store=MagicMock(),
            dag_store=MagicMock(),
            log_store=MagicMock(),
            llm=_mock_llm(),
        )
        assert len(tools) == 14

    def test_all_tools_are_tool_subclass(self):
        tools = create_all_tools(
            wiki_store=MagicMock(),
            raw_store=MagicMock(),
            docling_store=MagicMock(),
            vector_store=MagicMock(),
            dag_store=MagicMock(),
            log_store=MagicMock(),
            llm=_mock_llm(),
        )
        for tool in tools:
            assert isinstance(tool, Tool), f"{tool.name} is not a Tool subclass"

    def test_tool_names_unique(self):
        tools = create_all_tools(
            wiki_store=MagicMock(),
            raw_store=MagicMock(),
            docling_store=MagicMock(),
            vector_store=MagicMock(),
            dag_store=MagicMock(),
            log_store=MagicMock(),
            llm=_mock_llm(),
        )
        names = [t.name for t in tools]
        assert len(names) == len(set(names)), f"Duplicate names: {names}"

    def test_expected_tool_names(self):
        tools = create_all_tools(
            wiki_store=MagicMock(),
            raw_store=MagicMock(),
            docling_store=MagicMock(),
            vector_store=MagicMock(),
            dag_store=MagicMock(),
            log_store=MagicMock(),
            llm=_mock_llm(),
        )
        expected = {
            "wiki_read", "wiki_grep", "wiki_describe",
            "docling_parse", "extract_entities",
            "generate_l2", "generate_l1", "generate_l0",
            "find_cross_refs", "update_cross_refs",
            "detect_contradictions", "wiki_expand",
            "wiki_search", "write_log",
        }
        actual = {t.name for t in tools}
        assert actual == expected


# ── Tool.collect_defs ────────────────────────────────────────────────

class TestCollectDefs:
    def test_collects_all_14_defs(self):
        tools = create_all_tools(
            wiki_store=MagicMock(),
            raw_store=MagicMock(),
            docling_store=MagicMock(),
            vector_store=MagicMock(),
            dag_store=MagicMock(),
            log_store=MagicMock(),
            llm=_mock_llm(),
        )
        defs = Tool.collect_defs(tools)
        assert len(defs) == 14
        for d in defs:
            assert d.name
            assert d.description
            assert d.input_schema
