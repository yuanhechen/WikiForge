import re
from fastapi import APIRouter, Depends, HTTPException
from app.storage.wiki_store import WikiStore
from app.dependencies import get_wiki_store
from app.models.wiki import ContextLevel

router = APIRouter(prefix="/wiki", tags=["wiki"])


def _parse_frontmatter(content: str) -> dict:
    """Extract YAML frontmatter from page content into a dict."""
    if not content or not content.startswith("---"):
        return {}
    match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return {}
    fm_text = match.group(1)
    meta = {}
    for line in fm_text.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta


def _strip_frontmatter(content: str) -> str:
    """Remove YAML frontmatter from content, return body only."""
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            return parts[2].strip()
    return content


@router.get("/")
async def list_categories(wiki_store: WikiStore = Depends(get_wiki_store)):
    return {"categories": wiki_store.list_categories()}


@router.get("/{category}")
async def list_pages(category: str, wiki_store: WikiStore = Depends(get_wiki_store)):
    pages = wiki_store.list_pages(category)
    if pages is None:
        raise HTTPException(status_code=404, detail=f"Category not found: {category}")
    return {"category": category, "pages": pages}


@router.get("/{category}/{page_id}")
async def get_page(
    category: str,
    page_id: str,
    level: int = 2,
    wiki_store: WikiStore = Depends(get_wiki_store),
):
    content = wiki_store.read_page(category, page_id, ContextLevel(level))
    if content is None:
        raise HTTPException(status_code=404, detail=f"Page not found: {category}/{page_id}")

    meta = _parse_frontmatter(content)
    body = _strip_frontmatter(content)
    return {
        "category": category,
        "page_id": page_id,
        "level": level,
        "content": body,
        "meta": meta,
    }
