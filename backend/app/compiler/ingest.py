from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import logging

logger = logging.getLogger(__name__)

_EXTENSION_MAP = {
    ".pdf": "pdf",
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".tif": "image", ".tiff": "image", ".bmp": "image", ".webp": "image",
    ".docx": "docx", ".dotx": "docx", ".docm": "docx",
    ".pptx": "pptx", ".potx": "pptx", ".ppsx": "pptx",
    ".xlsx": "xlsx", ".xlsm": "xlsx",
    ".html": "html", ".htm": "html",
    ".md": "md", ".txt": "md",
    ".wav": "audio", ".mp3": "audio", ".m4a": "audio", ".flac": "audio",
}

@dataclass
class IngestResult:
    doc_id: str
    format_type: str
    status: str   # "success", "failed", "unprocessed"
    error: Optional[str] = None

class FormatRouter:
    def route(self, filename: str) -> str:
        ext = Path(filename).suffix.lower()
        return _EXTENSION_MAP.get(ext, "unknown")

class IngestPipeline:
    def __init__(self, raw_store, docling_store, log_store):
        self.raw_store = raw_store
        self.docling_store = docling_store
        self.log_store = log_store
        self.router = FormatRouter()

    async def process_file(self, upload_id: str, filename: str) -> IngestResult:
        format_type = self.router.route(filename)
        if format_type == "unknown":
            logger.warning(f"Unsupported format: {filename}")
            return IngestResult(doc_id="", format_type=format_type, status="unprocessed", error="Unsupported format")

        raw_path = self.raw_store.get_path(upload_id, filename)
        doc_id = f"{upload_id}::{filename}"

        if self.docling_store.exists(doc_id):
            return IngestResult(doc_id=doc_id, format_type=format_type, status="success")

        try:
            docling_doc = await self._parse_with_docling(raw_path, format_type)
            self.docling_store.store(doc_id, docling_doc)
            self.log_store.append("ingest", filename, f"Format: {format_type}, Status: success")
            return IngestResult(doc_id=doc_id, format_type=format_type, status="success")
        except Exception as e:
            logger.error(f"Failed to parse {filename}: {e}")
            self.log_store.append("ingest", filename, f"Format: {format_type}, Status: failed, Error: {str(e)}")
            return IngestResult(doc_id=doc_id, format_type=format_type, status="failed", error=str(e))

    async def _parse_with_docling(self, file_path: str, format_type: str) -> dict:
        from docling.document_converter import DocumentConverter
        converter = DocumentConverter()
        result = converter.convert(file_path)
        return result.document.export_to_dict()
