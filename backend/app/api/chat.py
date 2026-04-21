from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("/")
async def chat(message: dict):
    query = message.get("query", "")
    async def generate():
        yield f"data: Processing: {query}\n\n"
        yield f"data: [WikiForge would retrieve context and generate answer here]\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(generate(), media_type="text/event-stream")
