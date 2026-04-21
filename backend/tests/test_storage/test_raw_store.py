import pytest
from pathlib import Path
from app.storage.raw_store import RawStore

@pytest.fixture
def raw_store(tmp_path):
    return RawStore(base_path=str(tmp_path / "raw"))

def test_store_file(raw_store):
    upload_id = "up-001"
    original_path = "docs/report.pdf"
    content = b"%PDF-1.4 fake content"
    stored_path = raw_store.store(upload_id, original_path, content)
    assert Path(stored_path).exists()
    assert Path(stored_path).read_bytes() == content

def test_store_isolation(raw_store):
    raw_store.store("up-001", "file.txt", b"hello")
    raw_store.store("up-002", "file.txt", b"world")
    p1 = raw_store.get_path("up-001", "file.txt")
    p2 = raw_store.get_path("up-002", "file.txt")
    assert Path(p1).read_bytes() == b"hello"
    assert Path(p2).read_bytes() == b"world"

def test_list_files(raw_store):
    raw_store.store("up-001", "a.pdf", b"a")
    raw_store.store("up-001", "b.md", b"b")
    files = raw_store.list_files("up-001")
    assert len(files) == 2
    assert any("a.pdf" in f for f in files)

def test_path_traversal_store(raw_store):
    with pytest.raises(ValueError, match="Path traversal detected"):
        raw_store.store("up-001", "../../etc/passwd", b"malicious")

def test_path_traversal_get_path(raw_store):
    with pytest.raises(ValueError, match="Path traversal detected"):
        raw_store.get_path("up-001", "../../etc/passwd")

def test_path_traversal_upload_id(raw_store):
    with pytest.raises(ValueError, match="Path traversal detected"):
        raw_store.store("../../escape", "file.txt", b"bad")
