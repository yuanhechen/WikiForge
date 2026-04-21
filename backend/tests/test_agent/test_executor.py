import pytest
from app.agent.executor import ToolExecutor
from app.agent.tools.base import Tool, ToolResult


class EchoTool(Tool):
    @property
    def name(self): return "echo"
    @property
    def description(self): return "Echo input"
    def call(self, arguments): return ToolResult(content=arguments.get("text", ""))
    def is_readonly(self): return True


class WriteTool(Tool):
    @property
    def name(self): return "write"
    @property
    def description(self): return "Write data"
    def call(self, arguments): return ToolResult(content=f"Wrote: {arguments.get('data', '')}")
    def is_readonly(self): return False
    def is_concurrency_safe(self, args): return False


def test_parallel_readonly_execution():
    executor = ToolExecutor(tools=[EchoTool(), WriteTool()])
    calls = [
        {"id": "c1", "name": "echo", "arguments": {"text": "hello"}},
        {"id": "c2", "name": "echo", "arguments": {"text": "world"}},
    ]
    results = executor.execute_batch(calls)
    assert len(results) == 2


def test_write_operations_serialized():
    executor = ToolExecutor(tools=[EchoTool(), WriteTool()])
    calls = [
        {"id": "c1", "name": "write", "arguments": {"data": "a"}},
        {"id": "c2", "name": "write", "arguments": {"data": "b"}},
    ]
    results = executor.execute_batch(calls)
    assert len(results) == 2


def test_unknown_tool():
    executor = ToolExecutor(tools=[EchoTool()])
    calls = [{"id": "c1", "name": "nonexistent", "arguments": {}}]
    results = executor.execute_batch(calls)
    assert results[0]["is_error"] is True
