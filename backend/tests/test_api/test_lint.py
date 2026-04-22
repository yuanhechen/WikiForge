import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock, MagicMock
from app.main import app
from app.lint.checker import LintReport


def _setup_app_state():
    """Set up app.state.dag_store with async mocks for testing."""
    if not hasattr(app.state, "dag_store") or isinstance(getattr(app.state, "dag_store", None), MagicMock):
        mock_dag = MagicMock()
        mock_dag.initialize = AsyncMock()
        mock_dag.get_stale_nodes = AsyncMock(return_value=[])
        mock_dag.get_all_nodes = AsyncMock(return_value=[])
        mock_dag.close = AsyncMock()
        app.state.dag_store = mock_dag


@pytest.mark.asyncio
async def test_lint_endpoint_exists():
    """The /lint/{category} endpoint should be registered and respond."""
    _setup_app_state()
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
    _setup_app_state()
    with patch("app.api.lint.create_llm_provider", return_value=None):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/lint/test-category")

    data = response.json()
    expected_fields = ["category", "orphans", "missing_links", "missing_concepts",
                       "stale_summaries", "contradictions", "data_gaps"]
    for field in expected_fields:
        assert field in data, f"Missing field: {field}"
