import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import AsyncGenerator, Any

@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]

@dataclass
class ToolResult:
    tool_call_id: str
    content: str
    is_error: bool = False

@dataclass
class LLMMessage:
    role: str  # "system", "user", "assistant", "tool"
    content: str | None = None
    tool_calls: list[ToolCall] | None = None
    tool_result: ToolResult | None = None

@dataclass
class ToolDef:
    name: str
    description: str
    input_schema: dict

@dataclass
class AgentResponse:
    content: str
    tool_calls: list[ToolCall]
    finish_reason: str  # "stop" | "tool_use"

class LLMProvider(ABC):
    @abstractmethod
    async def stream(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AsyncGenerator[str, None]:
        yield ""

    @abstractmethod
    async def complete(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AgentResponse:
        ...

class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, base_url: str = "https://api.openai.com/v1", model: str = "gpt-4o"):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    def _extra_body(self, kwargs: dict) -> dict | None:
        """Build extra_body for models that need special params (e.g. qwen thinking mode)."""
        # If chat_template_kwargs is already in kwargs, don't override
        if "chat_template_kwargs" in kwargs:
            extra = kwargs.pop("chat_template_kwargs")
            return extra
        # Auto-detect qwen thinking models and disable thinking
        if "qwen" in self.model.lower():
            return {"chat_template_kwargs": {"enable_thinking": False}}
        return None

    def _convert_messages(self, messages: list[LLMMessage]) -> list[dict]:
        oai_messages = []
        for m in messages:
            if m.role == "tool" and m.tool_result:
                oai_messages.append({"role": "tool", "tool_call_id": m.tool_result.tool_call_id, "content": m.tool_result.content})
            elif m.tool_calls:
                oai_messages.append({"role": "assistant", "content": m.content or "", "tool_calls": [
                    {"id": tc.id, "type": "function", "function": {"name": tc.name, "arguments": json.dumps(tc.arguments, ensure_ascii=False)}}
                    for tc in m.tool_calls
                ]})
            else:
                oai_messages.append({"role": m.role, "content": m.content or ""})
        return oai_messages

    def _convert_tools(self, tools: list[ToolDef]) -> list[dict]:
        return [{"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.input_schema}} for t in tools]

    async def stream(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AsyncGenerator[str, None]:
        oai_messages = self._convert_messages(messages)
        oai_tools = self._convert_tools(tools) if tools else None
        extra = self._extra_body(kwargs)

        response = await self.client.chat.completions.create(model=self.model, messages=oai_messages, tools=oai_tools, stream=True, extra_body=extra, **kwargs)
        async for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    async def complete(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AgentResponse:
        oai_messages = self._convert_messages(messages)
        oai_tools = self._convert_tools(tools) if tools else None
        extra = self._extra_body(kwargs)
        response = await self.client.chat.completions.create(
            model=self.model, messages=oai_messages, tools=oai_tools, stream=False, extra_body=extra, **kwargs
        )
        tool_calls = self._parse_tool_calls(response)
        content = response.choices[0].message.content or ""
        finish_reason = response.choices[0].finish_reason or "stop"
        return AgentResponse(content=content, tool_calls=tool_calls, finish_reason=finish_reason)

    def _parse_tool_calls(self, raw_response: Any) -> list[ToolCall]:
        if not hasattr(raw_response, 'choices') or not raw_response.choices:
            return []
        msg = raw_response.choices[0].message
        if not msg.tool_calls:
            return []
        return [ToolCall(id=tc.id, name=tc.function.name, arguments=json.loads(tc.function.arguments)) for tc in msg.tool_calls]

class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, base_url: str = "https://api.anthropic.com", model: str = "claude-sonnet-4-6"):
        from anthropic import AsyncAnthropic
        self.client = AsyncAnthropic(api_key=api_key, base_url=base_url)
        self.model = model

    def _convert_messages(self, messages: list[LLMMessage]) -> tuple[str, list[dict]]:
        system_msg = ""
        user_messages = []
        for m in messages:
            if m.role == "system":
                system_msg = m.content or ""
            elif m.role == "tool" and m.tool_result:
                user_messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": m.tool_result.tool_call_id, "content": m.tool_result.content}]})
            elif m.tool_calls:
                user_messages.append({"role": "assistant", "content": [
                    {"type": "text", "text": m.content or ""},
                    *[{"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.arguments} for tc in m.tool_calls]
                ]})
            else:
                user_messages.append({"role": m.role, "content": m.content or ""})
        return system_msg, user_messages

    def _convert_tools(self, tools: list[ToolDef]) -> list[dict]:
        return [{"name": t.name, "description": t.description, "input_schema": t.input_schema} for t in tools]

    async def stream(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AsyncGenerator[str, None]:
        system_msg, user_messages = self._convert_messages(messages)
        ant_tools = self._convert_tools(tools) if tools else None

        async with self.client.messages.stream(model=self.model, system=system_msg, messages=user_messages, tools=ant_tools, max_tokens=8192, **kwargs) as stream:
            async for text in stream.text_stream:
                yield text

    async def complete(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AgentResponse:
        system_msg, user_messages = self._convert_messages(messages)
        ant_tools = self._convert_tools(tools) if tools else None
        response = await self.client.messages.create(
            model=self.model, system=system_msg, messages=user_messages,
            tools=ant_tools, max_tokens=8192, **kwargs
        )
        tool_calls = self._parse_tool_calls(response)
        content = "".join(block.text for block in response.content if block.type == "text")
        finish_reason = response.stop_reason or "stop"
        return AgentResponse(content=content, tool_calls=tool_calls, finish_reason=finish_reason)

    def _parse_tool_calls(self, raw_response: Any) -> list[ToolCall]:
        if not hasattr(raw_response, 'content'):
            return []
        return [ToolCall(id=block.id, name=block.name, arguments=block.input) for block in raw_response.content if block.type == "tool_use"]
