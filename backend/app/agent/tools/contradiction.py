from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult, LLMMessage, LLMProvider


class DetectContradictionsTool(Tool):
    """Use LLM to detect contradictions between wiki pages about a shared entity."""

    def __init__(self, wiki_store, llm: LLMProvider):
        self._store = wiki_store
        self._llm = llm

    @property
    def name(self) -> str:
        return "detect_contradictions"

    @property
    def description(self) -> str:
        return "Detect contradictions in how different wiki pages describe a shared entity."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "entity_name": {"type": "string", "description": "Name of the shared entity to check"},
                "page_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of page IDs that mention the entity",
                },
            },
            "required": ["category", "entity_name", "page_ids"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from app.models.wiki import ContextLevel

        category = arguments["category"]
        entity_name = arguments["entity_name"]
        page_ids = arguments["page_ids"]

        # Collect relevant page content
        page_contents = []
        for pid in page_ids:
            content = self._store.read_page(category, pid, ContextLevel.OVERVIEW)
            if content is None:
                content = self._store.read_page(category, pid, ContextLevel.DETAIL)
            if content:
                page_contents.append(f"### Page: {pid}\n{content[:2000]}")

        if not page_contents:
            return ToolResult(
                tool_call_id="",
                content="No page content found for the given page IDs.",
                is_error=True,
            )

        combined = "\n\n".join(page_contents)
        prompt = (
            f"You are a knowledge consistency checker. The entity '{entity_name}' appears in "
            f"multiple wiki pages. Compare the descriptions across pages and identify any "
            f"contradictions or inconsistencies.\n\n"
            f"If contradictions exist, list them clearly. If no contradictions are found, "
            f"respond with 'No contradictions detected.'\n\n"
            f"Page contents:\n{combined[:8000]}"
        )

        messages = [LLMMessage(role="user", content=prompt)]

        try:
            response = await self._llm.complete(messages)
            return ToolResult(tool_call_id="", content=response.content)
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"Contradiction detection failed: {e}",
                is_error=True,
            )
