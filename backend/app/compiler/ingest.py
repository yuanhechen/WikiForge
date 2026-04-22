import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import logging

logger = logging.getLogger(__name__)

_EXTENSION_MAP = {
    ".pdf": "pdf",
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".tif": "image", ".tiff": "image", ".bmp": "image", ".webp": "image",
    ".docx": "docx", ".dotx": "docx", ".docm": "docx", ".doc": "doc",
    ".pptx": "pptx", ".potx": "pptx", ".ppsx": "pptx",
    ".xlsx": "xlsx", ".xlsm": "xlsx",
    ".html": "html", ".htm": "html",
    ".md": "text", ".txt": "text", ".csv": "csv",
    ".wav": "audio", ".mp3": "audio", ".m4a": "audio", ".flac": "audio",
}

# Formats that should be read directly as text, not parsed through Docling
_DIRECT_TEXT_FORMATS = {"text", "csv"}

# Formats Docling doesn't support natively — need LibreOffice conversion
_LEGACY_OFFICE_FORMATS = {"doc"}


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
        self._converter = None

    def _get_converter(self):
        """Lazily create and reuse a single DocumentConverter instance."""
        if self._converter is None:
            from docling.document_converter import DocumentConverter
            self._converter = DocumentConverter()
        return self._converter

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

            if format_type in _DIRECT_TEXT_FORMATS:
                # Read text/CSV files directly without Docling
                result_dict = await self._read_text_file(file_path, format_type)
            elif format_type in _LEGACY_OFFICE_FORMATS:
                # Try Docling first; if it fails, try LibreOffice conversion
                try:
                    result_dict = await self._parse_with_docling(file_path, format_type)
                except Exception:
                    result_dict = await self._convert_legacy_office(file_path, format_type)
            else:
                result_dict = await self._parse_with_docling(file_path, format_type)
            self.docling_store.store(doc_id, result_dict)
            self.log_store.append("ingest", filename, f"Format: {format_type}, Status: success")
            return IngestResult(doc_id=doc_id, format_type=format_type, status="success")
        except Exception as e:
            logger.error(f"Failed to parse {filename}: {e}")
            self.log_store.append("ingest", filename, f"Format: {format_type}, Status: failed, Error: {str(e)}")
            return IngestResult(doc_id="", format_type=format_type, status="failed", error=str(e))

    async def _parse_with_docling(self, file_path: str, format_type: str) -> dict:
        converter = self._get_converter()
        result = await asyncio.to_thread(converter.convert, file_path)
        doc_dict = result.document.export_to_dict()
        # Also store markdown text for reliable content extraction
        md_text = result.document.export_to_markdown()
        doc_dict["_markdown_text"] = md_text
        return doc_dict

    async def _read_text_file(self, file_path: str, format_type: str) -> dict:
        """Read text/CSV files directly without Docling.

        Tries UTF-8 first, then GBK/GB2312 for Chinese-encoded files.
        Returns a dict with _markdown_text for compatibility with _extract_text.
        """
        # Read with encoding detection
        content = None
        for encoding in ("utf-8", "gbk", "gb2312", "latin-1"):
            try:
                content = await asyncio.to_thread(
                    lambda: Path(file_path).read_text(encoding=encoding)
                )
                break
            except (UnicodeDecodeError, UnicodeError):
                continue

        if content is None:
            raise ValueError(f"Could not decode text file: {file_path}")

        # For CSV, format as a simple table in markdown
        if format_type == "csv":
            lines = content.strip().split("\n")
            if lines:
                # Detect delimiter
                first_line = lines[0]
                delimiter = "|" if "|" in first_line else ("," if "," in first_line else "\t")
                # Format as markdown table
                rows = [line.split(delimiter) for line in lines if line.strip()]
                if rows:
                    # Build markdown table
                    header = "| " + " | ".join(cell.strip() for cell in rows[0]) + " |"
                    separator = "| " + " | ".join("---" for _ in rows[0]) + " |"
                    body_lines = ["| " + " | ".join(cell.strip() for cell in row) + " |" for row in rows[1:]]
                    content = header + "\n" + separator + "\n" + "\n".join(body_lines)

        return {"_markdown_text": content, "content": content}

    async def _convert_legacy_office(self, file_path: str, format_type: str) -> dict:
        """Convert legacy Office formats (.doc) via LibreOffice, then parse with Docling.

        Falls back to olefile text extraction if LibreOffice is not available.
        """
        import shutil
        import tempfile

        libreoffice_cmd = shutil.which("libreoffice") or shutil.which("soffice")
        if libreoffice_cmd is None:
            logger.warning(f"LibreOffice not found — trying olefile for .doc: {file_path}")
            # Try olefile to extract text from .doc binary
            try:
                import olefile
                ole = await asyncio.to_thread(olefile.OleFileIO, file_path)
                if ole.exists("WordDocument"):
                    # Try to read the 1Table or 0Table stream which contains text
                    for stream_name in ["1Table", "0Table"]:
                        if ole.exists(stream_name):
                            data = await asyncio.to_thread(ole.openstream, stream_name)
                            content_bytes = await asyncio.to_thread(data.read)
                            # Try to decode
                            for enc in ("utf-16-le", "gbk", "gb2312", "latin-1"):
                                try:
                                    content = content_bytes.decode(enc, errors="ignore")
                                    # Filter to printable only
                                    content = "".join(c for c in content if c.isprintable() or c in "\n\r\t")
                                    content = content.strip()
                                    if len(content) > 50:
                                        ole.close()
                                        return {"_markdown_text": content, "content": content}
                                except Exception:
                                    continue
                ole.close()
            except ImportError:
                logger.warning("olefile not installed, cannot extract .doc text")
            except Exception as e:
                logger.warning(f"olefile extraction failed: {e}")

            raise ValueError(
                f"Cannot parse .doc file: LibreOffice not found and olefile extraction failed. "
                f"Install LibreOffice or `pip install olefile` for .doc support: {file_path}"
            )

        # Convert .doc to .docx via LibreOffice
        with tempfile.TemporaryDirectory() as tmpdir:
            cmd = [
                libreoffice_cmd, "--headless", "--convert-to", "docx",
                "--outdir", tmpdir, file_path,
            ]
            proc = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

            if proc.returncode != 0:
                raise ValueError(f"LibreOffice conversion failed: {stderr.decode(errors='ignore')}")

            # Find the converted .docx file
            converted_path = Path(tmpdir) / (Path(file_path).stem + ".docx")
            if not converted_path.exists():
                raise ValueError(f"LibreOffice did not produce output: {file_path}")

            # Parse the converted .docx with Docling
            return await self._parse_with_docling(str(converted_path), "docx")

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

        Priority order:
        1. _markdown_text (export_to_markdown output, best quality)
        2. texts key (Docling v2 top-level text items)
        3. body.children with $ref resolution (Docling v2 structure)
        4. main-text / content / body (legacy paths)
        5. Fallback: stringification (truncated)
        """
        # 1. Prefer markdown text (stored by _parse_with_docling)
        if "_markdown_text" in doc_data:
            md = doc_data["_markdown_text"]
            if md and md.strip():
                return md

        texts: list[str] = []

        # 2. Docling v2: texts top-level key
        if "texts" in doc_data:
            for item in doc_data["texts"]:
                if isinstance(item, dict) and "text" in item:
                    text = item["text"]
                    if text and text.strip():
                        texts.append(text)
            if texts:
                return "\n".join(texts)

        # 3. Docling v2: body.children with $ref resolution
        if "body" in doc_data and isinstance(doc_data["body"], dict) and "children" in doc_data["body"]:
            children = doc_data["body"]["children"]
            if isinstance(children, list):
                ref_prefix = "#/texts/"
                for child in children:
                    if isinstance(child, dict) and "$ref" in child:
                        ref = child["$ref"]
                        if isinstance(ref, str) and ref.startswith(ref_prefix):
                            try:
                                idx = int(ref[len(ref_prefix):])
                                text_item = doc_data.get("texts", [])[idx] if idx < len(doc_data.get("texts", [])) else None
                                if isinstance(text_item, dict) and "text" in text_item:
                                    t = text_item["text"]
                                    if t and t.strip():
                                        texts.append(t)
                            except (ValueError, IndexError):
                                pass
                    elif isinstance(child, dict) and "text" in child:
                        t = child["text"]
                        if t and t.strip():
                            texts.append(t)
            if texts:
                return "\n".join(texts)

        # 4. main-text key (legacy)
        if "main-text" in doc_data:
            for item in doc_data["main-text"]:
                if isinstance(item, dict) and "text" in item:
                    texts.append(item["text"])
                elif isinstance(item, str):
                    texts.append(item)
            if texts:
                return "\n".join(texts)

        # 5. content key
        if "content" in doc_data:
            content = doc_data["content"]
            if isinstance(content, str):
                return content
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and "text" in item:
                        texts.append(item["text"])
                    elif isinstance(item, str):
                        texts.append(item)
            if texts:
                return "\n".join(texts)

        # 6. body as string or dict with text (no children)
        if "body" in doc_data:
            body = doc_data["body"]
            if isinstance(body, str):
                return body
            elif isinstance(body, dict) and "text" in body:
                return body["text"]

        # Fallback: stringify the entire dict (truncated)
        logger.warning("Could not find text in Docling document, using fallback stringification")
        return str(doc_data)[:2000]


# Keep ContextLevel import available for compile() method
from app.models.wiki import ContextLevel
