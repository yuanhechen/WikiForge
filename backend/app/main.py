from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import upload, wiki, chat, search, graph

app = FastAPI(title="WikiForge", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(wiki.router)
app.include_router(chat.router)
app.include_router(search.router)
app.include_router(graph.router)

@app.get("/health")
async def health():
    return {"status": "ok"}
