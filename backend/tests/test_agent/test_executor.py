import pytest
from app.agent.executor import ToolExecutor
from app.agent.tools.base import Tool
from app.agent.llm_provider import ToolCall, ToolResult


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
        ToolCall(id="c1", name="echo", arguments={"text": "hello"}),
        ToolCall(id="c2", name="echo", arguments={"text": "world"}),
    ]
    results = await executor.execute_batch(calls)
    assert len(results) == 2
    assert all(isinstance(r, ToolResult) for r in results)


@pytest.mark.asyncio
async def test_write_operations_serialized():
    executor = ToolExecutor(tools=[EchoTool(), WriteTool()])
    calls = [
        ToolCall(id="c1", name="write", arguments={"data": "a"}),
        ToolCall(id="c2", name="write", arguments={"data": "b"}),
    ]
    results = await executor.execute_batch(calls)
    assert len(results) == 2
    assert all(isinstance(r, ToolResult) for r in results)


@pytest.mark.asyncio
async def test_unknown_tool():
    executor = ToolExecutor(tools=[EchoTool()])
    calls = [ToolCall(id="c1", name="nonexistent", arguments={})]
    results = await executor.execute_batch(calls)
    assert results[0].is_error is True
    assert "Unknown tool" in results[0].content


@pytest.mark.asyncio
async def test_execute_batch_empty():
    executor = ToolExecutor(tools=[EchoTool()])
    results = await executor.execute_batch([])
    assert results == []


@pytest.mark.asyncio
async def test_tool_call_id_mapping():
    executor = ToolExecutor(tools=[EchoTool()])
    calls = [ToolCall(id="my-call-id", name="echo", arguments={"text": "hi"})]
    results = await executor.execute_batch(calls)
    assert results[0].tool_call_id == "my-call-id"
    assert results[0].content == "hi"


@pytest.mark.asyncio
async def test_get_tool_defs():
    executor = ToolExecutor(tools=[EchoTool(), WriteTool()])
    defs = executor.get_tool_defs()
    assert len(defs) == 2
    names = {d.name for d in defs}
    assert names == {"echo", "write"}
