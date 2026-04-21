from typing import Any

from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult


class WriteLogTool(Tool):
    """Append an entry to the operation log."""

    def __init__(self, log_store):
        self._store = log_store

    @property
    def name(self) -> str:
        return "write_log"

    @property
    def description(self) -> str:
        return "Append an entry to the operation log to record an action."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "action": {"type": "string", "description": "The action performed (e.g. 'page_created', 'contradiction_found')"},
                "title": {"type": "string", "description": "Title or identifier of the subject"},
            },
            "required": ["action", "title"],
        }

    def is_readonly(self) -> bool:
        return False

    async def call(self, arguments: dict[str, Any]) -> ToolResult:
        action = arguments["action"]
        title = arguments["title"]

        try:
            self._store.append(operation=action, title=title)
            return ToolResult(
                tool_call_id="",
                content=f"Log entry recorded: [{action}] {title}",
            )
        except Exception as e:
            return ToolResult(
                tool_call_id="",
                content=f"Failed to write log: {e}",
                is_error=True,
            )
