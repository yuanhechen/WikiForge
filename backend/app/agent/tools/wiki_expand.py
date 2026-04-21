import re
from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult, LLMMessage, LLMProvider


class WikiExpandTool(Tool):
    """Drill down into a wiki page and its linked pages, returning expanded content."""

    def __init__(self, wiki_store, llm: LLMProvider):
        self._store = wiki_store
        self._llm = llm

    @property
    def name(self) -> str:
        return "wiki_expand"

    @property
    def description(self) -> str:
        return "Expand a wiki page by reading it and its linked pages at detail level, returning concatenated content."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "page_id": {"type": "string", "description": "The page to expand"},
                "category": {"type": "string", "description": "Category of the page"},
                "max_depth": {
                    "type": "integer",
                    "description": "Maximum depth of expansion (default 2)",
                    "default": 2,
                },
            },
            "required": ["page_id", "category"],
        }

    def is_readonly(self) -> bool:
        return False  # Not concurrency-safe (spawns sub-agent conceptually)

    def is_concurrency_safe(self, arguments: dict[str, Any]) -> bool:
        return False

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel

        page_id = arguments["page_id"]
        category = arguments["category"]
        max_depth = arguments.get("max_depth", 2)

        # Read the main page at L2 (detail)
        main_content = self._store.read_page(category, page_id, ContextLevel.DETAIL)
        if main_content is None:
            return ToolResult(
                tool_call_id="",
                content=f"Page not found: {category}/{page_id}",
                is_error=True,
            )

        WIKILINK_PATTERN = re.compile(r"\[\[([^\]]+)\]\]")
        linked_pages = WIKILINK_PATTERN.findall(main_content)

        sections = [f"# {page_id}\n{main_content}"]

        if max_depth >= 2 and linked_pages:
            # Read linked pages (one level deep)
            all_pages = self._store.list_pages(category)
            for link in linked_pages:
                # Normalize link to page_id format
                link_id = link.strip().lower().replace(" ", "-")
                if link_id in all_pages:
                    linked_content = self._store.read_page(
                        category, link_id, ContextLevel.DETAIL
                    )
                    if linked_content:
                        sections.append(f"# {link_id}\n{linked_content}")

        expanded = "\n\n---\n\n".join(sections)
        return ToolResult(tool_call_id="", content=expanded)
