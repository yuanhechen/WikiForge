import json
from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult, LLMMessage


class ExtractEntitiesTool(Tool):
    """Use LLM to extract entities, relations, and key arguments from text."""

    def __init__(self, llm: "LLMProvider"):
        self._llm = llm

    @property
    def name(self) -> str:
        return "extract_entities"

    @property
    def description(self) -> str:
        return "Extract entities, relations, and key arguments from text using LLM."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to extract entities from"},
                "category": {"type": "string", "description": "Category context for extraction"},
            },
            "required": ["text", "category"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        text = arguments["text"]
        category = arguments["category"]

        prompt = (
            f"You are an expert knowledge extractor. Given the following text from the "
            f"'{category}' category, extract:\n"
            f"1. **Entities**: Named entities (people, orgs, concepts, technologies, etc.)\n"
            f"2. **Relations**: Key relationships between entities\n"
            f"3. **Key Arguments**: Main arguments or claims made in the text\n\n"
            f"Return the result as a JSON object with keys 'entities', 'relations', and 'key_arguments'.\n\n"
            f"Text:\n{text[:6000]}"
        )

        messages = [LLMMessage(role="user", content=prompt)]

        try:
            response = await self._llm.complete(messages)
            return ToolResult(tool_call_id="", content=response.content)
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"Entity extraction failed: {e}",
                is_error=True,
            )
