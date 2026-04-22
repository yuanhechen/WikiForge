import re
from typing import Any
from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult


class WikiReadTool(Tool):
    def __init__(self, wiki_store):
        self._store = wiki_store

    @property
    def name(self) -> str:
        return "wiki_read"

    @property
    def description(self) -> str:
        return "Read the full content of a wiki page."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "page_id": {"type": "string"},
            },
            "required": ["category", "page_id"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel

        content = self._store.read_page_fallback(
            arguments["category"], arguments["page_id"],
            levels=(ContextLevel.DETAIL, ContextLevel.OVERVIEW, ContextLevel.ABSTRACT),
        )
        if content is None:
            return ToolResult(
                tool_call_id="",
                content=f"Page not found: {arguments['category']}/{arguments['page_id']}",
                is_error=True,
            )
        return ToolResult(tool_call_id="", content=content)


class WikiGrepTool(Tool):
    def __init__(self, wiki_store):
        self._store = wiki_store

    @property
    def name(self) -> str:
        return "wiki_grep"

    @property
    def description(self) -> str:
        return "Search wiki pages by regex pattern."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "pattern": {"type": "string"},
            },
            "required": ["pattern"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        pattern = arguments["pattern"]
        matches = []
        for category in self._store.list_categories():
            for page_id in self._store.list_pages(category):
                content = self._store.read_page_fallback(category, page_id)
                if content and re.search(pattern, content, re.IGNORECASE):
                    matches.append(f"--- {category}/{page_id} ---\n{content[:500]}\n")
        if not matches:
            return ToolResult(tool_call_id="", content="No matches found.")
        return ToolResult(tool_call_id="", content="\n".join(matches))


class WikiDescribeTool(Tool):
    def __init__(self, wiki_store):
        self._store = wiki_store

    @property
    def name(self) -> str:
        return "wiki_describe"

    @property
    def description(self) -> str:
        return "Get metadata and abstract for a wiki page."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "page_id": {"type": "string"},
            },
            "required": ["category", "page_id"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel

        content = self._store.read_page_fallback(
            arguments["category"], arguments["page_id"],
            levels=(ContextLevel.ABSTRACT, ContextLevel.OVERVIEW, ContextLevel.DETAIL),
        )
        if content is None:
            return ToolResult(tool_call_id="", content="Page not found.", is_error=True)
        return ToolResult(tool_call_id="", content=content)
