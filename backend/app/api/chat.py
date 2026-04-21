from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from app.storage.wiki_store import WikiStore
from app.storage.vector_store import VectorStore
from app.storage.dag_store import DagStore
from app.dependencies import get_wiki_store, get_vector_store, get_dag_store

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("/")
async def chat(
    message: dict,
    wiki_store: WikiStore = Depends(get_wiki_store),
    vector_store: VectorStore = Depends(get_vector_store),
    dag_store: DagStore = Depends(get_dag_store),
):
    query = message.get("query", "")
    async def generate():
        yield f"data: Processing: {query}\n\n"
        yield f"data: [WikiForge would retrieve context and generate answer here]\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(generate(), media_type="text/event-stream")
