from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings
from app.storage.dag_store import DagStore
from app.api import upload, wiki, chat, search, graph, lint
from app.api import compile as compile_api
from app.api import settings as settings_api
from app.dependencies import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    dag_store = DagStore(db_path=settings.dag_db_path)
    await dag_store.initialize()
    app.state.dag_store = dag_store
    app.state.compile_jobs = {}  # upload_id -> {"status": ..., "result"/"error": ...}
    yield
    await dag_store.close()


app = FastAPI(title="WikiForge", version="0.1.0", lifespan=lifespan)

settings = get_settings()
origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(wiki.router)
app.include_router(chat.router)
app.include_router(search.router)
app.include_router(graph.router)
app.include_router(lint.router)
app.include_router(compile_api.router)
app.include_router(settings_api.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
