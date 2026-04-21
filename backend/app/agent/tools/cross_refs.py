import re
from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult
from app.compiler.link_engine import LinkEngine


class FindCrossRefsTool(Tool):
    """Find entities that appear in multiple wiki pages within a category."""

    def __init__(self, wiki_store):
        self._store = wiki_store
        self._engine = LinkEngine()

    @property
    def name(self) -> str:
        return "find_cross_refs"

    @property
    def description(self) -> str:
        return "Find entities (wikilinks) that appear in multiple wiki pages within a category."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "Category to search for cross-references"},
            },
            "required": ["category"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel

        category = arguments["category"]
        pages: dict[str, str] = {}
        try:
            for page_id in self._store.list_pages(category):
                content = self._store.read_page(category, page_id, ContextLevel.DETAIL)
                if content:
                    pages[page_id] = content
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"Error reading pages: {e}",
                is_error=True,
            )

        if not pages:
            return ToolResult(
                tool_call_id="",
                content=f"No pages found in category '{category}'.",
            )

        cooccurrences = self._engine.find_cooccurrences(pages)
        if not cooccurrences:
            return ToolResult(
                tool_call_id="",
                content="No cross-references found (no entity appears in 2+ pages).",
            )

        lines = []
        for entity, page_ids in cooccurrences:
            lines.append(f"- [[{entity}]] appears in: {', '.join(page_ids)}")
        return ToolResult(tool_call_id="", content="\n".join(lines))


class UpdateCrossRefsTool(Tool):
    """Append wikilinks to a wiki page's content."""

    def __init__(self, wiki_store):
        self._store = wiki_store

    @property
    def name(self) -> str:
        return "update_cross_refs"

    @property
    def description(self) -> str:
        return "Append wikilinks to a wiki page's content to create cross-references."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "page_id": {"type": "string"},
                "new_links": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of entity names to add as wikilinks",
                },
            },
            "required": ["category", "page_id", "new_links"],
        }

    def is_readonly(self) -> bool:
        return False

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel, WikiPage, WikiPageMeta
        from datetime import date

        category = arguments["category"]
        page_id = arguments["page_id"]
        new_links = arguments["new_links"]

        content = self._store.read_page(category, page_id, ContextLevel.DETAIL)
        if content is None:
            return ToolResult(
                tool_call_id="",
                content=f"Page not found: {category}/{page_id}",
                is_error=True,
            )

        # Build wikilink string and append
        link_str = " ".join(f"[[{link}]]" for link in new_links)
        updated_content = content.rstrip() + f"\n\n## Cross-references\n{link_str}\n"

        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.DETAIL,
                created=date.today().isoformat(),
            ),
            content=updated_content,
        )
        self._store.write_page(page)
        return ToolResult(
            tool_call_id="",
            content=f"Cross-references updated for {category}/{page_id}: added {len(new_links)} links.",
        )
