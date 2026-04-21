from fastapi import APIRouter, Depends
from app.storage.vector_store import VectorStore
from app.storage.wiki_store import WikiStore
from app.dependencies import get_vector_store, get_wiki_store

router = APIRouter(prefix="/search", tags=["search"])

@router.get("/")
async def search(q: str, top_k: int = 5, vector_store: VectorStore = Depends(get_vector_store)):
    results = vector_store.search(q, top_k=top_k)
    return {"query": q, "results": results}
