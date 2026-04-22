import json
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock, MagicMock
from app.main import app


def _mock_chat_deps(run_streaming_fn=None, llm_content="Test answer"):
    """Build common mock dependencies for chat endpoint tests.

    Returns a dict of patch targets suitable for use in a `with` statement.
    """
    mock_llm = MagicMock()
    mock_llm.complete = AsyncMock(return_value=MagicMock(
        content=llm_content,
        tool_calls=[],
        finish_reason="stop",
    ))
    mock_llm.stream = AsyncMock()

    # Mock retriever
    mock_retriever_instance = MagicMock()
    mock_retriever_instance.retrieve = AsyncMock(return_value=[])
    MockRetriever = MagicMock(return_value=mock_retriever_instance)

    # Mock intent analyzer
    mock_intent = MagicMock()
    mock_intent.analyze = AsyncMock(return_value=MagicMock(
        queries=[MagicMock(text="test", query_type="factual", priority=0)]
    ))
    MockIntent = MagicMock(return_value=mock_intent)

    # Mock agent loop
    mock_loop_instance = MagicMock()
    if run_streaming_fn is not None:
        mock_loop_instance.run_streaming = run_streaming_fn
    MockLoop = MagicMock(return_value=mock_loop_instance)

    return {
        "llm": mock_llm,
        "MockRetriever": MockRetriever,
        "MockIntent": MockIntent,
        "MockLoop": MockLoop,
    }


def _parse_sse_events(response_text: str) -> list[dict]:
    """Parse SSE data lines from a response into a list of parsed JSON dicts."""
    events = []
    for line in response_text.split("\n"):
        if line.startswith("data: "):
            data_str = line[6:].strip()
            if data_str == "[DONE]":
                continue
            try:
                events.append(json.loads(data_str))
            except json.JSONDecodeError:
                pass
    return events


@pytest.mark.asyncio
async def test_chat_empty_query_returns_error():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/chat/", json={"query": ""})
    assert response.status_code == 200
    # SSE stream should contain an error about empty query
    text = response.text
    assert "Empty query" in text or "error" in text.lower()


@pytest.mark.asyncio
async def test_chat_no_llm_configured_returns_error():
    """When no LLM provider is configured, chat should return an error."""
    with patch("app.api.chat.create_llm_provider", return_value=None):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/chat/", json={"query": "test question"})
    assert response.status_code == 200
    text = response.text
    # Should indicate no LLM is configured
    assert "No LLM provider" in text


@pytest.mark.asyncio
async def test_chat_with_mock_llm():
    """When LLM is configured and agent loop runs, it should stream a response."""
    mock_llm = MagicMock()
    mock_llm.complete = AsyncMock(return_value=MagicMock(
        content="Test answer",
        tool_calls=[],
        finish_reason="stop",
    ))
    mock_llm.stream = AsyncMock()

    with patch("app.api.chat.create_llm_provider", return_value=mock_llm), \
         patch("app.api.chat.HierarchicalRetriever") as MockRetriever, \
         patch("app.api.chat.IntentAnalyzer") as MockIntent:
        # Set up mock retriever
        mock_retriever_instance = MagicMock()
        mock_retriever_instance.retrieve = AsyncMock(return_value=[])
        MockRetriever.return_value = mock_retriever_instance

        # Set up mock intent analyzer
        mock_intent = MagicMock()
        mock_intent.analyze = AsyncMock(return_value=MagicMock(
            queries=[MagicMock(text="test question", query_type="factual", priority=0)]
        ))
        MockIntent.return_value = mock_intent

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/chat/", json={"query": "test question"})

    assert response.status_code == 200
    text = response.text
    # Should contain the answer from the mock agent loop
    assert "Test answer" in text or "DONE" in text


@pytest.mark.asyncio
async def test_chat_sse_text_events_use_content_key():
    """SSE text events must use 'content' key (not 'text') for frontend compatibility."""
    async def mock_run_streaming(query):
        yield {"type": "text", "content": "Hello from agent"}

    deps = _mock_chat_deps(run_streaming_fn=mock_run_streaming, llm_content="Hello from agent")

    with patch("app.api.chat.create_llm_provider", return_value=deps["llm"]), \
         patch("app.api.chat.HierarchicalRetriever", deps["MockRetriever"]), \
         patch("app.api.chat.IntentAnalyzer", deps["MockIntent"]), \
         patch("app.api.chat.AgentLoop", deps["MockLoop"]):

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/chat/", json={"query": "hello"})

    assert response.status_code == 200
    text_events = [e for e in _parse_sse_events(response.text) if e.get("type") == "text"]

    assert len(text_events) >= 1, "Expected at least one text event in SSE stream"
    for evt in text_events:
        assert "content" in evt, f"Text event missing 'content' key: {evt}"
        assert evt["content"] == "Hello from agent"


@pytest.mark.asyncio
async def test_chat_sse_tool_call_events_structure():
    """SSE tool_call events must have 'tool' and 'arguments' keys."""
    async def mock_run_streaming(query):
        yield {
            "type": "tool_call",
            "tool": "wiki_read",
            "arguments": {"category": "test", "page_id": "p1"},
        }
        yield {"type": "tool_result", "tool": "wiki_read", "content": "Page content", "is_error": False}
        yield {"type": "text", "content": "Based on the page..."}

    deps = _mock_chat_deps(run_streaming_fn=mock_run_streaming)

    with patch("app.api.chat.create_llm_provider", return_value=deps["llm"]), \
         patch("app.api.chat.HierarchicalRetriever", deps["MockRetriever"]), \
         patch("app.api.chat.IntentAnalyzer", deps["MockIntent"]), \
         patch("app.api.chat.AgentLoop", deps["MockLoop"]):

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/chat/", json={"query": "test"})

    assert response.status_code == 200
    events = _parse_sse_events(response.text)
    tool_call_events = [e for e in events if e.get("type") == "tool_call"]
    tool_result_events = [e for e in events if e.get("type") == "tool_result"]

    assert len(tool_call_events) == 1
    assert tool_call_events[0]["tool"] == "wiki_read"
    assert tool_call_events[0]["arguments"]["category"] == "test"

    assert len(tool_result_events) == 1
    assert tool_result_events[0]["content"] == "Page content"
    assert tool_result_events[0]["is_error"] is False


@pytest.mark.asyncio
async def test_chat_answer_filing_failure_logged_not_silent():
    """If answer filing fails, the chat endpoint should log a warning, not crash or silently pass."""
    async def mock_run_streaming(query):
        yield {"type": "text", "content": "A valuable answer"}

    deps = _mock_chat_deps(run_streaming_fn=mock_run_streaming, llm_content="A valuable answer")

    with patch("app.api.chat.create_llm_provider", return_value=deps["llm"]), \
         patch("app.api.chat.HierarchicalRetriever", deps["MockRetriever"]), \
         patch("app.api.chat.IntentAnalyzer", deps["MockIntent"]), \
         patch("app.api.chat.AgentLoop", deps["MockLoop"]), \
         patch("app.compiler.answer_filing.AnswerFiler") as MockFiler, \
         patch("app.api.chat.logger") as mock_logger:

        # Make AnswerFiler.file_answer raise an exception
        mock_filer_instance = MagicMock()
        mock_filer_instance.file_answer = AsyncMock(side_effect=RuntimeError("DB connection failed"))
        MockFiler.return_value = mock_filer_instance

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/chat/", json={"query": "test"})

    # Response should still succeed (not crash)
    assert response.status_code == 200
    # Should still have the text content
    assert "A valuable answer" in response.text or "DONE" in response.text
    # The warning should have been logged
    mock_logger.warning.assert_called()
    call_args = mock_logger.warning.call_args
    assert "Answer filing failed" in call_args[0][0]
