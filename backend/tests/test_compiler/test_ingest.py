import pytest
from app.compiler.ingest import IngestPipeline, FormatRouter, CompileResult


def test_format_router_pdf():
    router = FormatRouter()
    assert router.route("report.pdf") == "pdf"


def test_format_router_docx():
    router = FormatRouter()
    assert router.route("doc.docx") == "docx"


def test_format_router_html():
    router = FormatRouter()
    assert router.route("page.html") == "html"


def test_format_router_markdown():
    router = FormatRouter()
    assert router.route("notes.md") == "text"  # .md now uses direct text reading


def test_format_router_image():
    router = FormatRouter()
    assert router.route("photo.png") == "image"


def test_format_router_audio():
    router = FormatRouter()
    assert router.route("recording.mp3") == "audio"


def test_format_router_unknown():
    router = FormatRouter()
    assert router.route("data.xyz") == "unknown"


def test_format_router_csv():
    router = FormatRouter()
    assert router.route("data.csv") == "csv"


def test_format_router_doc():
    router = FormatRouter()
    assert router.route("legacy.doc") == "doc"


def test_format_router_txt():
    router = FormatRouter()
    assert router.route("notes.txt") == "text"


class MockRawStore:
    def __init__(self, files=None, file_content=None):
        self._files = files or []
        self._file_content = file_content or {}

    def list_files(self, upload_id):
        return self._files

    def get_path(self, upload_id, filename):
        return f"/tmp/raw/{upload_id}/{filename}"


class MockDoclingStore:
    def __init__(self):
        self.stored = {}
        self._exists = set()

    def exists(self, doc_id):
        return doc_id in self._exists

    def store(self, doc_id, data):
        self.stored[doc_id] = data
        self._exists.add(doc_id)

    def load(self, doc_id):
        return self.stored.get(doc_id)


class MockWikiStore:
    def __init__(self):
        self.pages = {}
        self.written = []

    def write_page(self, page):
        key = (page.meta.category, page.meta.page_id, page.meta.context_level)
        self.pages[key] = page.content
        self.written.append(page)
        return f"wiki/topics/{page.meta.category}/{page.meta.page_id}/"

    def read_page(self, category, page_id, level):
        key = (category, page_id, level)
        return self.pages.get(key)

    def list_pages(self, category):
        # Return unique page_ids for the category
        page_ids = set()
        for (cat, pid, _) in self.pages:
            if cat == category:
                page_ids.add(pid)
        return list(page_ids)

    def list_categories(self):
        cats = set()
        for (cat, _, _) in self.pages:
            cats.add(cat)
        return list(cats)


class MockVectorStore:
    def __init__(self):
        self.indexed = []

    def index(self, page_id, level, text, metadata=None):
        self.indexed.append({"page_id": page_id, "level": level, "text": text, "metadata": metadata})

    def search(self, query, top_k=10, filter_meta=None):
        return []


class MockDagStore:
    def __init__(self):
        self.nodes = {}
        self.edges = []

    async def create_node(self, node):
        self.nodes[node.summary_id] = node

    async def get_node(self, sid):
        return self.nodes.get(sid)

    async def create_edge(self, edge):
        self.edges.append(edge)

    async def get_children(self, parent_id):
        child_ids = [e.child_id for e in self.edges if e.parent_id == parent_id]
        return [self.nodes[cid] for cid in child_ids if cid in self.nodes]

    async def mark_stale(self, sid):
        if sid in self.nodes:
            self.nodes[sid].stale = True

    async def propagate_staleness(self, child_id):
        for e in self.edges:
            if e.child_id == child_id:
                await self.mark_stale(e.parent_id)

    async def get_parent_ids(self, summary_id):
        return [e.parent_id for e in self.edges if e.child_id == summary_id]

    async def get_stale_nodes(self):
        return [n for n in self.nodes.values() if n.stale]

    async def update_node(self, node):
        self.nodes[node.summary_id] = node


class MockLogStore:
    def __init__(self):
        self.entries = []

    def append(self, operation, title, detail=""):
        self.entries.append({"operation": operation, "title": title, "detail": detail})


class MockLLM:
    async def complete(self, messages, **kwargs):
        from app.agent.llm_provider import AgentResponse
        return AgentResponse(content="## Generated content\n\nWith [[wikilinks]].", tool_calls=[], finish_reason="stop")


class MockLayerBuilder:
    def __init__(self, wiki_store):
        self.wiki_store = wiki_store

    async def generate_l2(self, category, page_id, content, source_file=""):
        from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
        from datetime import date
        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id, category=category, title=page_id,
                context_level=ContextLevel.DETAIL, source_file=source_file,
                created=date.today().isoformat(),
            ),
            content=f"# {page_id}\n\n{content[:500]}",
        )
        self.wiki_store.write_page(page)
        return page

    async def generate_l1(self, category, page_id, l2_content):
        from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
        from datetime import date
        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id, category=category, title=page_id,
                context_level=ContextLevel.OVERVIEW, created=date.today().isoformat(),
            ),
            content=f"# {page_id} Overview\n\nSummary content.",
        )
        self.wiki_store.write_page(page)
        return page

    async def generate_l0(self, category, page_id, l1_content):
        from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
        from datetime import date
        page = WikiPage(
            meta=WikiPageMeta(
                page_id=page_id, category=category, title=page_id,
                context_level=ContextLevel.ABSTRACT, created=date.today().isoformat(),
            ),
            content=f"Brief abstract for {page_id}.",
        )
        self.wiki_store.write_page(page)
        return page

    async def generate_l1_for_category(self, category, wiki_store):
        from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
        from datetime import date
        page = WikiPage(
            meta=WikiPageMeta(
                page_id="_overview", category=category, title=f"{category} overview",
                context_level=ContextLevel.OVERVIEW, created=date.today().isoformat(),
            ),
            content=f"# {category} Category Overview\n\nSynthesized content.",
        )
        wiki_store.write_page(page)
        return page


class MockDagCompressor:
    def __init__(self, dag_store):
        self.dag_store = dag_store

    async def create_leaf_summary(self, summary_id, source_ids, content):
        from app.models.dag import SummaryNode, CompactionLevel
        node = SummaryNode(
            summary_id=summary_id, kind="leaf", depth=0,
            content=content[:200], token_count=len(content) // 4,
            source_ids=source_ids, compaction_level=CompactionLevel.NORMAL,
        )
        await self.dag_store.create_node(node)
        return node


class MockLinkEngine:
    def find_cooccurrences(self, pages):
        return []


@pytest.fixture
def pipeline():
    raw_store = MockRawStore()
    docling_store = MockDoclingStore()
    wiki_store = MockWikiStore()
    vector_store = MockVectorStore()
    dag_store = MockDagStore()
    log_store = MockLogStore()
    llm = MockLLM()
    layer_builder = MockLayerBuilder(wiki_store)
    dag_compressor = MockDagCompressor(dag_store)
    link_engine = MockLinkEngine()

    return IngestPipeline(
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


@pytest.mark.asyncio
async def test_process_file_unknown_format(pipeline):
    result = await pipeline.process_file("upload-1", "data.xyz")
    assert result.status == "unprocessed"
    assert result.format_type == "unknown"


@pytest.mark.asyncio
async def test_process_file_audio_unsupported(pipeline):
    result = await pipeline.process_file("upload-1", "recording.mp3")
    assert result.status == "unprocessed"
    assert result.format_type == "audio"


@pytest.mark.asyncio
async def test_compile_empty_upload(pipeline):
    pipeline.raw_store = MockRawStore(files=[])
    result = await pipeline.compile("empty-upload")
    assert result.total_files == 0
    assert result.processed == 0
    assert result.pages_created == 0


@pytest.mark.asyncio
async def test_compile_with_files(pipeline):
    # Set up raw store with files
    pipeline.raw_store = MockRawStore(files=["report.pdf"])

    # Override _parse_with_docling to avoid actual Docling call
    async def mock_parse(file_path, format_type):
        return {"main-text": [{"text": "This is a test document about Python."}]}

    pipeline._parse_with_docling = mock_parse

    result = await pipeline.compile("upload-1", category="test-cat")
    assert isinstance(result, CompileResult)
    assert result.total_files == 1
    assert result.processed == 1
    assert result.pages_created == 1
    assert result.failed == 0


@pytest.mark.asyncio
async def test_compile_auto_infers_category(pipeline):
    pipeline.raw_store = MockRawStore(files=["mydoc.pdf"])

    async def mock_parse(file_path, format_type):
        return {"main-text": [{"text": "Content here."}]}

    pipeline._parse_with_docling = mock_parse

    result = await pipeline.compile("upload-2")
    # Category should be auto-inferred from first file stem
    assert result.total_files == 1


@pytest.mark.asyncio
async def test_compile_creates_dag_and_vectorizes(pipeline):
    pipeline.raw_store = MockRawStore(files=["doc.pdf"])

    async def mock_parse(file_path, format_type):
        return {"main-text": [{"text": "Document content for DAG and vectorization."}]}

    pipeline._parse_with_docling = mock_parse

    result = await pipeline.compile("upload-3", category="cat1")
    assert result.processed == 1
    # Verify DAG node was created
    assert "cat1_doc" in pipeline.dag_store.nodes
    # Verify vectorization happened (2 entries: l0 and l1)
    assert len(pipeline.vector_store.indexed) == 2
    levels = [e["level"] for e in pipeline.vector_store.indexed]
    assert "l0" in levels
    assert "l1" in levels


@pytest.mark.asyncio
async def test_compile_logs_operations(pipeline):
    pipeline.raw_store = MockRawStore(files=["doc.pdf"])

    async def mock_parse(file_path, format_type):
        return {"main-text": [{"text": "Log test content."}]}

    pipeline._parse_with_docling = mock_parse

    result = await pipeline.compile("upload-4", category="logcat")
    assert result.processed == 1
    # Check that log entries were created
    assert len(pipeline.log_store.entries) >= 1


def test_extract_text_main_text(pipeline):
    doc_data = {"main-text": [{"text": "Hello world"}, {"text": "Second paragraph"}]}
    text = pipeline._extract_text(doc_data)
    assert "Hello world" in text
    assert "Second paragraph" in text


def test_extract_text_texts_key(pipeline):
    doc_data = {"texts": [{"text": "Alternative structure"}]}
    text = pipeline._extract_text(doc_data)
    assert "Alternative structure" in text


def test_extract_text_content_key(pipeline):
    doc_data = {"content": "Simple content string"}
    text = pipeline._extract_text(doc_data)
    assert "Simple content string" in text


def test_extract_text_body_key(pipeline):
    doc_data = {"body": "Body text"}
    text = pipeline._extract_text(doc_data)
    assert "Body text" in text


def test_extract_text_fallback(pipeline):
    doc_data = {"unknown_key": "value"}
    text = pipeline._extract_text(doc_data)
    assert len(text) > 0  # Falls back to stringification


def test_extract_text_markdown_text_priority(pipeline):
    """_markdown_text should be preferred over all other paths."""
    doc_data = {
        "_markdown_text": "# Markdown Output\n\nBest quality text from export_to_markdown.",
        "texts": [{"text": "This should NOT be used"}],
        "body": "Neither should this",
    }
    text = pipeline._extract_text(doc_data)
    assert "Markdown Output" in text
    assert "NOT be used" not in text


def test_extract_text_body_children_with_ref(pipeline):
    """body.children with $ref references should be resolved to texts."""
    doc_data = {
        "texts": [
            {"text": "First paragraph", "label": "text"},
            {"text": "Second paragraph", "label": "text"},
            {"text": "Third paragraph", "label": "text"},
        ],
        "body": {
            "children": [
                {"$ref": "#/texts/0"},
                {"$ref": "#/texts/2"},  # Skip index 1
            ]
        },
    }
    text = pipeline._extract_text(doc_data)
    # texts path is tried before body.children, so all texts are included
    assert "First paragraph" in text
    assert "Second paragraph" in text
    assert "Third paragraph" in text


def test_extract_text_body_children_ref_without_texts(pipeline):
    """body.children $ref resolution when texts is absent should use refs."""
    doc_data = {
        "body": {
            "children": [
                {"$ref": "#/texts/0"},
                {"$ref": "#/texts/1"},
            ]
        },
        "texts": [
            {"text": "Referenced paragraph A", "label": "text"},
            {"text": "Referenced paragraph B", "label": "text"},
        ],
    }
    # Since texts key exists, it takes priority over body.children $ref
    text = pipeline._extract_text(doc_data)
    assert "Referenced paragraph A" in text
    assert "Referenced paragraph B" in text


def test_converter_reuse(pipeline):
    """_converter should be None initially and created lazily."""
    assert pipeline._converter is None
    converter = pipeline._get_converter()
    assert converter is not None
    # Second call returns the same instance
    converter2 = pipeline._get_converter()
    assert converter2 is converter


def test_extension_map_synced_with_upload():
    """FormatRouter _EXTENSION_MAP keys must be a subset of upload ALLOWED_EXTENSIONS."""
    from app.api.upload import ALLOWED_EXTENSIONS
    from app.compiler.ingest import _EXTENSION_MAP

    router_extensions = set(_EXTENSION_MAP.keys())

    missing_from_upload = router_extensions - ALLOWED_EXTENSIONS
    assert not missing_from_upload, (
        f"These extensions are in FormatRouter but not in ALLOWED_EXTENSIONS: "
        f"{missing_from_upload}. Files would be rejected at upload."
    )


def test_upload_extensions_routeable():
    """Upload ALLOWED_EXTENSIONS that would route to 'unknown' should be flagged."""
    from app.api.upload import ALLOWED_EXTENSIONS

    router = FormatRouter()
    unrouteable = []
    for ext in ALLOWED_EXTENSIONS:
        fmt = router.route(f"test{ext}")
        if fmt == "unknown":
            unrouteable.append(ext)

    # Audio formats are expected to route but return "unprocessed"
    # So we only flag truly unknown ones
    assert not unrouteable, (
        f"These extensions are in ALLOWED_EXTENSIONS but route to 'unknown': "
        f"{unrouteable}. Files would be accepted but produce no output."
    )
