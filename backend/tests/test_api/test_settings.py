import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock
from app.main import app


@pytest.mark.asyncio
async def test_get_settings_returns_embedding_fields():
    """GET /settings/ should include embedding configuration fields."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/settings/")
    assert response.status_code == 200
    data = response.json()
    assert "embedding_base_url" in data
    assert "embedding_model" in data
    assert "embedding_dim" in data
    assert "has_embedding_key" in data


@pytest.mark.asyncio
async def test_get_settings_returns_llm_fields():
    """GET /settings/ should include LLM configuration fields."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/settings/")
    assert response.status_code == 200
    data = response.json()
    assert "llm_provider" in data
    assert "openai_base_url" in data
    assert "openai_model" in data
    assert "anthropic_base_url" in data
    assert "anthropic_model" in data
    assert "has_openai_key" in data
    assert "has_anthropic_key" in data


@pytest.mark.asyncio
async def test_list_models_with_empty_url():
    """POST /settings/models with empty base_url should return empty list."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/settings/models", json={"base_url": "", "api_key": ""})
    assert response.status_code == 200
    data = response.json()
    assert data["models"] == []


@pytest.mark.asyncio
async def test_list_models_with_invalid_url():
    """POST /settings/models with unreachable URL should return error."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/settings/models", json={
            "base_url": "http://localhost:99999/v1",
            "api_key": "",
        })
    assert response.status_code == 200
    data = response.json()
    assert data["models"] == []
    assert "error" in data
