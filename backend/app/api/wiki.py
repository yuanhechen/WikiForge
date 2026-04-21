from fastapi import APIRouter, Depends
from app.storage.wiki_store import WikiStore
from app.dependencies import get_wiki_store
from app.models.wiki import ContextLevel

router = APIRouter(prefix="/wiki", tags=["wiki"])

@router.get("/")
async def list_categories(wiki_store: WikiStore = Depends(get_wiki_store)):
    return {"categories": wiki_store.list_categories()}

@router.get("/{category}")
async def list_pages(category: str, wiki_store: WikiStore = Depends(get_wiki_store)):
    pages = wiki_store.list_pages(category)
    return {"category": category, "pages": pages}

@router.get("/{category}/{page_id}")
async def get_page(category: str, page_id: str, level: int = 2, wiki_store: WikiStore = Depends(get_wiki_store)):
    content = wiki_store.read_page(category, page_id, ContextLevel(level))
    if content is None:
        return {"error": "Page not found"}
    return {"category": category, "page_id": page_id, "level": level, "content": content}
