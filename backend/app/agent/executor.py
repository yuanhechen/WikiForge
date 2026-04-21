from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult
from typing import Any


class ToolExecutor:
    def __init__(self, tools: list[Tool]):
        self._tools = {t.name: t for t in tools}

    def get_tool(self, name: str) -> Tool | None:
        return self._tools.get(name)

    async def execute_batch(self, calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
        parallel_calls = []
        serial_calls = []
        for call in calls:
            tool = self._tools.get(call["name"])
            if tool and tool.is_concurrency_safe(call.get("arguments", {})):
                parallel_calls.append(call)
            else:
                serial_calls.append(call)

        results = []
        for call in parallel_calls:
            tool = self._tools[call["name"]]
            result = await tool.call(call.get("arguments", {}))
            results.append({"tool_call_id": call["id"], "content": result.content, "is_error": result.is_error})

        for call in serial_calls:
            tool = self._tools.get(call["name"])
            if tool:
                result = await tool.call(call.get("arguments", {}))
                results.append({"tool_call_id": call["id"], "content": result.content, "is_error": result.is_error})
            else:
                results.append({"tool_call_id": call["id"], "content": f"Unknown tool: {call['name']}", "is_error": True})

        return results
