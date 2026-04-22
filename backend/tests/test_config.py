from pathlib import Path

import pytest
from app.config import Settings, _BACKEND_DIR

_ENV_KEYS = [
    "RAW_STORE_PATH", "PARSED_STORE_PATH", "WIKI_STORE_PATH",
    "DAG_DB_PATH", "SEARCH_DB_PATH", "LOG_PATH",
    "MAX_FILE_SIZE_MB", "MAX_FOLDER_SIZE_MB",
    "LLM_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
    "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL",
    "EMBEDDING_BASE_URL", "EMBEDDING_API_KEY",
    "EMBEDDING_MODEL", "EMBEDDING_DIM",
]

@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)

def test_settings_defaults():
    s = Settings()
    assert s.raw_store_path == str(_BACKEND_DIR / "data" / "raw")
    assert s.parsed_store_path == str(_BACKEND_DIR / "data" / "parsed")
    assert s.wiki_store_path == str(_BACKEND_DIR / "data" / "wiki")
    assert s.dag_db_path == str(_BACKEND_DIR / "data" / "dag.db")
    assert s.search_db_path == str(_BACKEND_DIR / "data" / "search.db")
    assert s.log_path == str(_BACKEND_DIR / "data" / "log.md")
    assert s.max_file_size_mb == 100
    assert s.max_folder_size_mb == 2048
    assert s.llm_provider == "openai"
    assert isinstance(s.openai_api_key, str)
    assert isinstance(s.anthropic_api_key, str)
    assert isinstance(s.openai_base_url, str)
    assert isinstance(s.anthropic_base_url, str)

def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-key")
    s = Settings()
    assert s.llm_provider == "anthropic"
    assert s.anthropic_api_key == "sk-test-key"
