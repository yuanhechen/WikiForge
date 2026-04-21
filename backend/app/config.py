from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    raw_store_path: str = "./data/raw"
    parsed_store_path: str = "./data/parsed"
    wiki_store_path: str = "./data/wiki"
    dag_db_path: str = "./data/dag.db"
    chroma_path: str = "./data/chroma"
    log_path: str = "./data/log.md"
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

    model_config = {"env_prefix": "", "env_file": ".env"}
