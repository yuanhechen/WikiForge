import pytest
from app.config import Settings

_ENV_KEYS = [
    "RAW_STORE_PATH", "PARSED_STORE_PATH", "WIKI_STORE_PATH",
    "DAG_DB_PATH", "CHROMA_PATH", "LOG_PATH",
    "MAX_FILE_SIZE_MB", "MAX_FOLDER_SIZE_MB",
    "LLM_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
    "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL",
]

@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)

def test_settings_defaults():
    s = Settings()
    assert s.raw_store_path == "./data/raw"
    assert s.parsed_store_path == "./data/parsed"
    assert s.wiki_store_path == "./data/wiki"
    assert s.dag_db_path == "./data/dag.db"
    assert s.chroma_path == "./data/chroma"
    assert s.log_path == "./data/log.md"
    assert s.max_file_size_mb == 100
    assert s.max_folder_size_mb == 2048
    assert s.llm_provider == "openai"
    assert s.openai_api_key == ""
    assert s.anthropic_api_key == ""
    assert s.openai_base_url == "https://api.openai.com/v1"
    assert s.anthropic_base_url == "https://api.anthropic.com"

def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-key")
    s = Settings()
    assert s.llm_provider == "anthropic"
    assert s.anthropic_api_key == "sk-test-key"
