import logging
from pathlib import Path
import uuid

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Request

from app.config import Settings
from app.dependencies import get_raw_store, get_log_store, get_settings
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

    return {"upload_id": upload_id, "files": saved}


@router.get("/status/{upload_id}")
async def upload_status(upload_id: str, request: Request):
    job = getattr(request.app.state, "compile_jobs", {}).get(upload_id)
    if not job:
        return {"status": "unknown"}
    return job
