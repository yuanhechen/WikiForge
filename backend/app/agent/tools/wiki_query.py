import re
from typing import Any
from app.agent.tools.base import Tool, ToolResult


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

    def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel

        content = self._store.read_page(
            arguments["category"], arguments["page_id"], ContextLevel.DETAIL
        )
        if content is None:
            return ToolResult(
                content=f"Page not found: {arguments['category']}/{arguments['page_id']}",
                is_error=True,
            )
        return ToolResult(content=content)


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

    def call(self, arguments: dict[str, Any]) -> ToolResult:
        pattern = arguments["pattern"]
        matches = []
        for category in self._store._get_categories():
            for page_id in self._store.list_pages(category):
                from app.models.wiki import ContextLevel

                content = self._store.read_page(category, page_id, ContextLevel.DETAIL)
                if content and re.search(pattern, content, re.IGNORECASE):
                    matches.append(f"--- {category}/{page_id} ---\n{content[:500]}\n")
        if not matches:
            return ToolResult(content="No matches found.")
        return ToolResult(content="\n".join(matches))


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

    def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel

        content = self._store.read_page(
            arguments["category"], arguments["page_id"], ContextLevel.ABSTRACT
        )
        if content is None:
            return ToolResult(content="Page not found.", is_error=True)
        return ToolResult(content=content)
