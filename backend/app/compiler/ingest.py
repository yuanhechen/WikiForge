import asyncio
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


@dataclass
class CompileResult:
    upload_id: str
    total_files: int
    processed: int
    failed: int
    pages_created: int


class FormatRouter:
    def route(self, filename: str) -> str:
        ext = Path(filename).suffix.lower()
        return _EXTENSION_MAP.get(ext, "unknown")


class IngestPipeline:
    def __init__(self, raw_store, docling_store, wiki_store, vector_store,
                 dag_store, log_store, llm, layer_builder, dag_compressor, link_engine):
        self.raw_store = raw_store
        self.docling_store = docling_store
        self.wiki_store = wiki_store
        self.vector_store = vector_store
        self.dag_store = dag_store
        self.log_store = log_store
        self.llm = llm
        self.layer_builder = layer_builder
        self.dag_compressor = dag_compressor
        self.link_engine = link_engine
        self.router = FormatRouter()

    async def process_file(self, upload_id: str, filename: str) -> IngestResult:
        format_type = self.router.route(filename)
        if format_type == "unknown":
            logger.warning(f"Unsupported format: {filename}")
            return IngestResult(doc_id="", format_type=format_type, status="unprocessed", error="Unknown format")

        doc_id = f"{upload_id}_{Path(filename).stem}"
        if self.docling_store.exists(doc_id):
            return IngestResult(doc_id=doc_id, format_type=format_type, status="success")

        file_path = self.raw_store.get_path(upload_id, filename)

        try:
            if format_type == "audio":
                return IngestResult(doc_id="", format_type=format_type, status="unprocessed", error="Audio pipeline not yet supported")

            result_dict = await self._parse_with_docling(file_path, format_type)
            self.docling_store.store(doc_id, result_dict)
            self.log_store.append("ingest", filename, f"Format: {format_type}, Status: success")
            return IngestResult(doc_id=doc_id, format_type=format_type, status="success")
        except Exception as e:
            logger.error(f"Failed to parse {filename}: {e}")
            self.log_store.append("ingest", filename, f"Format: {format_type}, Status: failed, Error: {str(e)}")
            return IngestResult(doc_id="", format_type=format_type, status="failed", error=str(e))

    async def _parse_with_docling(self, file_path: str, format_type: str) -> dict:
        from docling.document_converter import DocumentConverter

        converter = DocumentConverter()
        result = await asyncio.to_thread(converter.convert, file_path)
        return result.document.export_to_dict()

    async def compile(self, upload_id: str, category: str | None = None) -> CompileResult:
        """End-to-end: parse -> extract -> L2 -> L1/L0 -> DAG -> links -> vectorize -> log"""
        files = self.raw_store.list_files(upload_id)
        if not files:
            return CompileResult(upload_id=upload_id, total_files=0, processed=0, failed=0, pages_created=0)

        # Auto-infer category from first file if not provided
        if not category:
            category = Path(files[0]).stem if files else "default"

        pages_created = 0
        processed = 0
        failed = 0

        for f in files:
            # 1. Parse
            ingest_result = await self.process_file(upload_id, f)
            if ingest_result.status != "success":
                if ingest_result.status == "failed":
                    failed += 1
                continue
            processed += 1

            # 2. Load DoclingDocument and extract text
            doc_data = self.docling_store.load(ingest_result.doc_id)
            if doc_data is None:
                failed += 1
                processed -= 1
                continue
            doc_text = self._extract_text(doc_data)
            page_id = Path(f).stem

            # 3. Generate L2
            l2 = await self.layer_builder.generate_l2(category, page_id, doc_text, source_file=f)
            pages_created += 1

            # 4. Generate L1 and L0
            l1 = await self.layer_builder.generate_l1(category, page_id, l2.content)
            l0 = await self.layer_builder.generate_l0(category, page_id, l1.content)

            # 5. Create DAG leaf summary
            await self.dag_compressor.create_leaf_summary(
                summary_id=f"{category}_{page_id}",
                source_ids=[page_id],
                content=l2.content,
            )

            # 6. Vectorize L0 and L1
            try:
                self.vector_store.index(
                    page_id=f"{category}_{page_id}",
                    level="l0",
                    text=l0.content,
                    metadata={"category": category, "page_id": page_id, "level": "l0"},
                )
                self.vector_store.index(
                    page_id=f"{category}_{page_id}",
                    level="l1",
                    text=l1.content,
                    metadata={"category": category, "page_id": page_id, "level": "l1"},
                )
            except Exception as e:
                logger.warning(f"Vectorization failed for {category}/{page_id}: {e}")

            # 7. Log
            self.log_store.append("compile", f"{category}/{page_id}", "Compiled successfully")

        # 8. Discover cross-references
        all_pages: dict[str, str] = {}
        for pid in self.wiki_store.list_pages(category):
            content = self.wiki_store.read_page(category, pid, ContextLevel.DETAIL)
            if content:
                all_pages[pid] = content

        if all_pages:
            cooccurrences = self.link_engine.find_cooccurrences(all_pages)
            # Log discovered cross-references
            if cooccurrences:
                for entity, page_ids in cooccurrences:
                    self.log_store.append("crossref", entity, f"Shared across: {', '.join(page_ids)}")

        # 9. Generate category-level L1 overview
        await self.layer_builder.generate_l1_for_category(category, self.wiki_store)

        return CompileResult(
            upload_id=upload_id,
            total_files=len(files),
            processed=processed,
            failed=failed,
            pages_created=pages_created,
        )

    def _extract_text(self, doc_data: dict) -> str:
        """Extract readable text from DoclingDocument dict.

        The Docling document structure varies across formats. This method
        tries several known key paths with fallbacks.
        """
        texts: list[str] = []

        # Try "main-text" key (Docling v2 structure)
        if "main-text" in doc_data:
            for item in doc_data["main-text"]:
                if isinstance(item, dict) and "text" in item:
                    texts.append(item["text"])
                elif isinstance(item, str):
                    texts.append(item)

        # Try "texts" key (alternative Docling structure)
        if not texts and "texts" in doc_data:
            for item in doc_data["texts"]:
                if isinstance(item, dict) and "text" in item:
                    texts.append(item["text"])
                elif isinstance(item, str):
                    texts.append(item)

        # Try "content" key (some export formats)
        if not texts and "content" in doc_data:
            content = doc_data["content"]
            if isinstance(content, str):
                texts.append(content)
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and "text" in item:
                        texts.append(item["text"])
                    elif isinstance(item, str):
                        texts.append(item)

        # Try "body" key
        if not texts and "body" in doc_data:
            body = doc_data["body"]
            if isinstance(body, str):
                texts.append(body)
            elif isinstance(body, dict) and "text" in body:
                texts.append(body["text"])

        if texts:
            return "\n".join(texts)

        # Fallback: stringify the entire dict (truncated)
        logger.warning("Could not find text in Docling document, using fallback stringification")
        return str(doc_data)[:2000]


# Keep ContextLevel import available for compile() method
from app.models.wiki import ContextLevel
