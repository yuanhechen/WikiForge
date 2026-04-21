from fastapi import APIRouter, Depends, Request
from app.storage.wiki_store import WikiStore
from app.storage.dag_store import DagStore
from app.compiler.link_engine import LinkEngine
from app.dependencies import get_wiki_store
from app.models.wiki import ContextLevel

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("/")
async def get_graph(
    request: Request,
    wiki_store: WikiStore = Depends(get_wiki_store),
):
    link_engine = LinkEngine()
    nodes = []
    edges = []

    for category in wiki_store.list_categories():
        for page_id in wiki_store.list_pages(category):
            nodes.append({"id": page_id, "category": category})
            content = wiki_store.read_page(category, page_id, ContextLevel.DETAIL) or ""
            for link in link_engine.extract_wikilinks(content):
                edges.append({"source": page_id, "target": link.lower().replace(" ", "-")})

    # Include DAG relationships if available
    dag_edges = []
    dag_store: DagStore | None = getattr(request.app.state, "dag_store", None)
    if dag_store:
        try:
            # Get all summary nodes and their parent-child edges
            cursor = await dag_store._db.execute("SELECT parent_id, child_id FROM summary_edges")
            rows = await cursor.fetchall()
            for parent_id, child_id in rows:
                dag_edges.append({"source": child_id, "target": parent_id, "type": "dag_parent"})
        except Exception:
            pass

    return {"nodes": nodes, "edges": edges, "dag_edges": dag_edges}
