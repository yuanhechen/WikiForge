import pytest
from app.storage.docling_store import DoclingStore

@pytest.fixture
def docling_store(tmp_path):
    return DoclingStore(base_path=str(tmp_path / "parsed"))

def test_store_and_load(docling_store):
    doc = {"name": "report", "texts": [{"text": "Hello"}]}
    path = docling_store.store("doc-001", doc)
    loaded = docling_store.load("doc-001")
    assert loaded["name"] == "report"
    assert loaded["texts"][0]["text"] == "Hello"

def test_load_nonexistent(docling_store):
    assert docling_store.load("nonexistent") is None

def test_exists(docling_store):
    docling_store.store("doc-001", {})
    assert docling_store.exists("doc-001") is True
    assert docling_store.exists("doc-999") is False
