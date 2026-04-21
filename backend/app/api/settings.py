from fastapi import APIRouter, Depends
from app.dependencies import get_settings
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
    }

    for field_name, env_name in allowed_keys.items():
        if field_name in message:
            existing[env_name] = message[field_name]

    # Write back
    new_lines = [f"{k}={v}" for k, v in existing.items()]
    env_file.write_text("\n".join(new_lines) + "\n")

    # Clear lru_cache so next request picks up new settings
    get_settings.cache_clear()

    return {"status": "updated"}
