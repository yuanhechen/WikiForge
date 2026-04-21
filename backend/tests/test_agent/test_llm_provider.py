import pytest
from app.agent.llm_provider import (
    LLMProvider, OpenAIProvider, AnthropicProvider,
    ToolCall, ToolResult, LLMMessage, ToolDef, AgentResponse,
)

# --- Mock Provider for testing the ABC ---

class MockProvider(LLMProvider):
    async def stream(self, messages, tools=None, **kwargs):
        yield "test response"

    async def complete(self, messages, tools=None, **kwargs):
        return AgentResponse(content="test response", tool_calls=[], finish_reason="stop")


# --- Existing dataclass tests ---

def test_openai_provider_init():
    provider = OpenAIProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o")
    assert provider.model == "gpt-4o"

def test_anthropic_provider_init():
    provider = AnthropicProvider(api_key="sk-ant-test", model="claude-sonnet-4-6")
    assert provider.model == "claude-sonnet-4-6"

def test_tool_call_dataclass():
    tc = ToolCall(id="tc-1", name="wiki_read", arguments={"page_id": "python-async"})
    assert tc.name == "wiki_read"
    assert tc.arguments["page_id"] == "python-async"

def test_tool_result_dataclass():
    tr = ToolResult(tool_call_id="tc-1", content="Page content", is_error=False)
    assert tr.content == "Page content"
    assert tr.is_error is False

def test_llm_message_dataclass():
    msg = LLMMessage(role="user", content="Hello")
    assert msg.role == "user"
    assert msg.content == "Hello"

def test_tool_def_dataclass():
    td = ToolDef(name="wiki_read", description="Read a wiki page", input_schema={"type": "object"})
    assert td.name == "wiki_read"


# --- AgentResponse dataclass tests ---

def test_agent_response_with_no_tool_calls():
    resp = AgentResponse(content="Hello world", tool_calls=[], finish_reason="stop")
    assert resp.content == "Hello world"
    assert resp.tool_calls == []
    assert resp.finish_reason == "stop"

def test_agent_response_with_tool_calls():
    tc = ToolCall(id="tc-1", name="wiki_read", arguments={"page_id": "python"})
    resp = AgentResponse(content="", tool_calls=[tc], finish_reason="tool_use")
    assert resp.content == ""
    assert len(resp.tool_calls) == 1
    assert resp.tool_calls[0].name == "wiki_read"
    assert resp.finish_reason == "tool_use"


# --- Mock provider tests ---

@pytest.mark.asyncio
async def test_mock_provider_stream():
    provider = MockProvider()
    chunks = []
    async for chunk in provider.stream(messages=[]):
        chunks.append(chunk)
    assert chunks == ["test response"]

@pytest.mark.asyncio
async def test_mock_provider_complete_no_tools():
    provider = MockProvider()
    resp = await provider.complete(messages=[LLMMessage(role="user", content="Hi")])
    assert isinstance(resp, AgentResponse)
    assert resp.content == "test response"
    assert resp.tool_calls == []
    assert resp.finish_reason == "stop"


# --- OpenAI _convert_messages / _convert_tools tests ---

def test_openai_convert_messages_basic():
    provider = OpenAIProvider(api_key="sk-test")
    messages = [
        LLMMessage(role="system", content="You are helpful"),
        LLMMessage(role="user", content="Hello"),
        LLMMessage(role="assistant", content="Hi there"),
    ]
    result = provider._convert_messages(messages)
    assert result[0] == {"role": "system", "content": "You are helpful"}
    assert result[1] == {"role": "user", "content": "Hello"}
    assert result[2] == {"role": "assistant", "content": "Hi there"}

def test_openai_convert_messages_with_tool_result():
    provider = OpenAIProvider(api_key="sk-test")
    messages = [
        LLMMessage(role="tool", tool_result=ToolResult(tool_call_id="tc-1", content="page content")),
    ]
    result = provider._convert_messages(messages)
    assert result[0] == {"role": "tool", "tool_call_id": "tc-1", "content": "page content"}

def test_openai_convert_messages_with_tool_calls():
    provider = OpenAIProvider(api_key="sk-test")
    tc = ToolCall(id="tc-1", name="wiki_read", arguments={"page_id": "test"})
    messages = [
        LLMMessage(role="assistant", content="", tool_calls=[tc]),
    ]
    result = provider._convert_messages(messages)
    assert result[0]["role"] == "assistant"
    assert len(result[0]["tool_calls"]) == 1
    assert result[0]["tool_calls"][0]["function"]["name"] == "wiki_read"

def test_openai_convert_tools():
    provider = OpenAIProvider(api_key="sk-test")
    tools = [ToolDef(name="wiki_read", description="Read wiki", input_schema={"type": "object"})]
    result = provider._convert_tools(tools)
    assert len(result) == 1
    assert result[0]["type"] == "function"
    assert result[0]["function"]["name"] == "wiki_read"

def test_openai_parse_tool_calls_empty():
    provider = OpenAIProvider(api_key="sk-test")
    # Response without choices
    class FakeResponse:
        pass
    assert provider._parse_tool_calls(FakeResponse()) == []

def test_openai_parse_tool_calls_with_tool_calls():
    provider = OpenAIProvider(api_key="sk-test")

    class FakeFunc:
        name = "wiki_read"
        arguments = '{"page_id": "test"}'

    class FakeToolCall:
        id = "tc-1"
        function = FakeFunc()

    class FakeMessage:
        tool_calls = [FakeToolCall()]
        content = None

    class FakeChoice:
        message = FakeMessage()

    class FakeResponse:
        choices = [FakeChoice()]

    result = provider._parse_tool_calls(FakeResponse())
    assert len(result) == 1
    assert result[0].id == "tc-1"
    assert result[0].name == "wiki_read"
    assert result[0].arguments == {"page_id": "test"}


# --- Anthropic _convert_messages / _convert_tools tests ---

def test_anthropic_convert_messages_basic():
    provider = AnthropicProvider(api_key="sk-ant-test")
    messages = [
        LLMMessage(role="system", content="You are helpful"),
        LLMMessage(role="user", content="Hello"),
    ]
    system_msg, user_messages = provider._convert_messages(messages)
    assert system_msg == "You are helpful"
    assert len(user_messages) == 1
    assert user_messages[0]["role"] == "user"

def test_anthropic_convert_messages_with_tool_result():
    provider = AnthropicProvider(api_key="sk-ant-test")
    messages = [
        LLMMessage(role="tool", tool_result=ToolResult(tool_call_id="tc-1", content="result")),
    ]
    _, user_messages = provider._convert_messages(messages)
    assert user_messages[0]["role"] == "user"
    assert user_messages[0]["content"][0]["type"] == "tool_result"

def test_anthropic_convert_messages_with_tool_calls():
    provider = AnthropicProvider(api_key="sk-ant-test")
    tc = ToolCall(id="tc-1", name="wiki_read", arguments={"page_id": "test"})
    messages = [
        LLMMessage(role="assistant", content="Let me look", tool_calls=[tc]),
    ]
    _, user_messages = provider._convert_messages(messages)
    assert user_messages[0]["role"] == "assistant"
    content_blocks = user_messages[0]["content"]
    assert content_blocks[0]["type"] == "text"
    assert content_blocks[1]["type"] == "tool_use"

def test_anthropic_convert_tools():
    provider = AnthropicProvider(api_key="sk-ant-test")
    tools = [ToolDef(name="wiki_read", description="Read wiki", input_schema={"type": "object"})]
    result = provider._convert_tools(tools)
    assert len(result) == 1
    assert result[0]["name"] == "wiki_read"
    assert result[0]["input_schema"] == {"type": "object"}

def test_anthropic_parse_tool_calls_empty():
    provider = AnthropicProvider(api_key="sk-ant-test")
    class FakeResponse:
        pass
    assert provider._parse_tool_calls(FakeResponse()) == []

def test_anthropic_parse_tool_calls_with_tool_use():
    provider = AnthropicProvider(api_key="sk-ant-test")

    class FakeToolBlock:
        type = "tool_use"
        id = "tc-1"
        name = "wiki_read"
        input = {"page_id": "test"}

    class FakeTextBlock:
        type = "text"
        text = "Let me look that up."

    class FakeResponse:
        content = [FakeTextBlock(), FakeToolBlock()]

    result = provider._parse_tool_calls(FakeResponse())
    assert len(result) == 1
    assert result[0].id == "tc-1"
    assert result[0].name == "wiki_read"
    assert result[0].arguments == {"page_id": "test"}
