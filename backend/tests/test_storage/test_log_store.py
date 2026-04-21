import pytest
from app.storage.log_store import LogStore

@pytest.fixture
def log_store(tmp_path):
    return LogStore(path=str(tmp_path / "log.md"))

def test_append(log_store):
    log_store.append("ingest", "report.pdf", "Processed 5 pages")
    content = open(log_store.path).read()
    assert "ingest" in content
    assert "report.pdf" in content
    assert "Processed 5 pages" in content

def test_get_recent(log_store):
    log_store.append("ingest", "a.pdf", "ok")
    log_store.append("query", "user question", "answered")
    recent = log_store.get_recent(1)
    assert len(recent) == 1
    assert "query" in recent[0]
