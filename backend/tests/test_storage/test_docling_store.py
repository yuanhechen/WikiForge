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

def test_doc_id_traversal_dotdot(docling_store):
    with pytest.raises(ValueError, match="Invalid doc_id"):
        docling_store.store("../etc/passwd", {})

def test_doc_id_traversal_slash(docling_store):
    with pytest.raises(ValueError, match="Invalid doc_id"):
        docling_store.store("foo/bar", {})

def test_doc_id_traversal_backslash(docling_store):
    with pytest.raises(ValueError, match="Invalid doc_id"):
        docling_store.store("foo\\bar", {})

def test_doc_id_traversal_load(docling_store):
    with pytest.raises(ValueError, match="Invalid doc_id"):
        docling_store.load("../etc/passwd")

def test_doc_id_traversal_exists(docling_store):
    with pytest.raises(ValueError, match="Invalid doc_id"):
        docling_store.exists("../etc/passwd")
