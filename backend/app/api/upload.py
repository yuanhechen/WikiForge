import asyncio
import logging
import traceback
from pathlib import Path
import uuid

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Request

from app.config import Settings
from app.dependencies import get_raw_store, get_log_store, get_settings, create_llm_provider
from app.storage.raw_store import RawStore
from app.storage.log_store import LogStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/upload", tags=["upload"])

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp",
    ".docx", ".dotx", ".docm", ".doc",
    ".pptx", ".potx", ".ppsx",
    ".xlsx", ".xlsm",
    ".html", ".htm",
    ".md", ".txt", ".csv",
    # Audio accepted but processing returns "unprocessed"
    ".wav", ".mp3", ".m4a", ".flac",
}


async def _run_compile_pipeline(upload_id: str, settings: Settings, dag_store, app_state) -> None:
    """Background task: run the full compile pipeline after upload."""
    try:
        from app.storage.wiki_store import WikiStore
        from app.storage.vector_store import VectorStore
        from app.storage.docling_store import DoclingStore
        from app.compiler.ingest import IngestPipeline
        from app.compiler.layer_builder import LayerBuilder
        from app.compiler.dag_compressor import DagCompressor
        from app.compiler.link_engine import LinkEngine

        raw_store = RawStore(base_path=settings.raw_store_path)
        docling_store = DoclingStore(base_path=settings.parsed_store_path)
        wiki_store = WikiStore(base_path=settings.wiki_store_path)
        vector_store = VectorStore(
            db_path=settings.search_db_path,
            embedding_base_url=settings.embedding_base_url,
            embedding_model=settings.embedding_model,
            embedding_dim=settings.embedding_dim,
        )
        log_store = LogStore(path=settings.log_path)
        llm = create_llm_provider(settings)
        layer_builder = LayerBuilder(wiki_store=wiki_store, llm=llm)
        dag_compressor = DagCompressor(llm=llm, dag_store=dag_store)
        link_engine = LinkEngine()

        pipeline = IngestPipeline(
            raw_store=raw_store,
            docling_store=docling_store,
            wiki_store=wiki_store,
            vector_store=vector_store,
            dag_store=dag_store,
            log_store=log_store,
            llm=llm,
            layer_builder=layer_builder,
            dag_compressor=dag_compressor,
            link_engine=link_engine,
        )

        result = await pipeline.compile(upload_id)
        app_state.compile_jobs[upload_id] = {
            "status": "completed",
            "result": {
                "total_files": result.total_files,
                "processed": result.processed,
                "failed": result.failed,
                "pages_created": result.pages_created,
            },
        }
        logger.info(f"Compile completed for upload {upload_id}: {result.pages_created} pages created")
    except Exception as e:
        app_state.compile_jobs[upload_id] = {"status": "failed", "error": str(e), "traceback": traceback.format_exc()}
        logger.error(f"Compile failed for upload {upload_id}: {e}\n{traceback.format_exc()}")
        try:
            log_store = LogStore(path=settings.log_path)
            log_store.append("compile_error", upload_id, f"Compile failed: {str(e)}")
        except Exception:
            pass


@router.post("/")
async def upload_folder(
    request: Request,
    files: list[UploadFile] = File(...),
    raw_store: RawStore = Depends(get_raw_store),
    log_store: LogStore = Depends(get_log_store),
    settings: Settings = Depends(get_settings),
):
    upload_id = str(uuid.uuid4())

    # Check total folder size
    raw_base = Path(settings.raw_store_path) / upload_id
    if raw_base.exists():
        total_size = sum(f.stat().st_size for f in raw_base.rglob("*") if f.is_file())
    else:
        total_size = 0

    saved = []
    for f in files:
        ext = Path(f.filename).suffix.lower() if f.filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"File type not allowed: {ext}")

        content = await f.read()
        if len(content) > settings.max_file_size_mb * 1024 * 1024:
            raise HTTPException(status_code=400, detail=f"File too large: {f.filename}")

        total_size += len(content)
        if total_size > settings.max_folder_size_mb * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Total folder size exceeds limit")

        raw_store.store(upload_id, f.filename, content)
        saved.append(f.filename)

    log_store.append("upload", upload_id, f"Files: {', '.join(saved)}")

    # Trigger compile pipeline in background
    dag_store = getattr(request.app.state, "dag_store", None)
    if dag_store is not None:
        request.app.state.compile_jobs[upload_id] = {"status": "pending"}
        asyncio.create_task(_run_compile_pipeline(upload_id, settings, dag_store, request.app.state))

    return {"upload_id": upload_id, "files": saved, "status": "uploaded"}


@router.get("/status/{upload_id}")
async def upload_status(upload_id: str, request: Request):
    job = getattr(request.app.state, "compile_jobs", {}).get(upload_id)
    if not job:
        return {"status": "unknown"}
    return job
