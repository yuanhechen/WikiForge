import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock, MagicMock
from app.main import app


def _setup_app_state():
    """Set up app.state.dag_store and compile_jobs for testing."""
    if not hasattr(app.state, "dag_store"):
        mock_dag = MagicMock()
        mock_dag.initialize = AsyncMock()
        app.state.dag_store = mock_dag
    if not hasattr(app.state, "compile_jobs"):
        app.state.compile_jobs = {}


@pytest.mark.asyncio
async def test_compile_validates_upload_exists():
    """Compile should 404 for a non-existent upload_id."""
    _setup_app_state()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/compile/", json={"upload_id": "nonexistent", "category": "test"})
    assert response.status_code == 404
    assert "No files found" in response.json()["detail"]


@pytest.mark.asyncio
async def test_compile_returns_pending_for_valid_upload():
    """Compile should return pending status for a valid upload."""
    _setup_app_state()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Upload a file first
        files = {"files": ("test.txt", b"hello world", "text/plain")}
        upload_resp = await client.post("/upload/", files=files)
        assert upload_resp.status_code == 200
        upload_id = upload_resp.json()["upload_id"]

        # Now compile
        compile_resp = await client.post("/compile/", json={"upload_id": upload_id, "category": "mycat"})
    assert compile_resp.status_code == 200
    data = compile_resp.json()
    assert data["status"] == "pending"
    assert data["category"] == "mycat"
    assert data["upload_id"] == upload_id


@pytest.mark.asyncio
async def test_compile_rejects_duplicate_pending():
    """Compile should 409 if a compile is already pending for the same upload_id."""
    _setup_app_state()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Upload a file
        files = {"files": ("test.txt", b"hello world", "text/plain")}
        upload_resp = await client.post("/upload/", files=files)
        upload_id = upload_resp.json()["upload_id"]

        # First compile
        compile_resp1 = await client.post("/compile/", json={"upload_id": upload_id, "category": "cat1"})
        assert compile_resp1.status_code == 200

        # Second compile while first is pending
        compile_resp2 = await client.post("/compile/", json={"upload_id": upload_id, "category": "cat2"})
    assert compile_resp2.status_code == 409
    assert "already pending" in compile_resp2.json()["detail"]


@pytest.mark.asyncio
async def test_upload_no_longer_auto_compiles():
    """Upload should save files but NOT trigger compile automatically."""
    _setup_app_state()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        files = {"files": ("test.txt", b"hello world", "text/plain")}
        upload_resp = await client.post("/upload/", files=files)

    assert upload_resp.status_code == 200
    data = upload_resp.json()
    assert "upload_id" in data
    assert data["files"] == ["test.txt"]

    # Compile status should be unknown (no compile triggered)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        status_resp = await client.get(f"/upload/status/{data['upload_id']}")
    assert status_resp.json()["status"] == "unknown"
