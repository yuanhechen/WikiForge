import pytest
from app.retriever.intent import IntentAnalyzer, TypedQuery, QueryPlan
from app.agent.llm_provider import LLMProvider, AgentResponse, LLMMessage, ToolDef
from typing import AsyncGenerator, Any


class MockLLM(LLMProvider):
    """Mock LLM that returns a predefined response content."""
    def __init__(self, response_content: str):
        self.response_content = response_content
        self.call_count = 0

    async def stream(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AsyncGenerator[str, None]:
        yield self.response_content

    async def complete(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AgentResponse:
        self.call_count += 1
        return AgentResponse(content=self.response_content, tool_calls=[], finish_reason="stop")


@pytest.mark.asyncio
async def test_intent_analyzer_no_llm_fallback():
    """Without LLM, returns single factual query as fallback."""
    analyzer = IntentAnalyzer(llm=None)
    plan = await analyzer.analyze("What is async/await?")
    assert len(plan.queries) == 1
    assert plan.queries[0].query_type == "factual"
    assert plan.queries[0].text == "What is async/await?"
    assert plan.queries[0].priority == 0


@pytest.mark.asyncio
async def test_intent_analyzer_llm_valid_json():
    """With LLM returning valid JSON, parses queries correctly."""
    json_response = '{"queries": [{"type": "factual", "text": "What is async/await?", "priority": 1}, {"type": "analytical", "text": "Compare async patterns in Python vs Rust", "priority": 0}]}'
    mock_llm = MockLLM(response_content=json_response)
    analyzer = IntentAnalyzer(llm=mock_llm)
    plan = await analyzer.analyze("How does async work in Python vs Rust?")

    assert len(plan.queries) == 2
    assert plan.queries[0].query_type == "factual"
    assert plan.queries[0].text == "What is async/await?"
    assert plan.queries[0].priority == 1
    assert plan.queries[1].query_type == "analytical"
    assert plan.queries[1].text == "Compare async patterns in Python vs Rust"
    assert mock_llm.call_count == 1


@pytest.mark.asyncio
async def test_intent_analyzer_llm_invalid_json():
    """With LLM returning invalid JSON, falls back to single factual query."""
    mock_llm = MockLLM(response_content="This is not JSON at all!")
    analyzer = IntentAnalyzer(llm=mock_llm)
    plan = await analyzer.analyze("Tell me about Python")

    assert len(plan.queries) == 1
    assert plan.queries[0].query_type == "factual"
    assert plan.queries[0].text == "Tell me about Python"


@pytest.mark.asyncio
async def test_intent_analyzer_llm_missing_fields():
    """With LLM returning JSON with missing fields, uses defaults."""
    json_response = '{"queries": [{"type": "navigational"}]}'
    mock_llm = MockLLM(response_content=json_response)
    analyzer = IntentAnalyzer(llm=mock_llm)
    plan = await analyzer.analyze("Go to Python page")

    assert len(plan.queries) == 1
    assert plan.queries[0].query_type == "navigational"
    # text defaults to user_message when missing
    assert plan.queries[0].text == "Go to Python page"
    assert plan.queries[0].priority == 0


@pytest.mark.asyncio
async def test_intent_analyzer_llm_empty_queries():
    """With LLM returning empty queries array, falls back to single factual query."""
    json_response = '{"queries": []}'
    mock_llm = MockLLM(response_content=json_response)
    analyzer = IntentAnalyzer(llm=mock_llm)
    plan = await analyzer.analyze("What is Python?")

    # Empty list triggers default in get("queries", [{"type": "factual", ...}])
    assert len(plan.queries) == 1
    assert plan.queries[0].query_type == "factual"
