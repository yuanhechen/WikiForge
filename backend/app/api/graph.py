from fastapi import APIRouter
from app.storage.wiki_store import WikiStore
from app.compiler.link_engine import LinkEngine
from app.config import Settings
from pathlib import Path

router = APIRouter(prefix="/graph", tags=["graph"])

@router.get("/")
async def get_graph():
    settings = Settings()
    wiki_store = WikiStore(base_path=settings.wiki_store_path)
    link_engine = LinkEngine()
    nodes = []
    edges = []
    topics_dir = Path(settings.wiki_store_path) / "topics"
    if not topics_dir.exists():
        return {"nodes": [], "edges": []}
    for cat_dir in topics_dir.iterdir():
        if not cat_dir.is_dir():
            continue
        category = cat_dir.name
        for page_dir in cat_dir.iterdir():
            if not page_dir.is_dir():
                continue
            page_id = page_dir.name
            nodes.append({"id": page_id, "category": category})
            content = wiki_store.read_page(category, page_id, 2) or ""
            for link in link_engine.extract_wikilinks(content):
                edges.append({"source": page_id, "target": link.lower().replace(" ", "-")})
    return {"nodes": nodes, "edges": edges}
