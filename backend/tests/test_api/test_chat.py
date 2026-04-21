import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock, MagicMock
from app.main import app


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
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/chat/", json={"query": "test question"})
    assert response.status_code == 200
    text = response.text
    # Should indicate no LLM is configured
    assert "No LLM provider" in text or "error" in text.lower()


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
