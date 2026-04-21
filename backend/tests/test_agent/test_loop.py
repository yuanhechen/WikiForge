import pytest
from app.agent.loop import AgentLoop
from app.agent.executor import ToolExecutor
from app.agent.context import AgentContextAssembler
from app.agent.state import AgentState
from app.agent.llm_provider import LLMProvider, AgentResponse, LLMMessage, ToolCall, ToolResult, ToolDef
from app.agent.tools.base import Tool
from typing import AsyncGenerator, Any


class MockLLM(LLMProvider):
    """Mock LLM that returns a sequence of predetermined responses."""
    def __init__(self, responses: list[AgentResponse]):
        self.responses = responses
        self.call_count = 0

    async def stream(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AsyncGenerator[str, None]:
        resp = self.responses[min(self.call_count, len(self.responses) - 1)]
        yield resp.content

    async def complete(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AgentResponse:
        resp = self.responses[min(self.call_count, len(self.responses) - 1)]
        self.call_count += 1
        return resp


class EchoTool(Tool):
    @property
    def name(self): return "echo"

    @property
    def description(self): return "Echo input"

    @property
    def input_schema(self): return {
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"]
    }

    async def call(self, arguments):
        return ToolResult(tool_call_id="", content=f"Echo: {arguments.get('text', '')}")


class MockWikiStore:
    """Minimal mock for AgentContextAssembler."""
    def read_page(self, category, page_id, level):
        return None


@pytest.mark.asyncio
async def test_loop_exits_after_one_call_when_no_tool_calls():
    """LLM returns pure text with no tool_calls -> loop exits after one LLM call."""
    mock_llm = MockLLM(responses=[
        AgentResponse(content="Hello, I am done.", tool_calls=[], finish_reason="stop")
    ])
    executor = ToolExecutor(tools=[EchoTool()])
    assembler = AgentContextAssembler(wiki_store=MockWikiStore())
    loop = AgentLoop(llm=mock_llm, executor=executor, context_assembler=assembler, max_turns=10)

    result = await loop.run("test input")
    assert result == "Hello, I am done."
    assert mock_llm.call_count == 1


@pytest.mark.asyncio
async def test_loop_iterates_twice_with_tool_calls_then_text():
    """LLM returns tool_calls first, then pure text on second call -> loop iterates twice."""
    mock_llm = MockLLM(responses=[
        AgentResponse(
            content="I will use the echo tool.",
            tool_calls=[ToolCall(id="tc1", name="echo", arguments={"text": "hello"})],
            finish_reason="tool_use"
        ),
        AgentResponse(
            content="The echo result is: Echo: hello. Task complete.",
            tool_calls=[],
            finish_reason="stop"
        ),
    ])
    executor = ToolExecutor(tools=[EchoTool()])
    assembler = AgentContextAssembler(wiki_store=MockWikiStore())
    loop = AgentLoop(llm=mock_llm, executor=executor, context_assembler=assembler, max_turns=10)

    result = await loop.run("echo hello")
    assert "Task complete" in result
    assert mock_llm.call_count == 2


@pytest.mark.asyncio
async def test_loop_stops_at_max_turns():
    """LLM keeps returning tool_calls -> loop stops at max_turns and returns last content."""
    # Create many responses that all have tool_calls
    responses = [
        AgentResponse(
            content=f"Turn {i+1}",
            tool_calls=[ToolCall(id=f"tc{i}", name="echo", arguments={"text": f"msg{i}"})],
            finish_reason="tool_use"
        )
        for i in range(100)
    ]
    mock_llm = MockLLM(responses=responses)
    executor = ToolExecutor(tools=[EchoTool()])
    assembler = AgentContextAssembler(wiki_store=MockWikiStore())
    loop = AgentLoop(llm=mock_llm, executor=executor, context_assembler=assembler, max_turns=3)

    result = await loop.run("keep going")
    # Should stop after 3 turns, returning the content from the 3rd response
    assert "Turn 3" in result
    assert mock_llm.call_count == 3


@pytest.mark.asyncio
async def test_loop_appends_tool_results_to_state():
    """Verify tool results are appended to state messages after execution."""
    mock_llm = MockLLM(responses=[
        AgentResponse(
            content="Using echo.",
            tool_calls=[ToolCall(id="tc1", name="echo", arguments={"text": "test"})],
            finish_reason="tool_use"
        ),
        AgentResponse(content="Done.", tool_calls=[], finish_reason="stop"),
    ])
    executor = ToolExecutor(tools=[EchoTool()])
    assembler = AgentContextAssembler(wiki_store=MockWikiStore())
    loop = AgentLoop(llm=mock_llm, executor=executor, context_assembler=assembler, max_turns=10)
    state = AgentState()

    await loop.run("test", state=state)

    # Check messages: user, assistant (with tool_calls), tool result, assistant (final)
    assert len(state.messages) == 4
    assert state.messages[0].role == "user"
    assert state.messages[1].role == "assistant"
    assert state.messages[1].tool_calls is not None
    assert state.messages[2].role == "tool"
    assert state.messages[2].tool_result is not None
    assert "Echo: test" in state.messages[2].tool_result.content
    assert state.messages[3].role == "assistant"
    assert state.messages[3].content == "Done."


@pytest.mark.asyncio
async def test_loop_with_unknown_tool():
    """Tool call for nonexistent tool should produce error result, loop continues."""
    mock_llm = MockLLM(responses=[
        AgentResponse(
            content="Using unknown tool.",
            tool_calls=[ToolCall(id="tc1", name="nonexistent", arguments={})],
            finish_reason="tool_use"
        ),
        AgentResponse(content="I see the tool was unknown. Done.", tool_calls=[], finish_reason="stop"),
    ])
    executor = ToolExecutor(tools=[])  # No tools registered
    assembler = AgentContextAssembler(wiki_store=MockWikiStore())
    loop = AgentLoop(llm=mock_llm, executor=executor, context_assembler=assembler, max_turns=10)

    result = await loop.run("try unknown tool")
    assert "Done" in result
    assert mock_llm.call_count == 2
