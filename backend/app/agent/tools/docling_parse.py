import asyncio
from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult


class DoclingParseTool(Tool):
    """Parse a document using Docling and return the text content."""

    def __init__(self, docling_store, raw_store):
        self._docling_store = docling_store
        self._raw_store = raw_store

    @property
    def name(self) -> str:
        return "docling_parse"

    @property
    def description(self) -> str:
        return "Parse a document file using Docling and return its text content."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to the document file to parse"},
            },
            "required": ["file_path"],
        }

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        file_path = arguments["file_path"]
        try:
            from docling.document_converter import DocumentConverter

            converter = DocumentConverter()
            result = await asyncio.to_thread(converter.convert, file_path)
            text = result.document.export_to_markdown()
            return ToolResult(tool_call_id="", content=text)
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"Failed to parse document: {e}",
                is_error=True,
            )
