import httpx
from fastapi import APIRouter, Depends
from app.dependencies import get_settings, _get_vector_store
from app.config import Settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/")
async def get_settings_api(settings: Settings = Depends(get_settings)):
    return {
        "llm_provider": settings.llm_provider,
        "openai_base_url": settings.openai_base_url,
        "openai_model": settings.openai_model,
        "anthropic_base_url": settings.anthropic_base_url,
        "anthropic_model": settings.anthropic_model,
        "has_openai_key": bool(settings.openai_api_key),
        "has_anthropic_key": bool(settings.anthropic_api_key),
        "embedding_base_url": settings.embedding_base_url,
        "embedding_model": settings.embedding_model,
        "embedding_dim": settings.embedding_dim,
        "has_embedding_key": bool(settings.embedding_api_key),
    }


@router.put("/")
async def update_settings_api(
    message: dict,
    settings: Settings = Depends(get_settings),
):
    """Update settings by writing to .env file."""
    env_path = settings.model_config.get("env_file", ".env")
    if not env_path:
        env_path = ".env"

    # Read existing .env
    from pathlib import Path
    env_file = Path(env_path)
    lines = []
    if env_file.exists():
        lines = env_file.read_text().splitlines()

    existing = {}
    for line in lines:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            existing[key.strip()] = value.strip()

    # Update allowed fields
    allowed_keys = {
        "llm_provider": "LLM_PROVIDER",
        "openai_api_key": "OPENAI_API_KEY",
        "openai_base_url": "OPENAI_BASE_URL",
        "openai_model": "OPENAI_MODEL",
        "anthropic_api_key": "ANTHROPIC_API_KEY",
        "anthropic_base_url": "ANTHROPIC_BASE_URL",
        "anthropic_model": "ANTHROPIC_MODEL",
        "embedding_base_url": "EMBEDDING_BASE_URL",
        "embedding_api_key": "EMBEDDING_API_KEY",
        "embedding_model": "EMBEDDING_MODEL",
        "embedding_dim": "EMBEDDING_DIM",
    }

    for field_name, env_name in allowed_keys.items():
        if field_name in message:
            existing[env_name] = message[field_name]

    # Write back
    new_lines = [f"{k}={v}" for k, v in existing.items()]
    env_file.write_text("\n".join(new_lines) + "\n")

    # Clear lru_cache so next request picks up new settings
    get_settings.cache_clear()
    _get_vector_store.cache_clear()

    return {"status": "updated"}


@router.post("/models")
async def list_models(message: dict):
    """List models from an OpenAI-compatible /v1/models endpoint.

    Accepts: {"base_url": "...", "api_key": "..."}
    Returns: {"models": ["model1", "model2", ...]}
    """
    base_url = message.get("base_url", "")
    api_key = message.get("api_key", "")
    if not base_url:
        return {"models": []}

    try:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        url = f"{base_url.rstrip('/')}/models"
        resp = httpx.get(url, headers=headers, timeout=10.0)
        resp.raise_for_status()
        data = resp.json()
        models = [m["id"] for m in data.get("data", [])]
        return {"models": sorted(models)}
    except Exception as e:
        return {"models": [], "error": str(e)}
