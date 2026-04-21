from fastapi import APIRouter
from app.storage.wiki_store import WikiStore
from app.config import Settings
from app.models.wiki import ContextLevel
from pathlib import Path

router = APIRouter(prefix="/wiki", tags=["wiki"])

@router.get("/")
async def list_categories():
    settings = Settings()
    topics_dir = Path(settings.wiki_store_path) / "topics"
    if not topics_dir.exists():
        return {"categories": []}
    return {"categories": [d.name for d in topics_dir.iterdir() if d.is_dir()]}

@router.get("/{category}")
async def list_pages(category: str):
    settings = Settings()
    wiki_store = WikiStore(base_path=settings.wiki_store_path)
    pages = wiki_store.list_pages(category)
    return {"category": category, "pages": pages}

@router.get("/{category}/{page_id}")
async def get_page(category: str, page_id: str, level: int = 2):
    settings = Settings()
    wiki_store = WikiStore(base_path=settings.wiki_store_path)
    content = wiki_store.read_page(category, page_id, ContextLevel(level))
    if content is None:
        return {"error": "Page not found"}
    return {"category": category, "page_id": page_id, "level": level, "content": content}
