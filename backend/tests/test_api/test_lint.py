import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock, MagicMock
from app.main import app
from app.lint.checker import LintReport


@pytest.mark.asyncio
async def test_lint_endpoint_exists():
    """The /lint/{category} endpoint should be registered and respond."""
    with patch("app.api.lint.create_llm_provider", return_value=None):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/lint/test-category")

    assert response.status_code == 200
    data = response.json()
    assert "category" in data
    assert data["category"] == "test-category"


@pytest.mark.asyncio
async def test_lint_endpoint_returns_report_fields():
    """The lint report should contain all expected fields."""
    with patch("app.api.lint.create_llm_provider", return_value=None):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/lint/test-category")

    data = response.json()
    expected_fields = ["category", "orphans", "missing_links", "missing_concepts",
                       "stale_summaries", "contradictions", "data_gaps"]
    for field in expected_fields:
        assert field in data, f"Missing field: {field}"
