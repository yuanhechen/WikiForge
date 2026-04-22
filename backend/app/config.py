from pathlib import Path
from pydantic_settings import BaseSettings

_BACKEND_DIR = Path(__file__).resolve().parent.parent  # backend/

class Settings(BaseSettings):
    raw_store_path: str = str(_BACKEND_DIR / "data" / "raw")
    parsed_store_path: str = str(_BACKEND_DIR / "data" / "parsed")
    wiki_store_path: str = str(_BACKEND_DIR / "data" / "wiki")
    dag_db_path: str = str(_BACKEND_DIR / "data" / "dag.db")
    search_db_path: str = str(_BACKEND_DIR / "data" / "search.db")
    log_path: str = str(_BACKEND_DIR / "data" / "log.md")
    max_file_size_mb: int = 100
    max_folder_size_mb: int = 2048
    llm_provider: str = "openai"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_base_url: str = "https://api.anthropic.com"
    openai_model: str = "gpt-4o"
    anthropic_model: str = "claude-sonnet-4-6"
    cors_origins: str = "http://localhost:3000"
    embedding_base_url: str = "http://localhost:8084/v1"
    embedding_api_key: str = ""
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B"
    embedding_dim: int = 1024

    _ENV_FILE = str(_BACKEND_DIR / ".env")
    model_config = {"env_prefix": "", "env_file": _ENV_FILE}
