import asyncio
from app.agent.tools.base import Tool, ToolDef
from app.agent.llm_provider import ToolCall, ToolResult

_PERMISSION_DENIED = object()  # sentinel for permission-denied case


class ToolExecutor:
    def __init__(self, tools: list[Tool]):
        self._tools: dict[str, Tool] = {t.name: t for t in tools}

    def get_tool_defs(self) -> list[ToolDef]:
        return Tool.collect_defs(list(self._tools.values()))

    async def execute_batch(self, calls: list[ToolCall]) -> list[ToolResult]:
        """Execute tool calls. Concurrency-safe tools run in parallel via asyncio.gather."""
        if not calls:
            return []

        # Split into parallel-safe and serial
        parallel_calls = []
        serial_calls = []
        for tc in calls:
            tool = self._tools.get(tc.name)
            if not tool:
                parallel_calls.append((tc, None))  # will produce "Unknown tool" error
                continue
            if not tool.check_permissions(tc.arguments):
                parallel_calls.append((tc, _PERMISSION_DENIED))  # permission denied
                continue
            if tool.is_concurrency_safe(tc.arguments):
                parallel_calls.append((tc, tool))
            else:
                serial_calls.append((tc, tool))

        results = []

        # Parallel execution
        if parallel_calls:
            parallel_results = await asyncio.gather(*[
                self._execute_single(tc, tool) for tc, tool in parallel_calls
            ])
            results.extend(parallel_results)

        # Serial execution
        for tc, tool in serial_calls:
            result = await self._execute_single(tc, tool)
            results.append(result)

        return results

    async def _execute_single(self, tc: ToolCall, tool: Tool | None | object) -> ToolResult:
        if tool is None:
            return ToolResult(tool_call_id=tc.id, content=f"Unknown tool: {tc.name}", is_error=True)
        if tool is _PERMISSION_DENIED:
            return ToolResult(tool_call_id=tc.id, content=f"Permission denied for tool: {tc.name}", is_error=True)
        try:
            result = await tool.call(tc.arguments)
            result.tool_call_id = tc.id  # Map result back to the tool call
            return result
        except Exception as e:
            return ToolResult(tool_call_id=tc.id, content=str(e), is_error=True)
