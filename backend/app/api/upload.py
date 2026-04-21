from fastapi import APIRouter, UploadFile, File
from app.storage.raw_store import RawStore
from app.config import Settings
import uuid

router = APIRouter(prefix="/upload", tags=["upload"])

@router.post("/")
async def upload_folder(files: list[UploadFile] = File(...)):
    upload_id = str(uuid.uuid4())[:8]
    settings = Settings()
    raw_store = RawStore(base_path=settings.raw_store_path)

    saved = []
    for f in files:
        content = await f.read()
        if len(content) > settings.max_file_size_mb * 1024 * 1024:
            continue
        raw_store.store(upload_id, f.filename, content)
        saved.append(f.filename)

    return {"upload_id": upload_id, "files": saved, "status": "uploaded"}
