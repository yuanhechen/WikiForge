from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult


class WikiSearchTool(Tool):
    """Search wiki pages using vector similarity (L0/L1 level)."""

    def __init__(self, vector_store):
        self._store = vector_store

    @property
    def name(self) -> str:
        return "wiki_search"

    @property
    def description(self) -> str:
        return "Search wiki pages by semantic similarity using vector retrieval."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query text"},
                "top_k": {
                    "type": "integer",
                    "description": "Number of top results to return (default 5)",
                    "default": 5,
                },
            },
            "required": ["query"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        query = arguments["query"]
        top_k = arguments.get("top_k", 5)

        try:
            results = self._store.search(query, top_k=top_k)
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"Search failed: {e}",
                is_error=True,
            )

        if not results:
            return ToolResult(tool_call_id="", content="No results found.")

        lines = []
        for r in results:
            page_id = r.get("id", "unknown")
            level = r.get("level", "?")
            distance = r.get("distance", 0.0)
            text = r.get("text", "")[:300]
            lines.append(f"[L{level}] {page_id} (distance={distance:.4f}):\n{text}\n")

        return ToolResult(tool_call_id="", content="\n".join(lines))
