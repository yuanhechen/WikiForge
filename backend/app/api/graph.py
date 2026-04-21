from fastapi import APIRouter, Depends
from app.storage.wiki_store import WikiStore
from app.storage.dag_store import DagStore
from app.compiler.link_engine import LinkEngine
from app.dependencies import get_wiki_store, get_dag_store

router = APIRouter(prefix="/graph", tags=["graph"])

@router.get("/")
async def get_graph(wiki_store: WikiStore = Depends(get_wiki_store)):
    link_engine = LinkEngine()
    nodes = []
    edges = []
    for category in wiki_store.list_categories():
        for page_id in wiki_store.list_pages(category):
            nodes.append({"id": page_id, "category": category})
            content = wiki_store.read_page(category, page_id, 2) or ""
            for link in link_engine.extract_wikilinks(content):
                edges.append({"source": page_id, "target": link.lower().replace(" ", "-")})
    return {"nodes": nodes, "edges": edges}
