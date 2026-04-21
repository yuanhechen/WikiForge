import pytest
from app.agent.executor import ToolExecutor
from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolResult


class EchoTool(Tool):
    @property
    def name(self): return "echo"
    @property
    def description(self): return "Echo input"
    async def call(self, arguments): return ToolResult(tool_call_id="", content=arguments.get("text", ""))
    def is_readonly(self): return True


class WriteTool(Tool):
    @property
    def name(self): return "write"
    @property
    def description(self): return "Write data"
    async def call(self, arguments): return ToolResult(tool_call_id="", content=f"Wrote: {arguments.get('data', '')}")
    def is_readonly(self): return False
    def is_concurrency_safe(self, args): return False


@pytest.mark.asyncio
async def test_parallel_readonly_execution():
    executor = ToolExecutor(tools=[EchoTool(), WriteTool()])
    calls = [
        {"id": "c1", "name": "echo", "arguments": {"text": "hello"}},
        {"id": "c2", "name": "echo", "arguments": {"text": "world"}},
    ]
    results = await executor.execute_batch(calls)
    assert len(results) == 2


@pytest.mark.asyncio
async def test_write_operations_serialized():
    executor = ToolExecutor(tools=[EchoTool(), WriteTool()])
    calls = [
        {"id": "c1", "name": "write", "arguments": {"data": "a"}},
        {"id": "c2", "name": "write", "arguments": {"data": "b"}},
    ]
    results = await executor.execute_batch(calls)
    assert len(results) == 2


@pytest.mark.asyncio
async def test_unknown_tool():
    executor = ToolExecutor(tools=[EchoTool()])
    calls = [{"id": "c1", "name": "nonexistent", "arguments": {}}]
    results = await executor.execute_batch(calls)
    assert results[0]["is_error"] is True
