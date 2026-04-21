from fastapi import APIRouter
from app.storage.vector_store import VectorStore
from app.config import Settings

router = APIRouter(prefix="/search", tags=["search"])

@router.get("/")
async def search(q: str, top_k: int = 5):
    settings = Settings()
    vector_store = VectorStore(persist_dir=settings.chroma_path)
    results = vector_store.search(q, top_k=top_k)
    return {"query": q, "results": results}
