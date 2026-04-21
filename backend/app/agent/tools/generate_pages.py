from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult, LLMMessage, LLMProvider
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel


class GenerateL2Tool(Tool):
    """Generate an L2 (detail-level) wiki page from raw content."""

    def __init__(self, wiki_store, llm: LLMProvider):
        self._store = wiki_store
        self._llm = llm

    @property
    def name(self) -> str:
        return "generate_l2"

    @property
    def description(self) -> str:
        return "Generate an L2 (detail-level) wiki page from raw content."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "page_id": {"type": "string"},
                "content": {"type": "string", "description": "Raw content for the L2 page"},
                "source_file": {"type": "string", "description": "Source file the content came from"},
            },
            "required": ["category", "page_id", "content", "source_file"],
        }

    def is_readonly(self) -> bool:
        return False

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from datetime import date

        category = arguments["category"]
        page_id = arguments["page_id"]
        content = arguments["content"]
        source_file = arguments["source_file"]

        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.DETAIL,
                source_file=source_file,
                created=date.today().isoformat(),
            ),
            content=content,
        )
        self._store.write_page(page)
        return ToolResult(
            tool_call_id="",
            content=f"L2 page generated: {category}/{page_id}",
        )


class GenerateL1Tool(Tool):
    """Generate an L1 (overview-level) wiki page from L2 content using LLM."""

    def __init__(self, wiki_store, llm: LLMProvider):
        self._store = wiki_store
        self._llm = llm

    @property
    def name(self) -> str:
        return "generate_l1"

    @property
    def description(self) -> str:
        return "Generate an L1 (overview) wiki page from L2 content using LLM."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "page_id": {"type": "string"},
                "l2_content": {"type": "string", "description": "L2 content to summarize into L1 overview"},
            },
            "required": ["category", "page_id", "l2_content"],
        }

    def is_readonly(self) -> bool:
        return False

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from datetime import date

        category = arguments["category"]
        page_id = arguments["page_id"]
        l2_content = arguments["l2_content"]

        prompt = (
            f"Based on the following L2 wiki page content, generate a structured L1 overview (~2000 tokens max).\n"
            f"Include: key findings list, entity overview, cross-reference summary.\n\n"
            f"L2 Content:\n{l2_content[:4000]}"
        )
        messages = [LLMMessage(role="user", content=prompt)]
        try:
            response = await self._llm.complete(messages)
            overview_text = response.content
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"L1 generation failed: {e}",
                is_error=True,
            )

        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.OVERVIEW,
                created=date.today().isoformat(),
            ),
            content=overview_text,
        )
        self._store.write_page(page)
        return ToolResult(
            tool_call_id="",
            content=f"L1 page generated: {category}/{page_id}",
        )


class GenerateL0Tool(Tool):
    """Generate an L0 (abstract-level) wiki page from L1 content using LLM."""

    def __init__(self, wiki_store, llm: LLMProvider):
        self._store = wiki_store
        self._llm = llm

    @property
    def name(self) -> str:
        return "generate_l0"

    @property
    def description(self) -> str:
        return "Generate an L0 (abstract) wiki page from L1 content using LLM."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "page_id": {"type": "string"},
                "l1_content": {"type": "string", "description": "L1 content to condense into L0 abstract"},
            },
            "required": ["category", "page_id", "l1_content"],
        }

    def is_readonly(self) -> bool:
        return False

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        from datetime import date

        category = arguments["category"]
        page_id = arguments["page_id"]
        l1_content = arguments["l1_content"]

        prompt = (
            f"Based on the following L1 overview, generate a concise L0 abstract (~100 tokens max).\n"
            f"Format: one-sentence definition followed by 3-5 key tags.\n\n"
            f"L1 Overview:\n{l1_content[:2000]}"
        )
        messages = [LLMMessage(role="user", content=prompt)]
        try:
            response = await self._llm.complete(messages)
            abstract_text = response.content
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"L0 generation failed: {e}",
                is_error=True,
            )

        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id,
                category=category,
                title=page_id.replace("-", " ").title(),
                context_level=ContextLevel.ABSTRACT,
                created=date.today().isoformat(),
            ),
            content=abstract_text,
        )
        self._store.write_page(page)
        return ToolResult(
            tool_call_id="",
            content=f"L0 page generated: {category}/{page_id}",
        )
