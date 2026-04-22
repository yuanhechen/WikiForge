import asyncio
import logging
import traceback

from fastapi import APIRouter, Request, HTTPException, Depends
from pydantic import BaseModel

from app.config import Settings
from app.dependencies import get_settings, create_llm_provider
from app.storage.raw_store import RawStore
from app.storage.log_store import LogStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/compile", tags=["compile"])


class CompileRequest(BaseModel):
    upload_id: str
    category: str


async def _run_compile_pipeline(upload_id: str, category: str, settings: Settings, dag_store, app_state) -> None:
    """Background task: run the full compile pipeline (parse → L2/L1/L0 → DAG → vectorize → cross-refs)."""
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
            embedding_api_key=settings.embedding_api_key,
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

        result = await pipeline.compile(upload_id, category)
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
async def start_compile(
    body: CompileRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    upload_id = body.upload_id
    category = body.category

    # Validate: upload must exist
    raw_store = RawStore(base_path=settings.raw_store_path)
    files = raw_store.list_files(upload_id)
    if not files:
        raise HTTPException(status_code=404, detail=f"No files found for upload_id: {upload_id}")

    # Validate: no compile already pending for this upload_id
    existing = getattr(request.app.state, "compile_jobs", {}).get(upload_id)
    if existing and existing.get("status") == "pending":
        raise HTTPException(status_code=409, detail=f"Compile already pending for upload_id: {upload_id}")

    dag_store = getattr(request.app.state, "dag_store", None)
    if dag_store is None:
        raise HTTPException(status_code=500, detail="DAG store not initialized")

    request.app.state.compile_jobs[upload_id] = {"status": "pending"}
    asyncio.create_task(_run_compile_pipeline(upload_id, category, settings, dag_store, request.app.state))

    return {"upload_id": upload_id, "category": category, "status": "pending"}
