from functools import lru_cache

from fastapi import Depends, Request

from app.config import Settings
from app.storage.raw_store import RawStore
from app.storage.docling_store import DoclingStore
from app.storage.wiki_store import WikiStore
from app.storage.dag_store import DagStore
from app.storage.vector_store import VectorStore
from app.storage.log_store import LogStore


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_raw_store(settings: Settings = Depends(get_settings)) -> RawStore:
    return RawStore(base_path=settings.raw_store_path)


def get_docling_store(settings: Settings = Depends(get_settings)) -> DoclingStore:
    return DoclingStore(base_path=settings.parsed_store_path)


def get_wiki_store(settings: Settings = Depends(get_settings)) -> WikiStore:
    return WikiStore(base_path=settings.wiki_store_path)


@lru_cache
def _get_vector_store(db_path: str, embedding_base_url: str, embedding_model: str, embedding_dim: int, embedding_api_key: str) -> VectorStore:
    return VectorStore(
        db_path=db_path,
        embedding_base_url=embedding_base_url,
        embedding_model=embedding_model,
        embedding_dim=embedding_dim,
        embedding_api_key=embedding_api_key,
    )


def get_vector_store(settings: Settings = Depends(get_settings)) -> VectorStore:
    return _get_vector_store(
        db_path=settings.search_db_path,
        embedding_base_url=settings.embedding_base_url,
        embedding_model=settings.embedding_model,
        embedding_dim=settings.embedding_dim,
        embedding_api_key=settings.embedding_api_key,
    )


def get_log_store(settings: Settings = Depends(get_settings)) -> LogStore:
    return LogStore(path=settings.log_path)


async def get_dag_store(request: Request) -> DagStore:
    return request.app.state.dag_store


def create_llm_provider(settings: Settings | None = None) -> "LLMProvider | None":
    """Create LLM provider from settings. Shared by chat and lint endpoints."""
    if settings is None:
        settings = get_settings()

    if settings.llm_provider == "openai" and settings.openai_api_key:
        from app.agent.llm_provider import OpenAIProvider
        return OpenAIProvider(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model=settings.openai_model,
        )
    elif settings.llm_provider == "anthropic" and settings.anthropic_api_key:
        from app.agent.llm_provider import AnthropicProvider
        return AnthropicProvider(
            api_key=settings.anthropic_api_key,
            base_url=settings.anthropic_base_url,
            model=settings.anthropic_model,
        )
    return None
