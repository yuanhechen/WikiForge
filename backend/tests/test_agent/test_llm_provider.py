import pytest
from app.agent.llm_provider import LLMProvider, OpenAIProvider, AnthropicProvider, ToolCall, ToolResult, LLMMessage, ToolDef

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
