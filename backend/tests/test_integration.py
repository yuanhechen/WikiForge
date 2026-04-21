import pytest
import tempfile
from pathlib import Path
from typing import Any, AsyncGenerator

from chromadb.api.types import EmbeddingFunction

from app.storage.raw_store import RawStore
from app.storage.docling_store import DoclingStore
from app.storage.wiki_store import WikiStore
from app.storage.dag_store import DagStore
from app.storage.vector_store import VectorStore
from app.storage.log_store import LogStore
from app.compiler.ingest import FormatRouter, IngestPipeline
from app.compiler.layer_builder import LayerBuilder
from app.compiler.link_engine import LinkEngine
from app.compiler.answer_filing import AnswerFiler
from app.lint.checker import LintChecker
from app.agent.loop import AgentLoop
from app.agent.executor import ToolExecutor
from app.agent.context import AgentContextAssembler
from app.agent.llm_provider import (
    LLMProvider, LLMMessage, ToolCall, ToolResult, ToolDef, AgentResponse,
)
from app.agent.tools.wiki_query import WikiReadTool
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel


_DIM = 384


class DummyEmbeddingFunction(EmbeddingFunction[Any]):
    """Bag-of-words embedding for tests — no network calls."""

    def __init__(self) -> None:
        self._vocab: dict[str, int] = {}

    def _tokenize(self, text: str) -> list[str]:
        return text.lower().split()

    def _vec_for_text(self, text: str) -> list[float]:
        tokens = self._tokenize(text)
        vec = [0.0] * _DIM
        for token in tokens:
            if token not in self._vocab:
                self._vocab[token] = len(self._vocab) % _DIM
            idx = self._vocab[token]
            vec[idx] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]

    def __call__(self, input: Any) -> Any:  # noqa: A002
        texts = input if isinstance(input, list) else [input]
        return [self._vec_for_text(t) for t in texts]


class FakeLLM(LLMProvider):
    """Fake LLM that returns canned responses based on prompt content."""

    async def stream(self, messages, tools=None, **kwargs):
        prompt_text = " ".join(m.content or "" for m in messages)
        if "filed" in prompt_text.lower() or "valuable" in prompt_text.lower():
            yield "yes"
        elif "abstract" in prompt_text.lower() or "L0" in prompt_text:
            yield "A topic about programming. Tags: python, async"
        else:
            yield "## Overview\n- Key point 1\n- Related: [[asyncio]]"

    async def complete(self, messages, tools=None, **kwargs) -> AgentResponse:
        prompt_text = " ".join(m.content or "" for m in messages)
        if "filed" in prompt_text.lower() or "valuable" in prompt_text.lower():
            content = "yes"
        elif "abstract" in prompt_text.lower() or "L0" in prompt_text:
            content = "A topic about programming. Tags: python, async"
        elif "overview" in prompt_text.lower() or "L1" in prompt_text:
            content = "## Overview\n- Key point 1\n- Related: [[asyncio]]"
        else:
            content = "## Summary\n- Key point 1\n- Related: [[asyncio]]"
        return AgentResponse(content=content, tool_calls=[], finish_reason="stop")


class MockLLM(LLMProvider):
    """Mock LLM that returns a sequence of predetermined AgentResponses."""

    def __init__(self, responses: list[AgentResponse]):
        self.responses = responses
        self.call_count = 0

    async def stream(self, messages, tools=None, **kwargs) -> AsyncGenerator[str, None]:
        resp = self.responses[min(self.call_count, len(self.responses) - 1)]
        yield resp.content

    async def complete(self, messages, tools=None, **kwargs) -> AgentResponse:
        resp = self.responses[min(self.call_count, len(self.responses) - 1)]
        self.call_count += 1
        return resp


def test_format_router():
    router = FormatRouter()
    assert router.route("report.pdf") == "pdf"
    assert router.route("notes.md") == "md"
    assert router.route("data.xyz") == "unknown"


@pytest.mark.asyncio
async def test_full_ingest_and_query_flow(tmp_path):
    raw = RawStore(str(tmp_path / "raw"))
    docling = DoclingStore(str(tmp_path / "parsed"))
    wiki = WikiStore(str(tmp_path / "wiki"))
    dag = DagStore(str(tmp_path / "dag.db"))
    await dag.initialize()
    vector = VectorStore(str(tmp_path / "chroma"), embedding_function=DummyEmbeddingFunction())
    log = LogStore(str(tmp_path / "log.md"))
    llm = FakeLLM()

    # Step 1: Store raw file
    raw.store("up-001", "notes.md", b"# Python Async\n\nContent about [[asyncio]].")

    # Step 2: Build layers
    builder = LayerBuilder(llm=llm, wiki_store=wiki)
    l2 = await builder.generate_l2("prog", "python-async", "# Python Async\n\nContent about [[asyncio]].", "notes.md")
    l1 = await builder.generate_l1("prog", "python-async", l2.content)
    l0 = await builder.generate_l0("prog", "python-async", l1.content)

    # Step 3: Index in vector store
    vector.index("python-async", "l0", l0.content, {"category": "prog"})

    # Step 4: Query vector store
    results = vector.search("python async programming", top_k=3)
    assert len(results) >= 1
    assert results[0]["id"] == "python-async"

    # Step 5: Read wiki pages at each level
    l2_loaded = wiki.read_page("prog", "python-async", ContextLevel.DETAIL)
    assert l2_loaded is not None
    assert "Python Async" in l2_loaded

    l1_loaded = wiki.read_page("prog", "python-async", ContextLevel.OVERVIEW)
    assert l1_loaded is not None

    l0_loaded = wiki.read_page("prog", "python-async", ContextLevel.ABSTRACT)
    assert l0_loaded is not None

    # Step 6: Extract links and check lint
    link_engine = LinkEngine()
    links = link_engine.extract_wikilinks(l2.content)
    assert "asyncio" in links

    checker = LintChecker(wiki_store=wiki, dag_store=dag)
    missing = checker.find_missing_links("prog")
    # asyncio is linked but doesn't exist as a page yet
    assert "asyncio" in missing

    # Step 7: Log the operation
    log.append("ingest", "notes.md", "Full ingest pipeline completed")
    recent = log.get_recent(1)
    assert len(recent) == 1
    assert "ingest" in recent[0]

    await dag.close()


def test_link_engine_cooccurrence():
    engine = LinkEngine()
    pages = {
        "python-async": "Python [[asyncio]] patterns.",
        "python-asyncio": "The [[asyncio]] library details.",
    }
    pairs = engine.find_cooccurrences(pages)
    assert any("asyncio" in str(p) for p in pairs)


# ---- New integration tests ----


@pytest.mark.asyncio
async def test_agent_loop_integration(tmp_path):
    """Test that AgentLoop properly iterates with tool calls against real stores."""
    wiki_store = WikiStore(str(tmp_path / "wiki"))

    # Pre-populate a wiki page so WikiReadTool can read it
    page = WikiPage(
        meta=WikiPageMeta(
            page_id="page1",
            category="test",
            title="Page1",
            context_level=ContextLevel.DETAIL,
        ),
        content="Content about [[Python]]",
    )
    wiki_store.write_page(page)

    # Mock LLM: first returns a tool call to read the page, then returns text
    mock_llm = MockLLM(responses=[
        AgentResponse(
            content="I will read page1.",
            tool_calls=[ToolCall(id="1", name="wiki_read", arguments={"category": "test", "page_id": "page1"})],
            finish_reason="tool_use",
        ),
        AgentResponse(
            content="I read the page about Python.",
            tool_calls=[],
            finish_reason="stop",
        ),
    ])

    tools = [WikiReadTool(wiki_store)]
    executor = ToolExecutor(tools)
    context_assembler = AgentContextAssembler()
    loop = AgentLoop(llm=mock_llm, executor=executor, context_assembler=context_assembler, max_turns=10)

    result = await loop.run("Read page1")
    assert "Python" in result or "page1" in result.lower()
    assert mock_llm.call_count == 2


@pytest.mark.asyncio
async def test_compiler_compile_flow(tmp_path):
    """Test the IngestPipeline.compile() end-to-end flow with mock stores and LLM."""
    raw = RawStore(str(tmp_path / "raw"))
    docling = DoclingStore(str(tmp_path / "parsed"))
    wiki = WikiStore(str(tmp_path / "wiki"))
    dag = DagStore(str(tmp_path / "dag.db"))
    await dag.initialize()
    vector = VectorStore(str(tmp_path / "chroma"), embedding_function=DummyEmbeddingFunction())
    log = LogStore(str(tmp_path / "log.md"))
    llm = FakeLLM()
    layer_builder = LayerBuilder(llm=llm, wiki_store=wiki)
    dag_compressor = __import__("app.compiler.dag_compressor", fromlist=["DagCompressor"]).DagCompressor(llm=llm, dag_store=dag)
    link_engine = LinkEngine()

    pipeline = IngestPipeline(
        raw_store=raw,
        docling_store=docling,
        wiki_store=wiki,
        vector_store=vector,
        dag_store=dag,
        log_store=log,
        llm=llm,
        layer_builder=layer_builder,
        dag_compressor=dag_compressor,
        link_engine=link_engine,
    )

    # Store a markdown file in raw
    raw.store("up-001", "python-tips.md", b"# Python Tips\n\nUse [[asyncio]] for concurrency.")

    # Pre-seed docling store so process_file won't call Docling (which needs a real file)
    docling.store("up-001_python-tips", {"content": "# Python Tips\n\nUse [[asyncio]] for concurrency."})

    result = await pipeline.compile("up-001", category="prog")
    assert result.processed == 1
    assert result.pages_created >= 1

    # Verify wiki page was created
    l2 = wiki.read_page("prog", "python-tips", ContextLevel.DETAIL)
    assert l2 is not None

    # Verify vector store was indexed
    results = vector.search("python tips", top_k=3)
    assert len(results) >= 1

    # Verify log was written
    recent = log.get_recent(3)
    assert len(recent) >= 1

    await dag.close()


@pytest.mark.asyncio
async def test_lint_run_all(tmp_path):
    """Test that LintChecker.run_all() returns a LintReport with all 6 fields."""
    wiki = WikiStore(str(tmp_path / "wiki"))
    dag = DagStore(str(tmp_path / "dag.db"))
    await dag.initialize()

    # Create a page with a wikilink to a non-existent page
    page = WikiPage(
        meta=WikiPageMeta(
            page_id="mypage",
            category="demo",
            title="My Page",
            context_level=ContextLevel.DETAIL,
        ),
        content="This page discusses [[orphan-topic]] and [[missing-link]].",
    )
    wiki.write_page(page)

    checker = LintChecker(wiki_store=wiki, dag_store=dag)
    report = await checker.run_all("demo")

    # Verify all 6 fields exist on the LintReport
    assert hasattr(report, "category")
    assert hasattr(report, "orphans")
    assert hasattr(report, "missing_links")
    assert hasattr(report, "missing_concepts")
    assert hasattr(report, "stale_summaries")
    assert hasattr(report, "contradictions")
    assert hasattr(report, "data_gaps")
    assert report.category == "demo"

    # missing_links should contain the orphan-topic and missing-link
    assert "orphan-topic" in report.missing_links
    assert "missing-link" in report.missing_links

    await dag.close()


@pytest.mark.asyncio
async def test_answer_filer_integration(tmp_path):
    """Integration test: AnswerFiler with real WikiStore and LogStore."""
    wiki = WikiStore(str(tmp_path / "wiki"))
    log = LogStore(str(tmp_path / "log.md"))
    llm = FakeLLM()
    filer = AnswerFiler(llm=llm, wiki_store=wiki, log_store=log)

    # File a valuable answer
    page_id = await filer.file_answer("tech", "What is async programming?", "Async programming allows concurrent execution...")
    assert page_id is not None

    # Verify the page exists in wiki
    detail = wiki.read_page("tech", page_id, ContextLevel.DETAIL)
    assert detail is not None
    assert "async programming" in detail.lower()

    # Verify the abstract exists (LLM was provided)
    abstract = wiki.read_page("tech", page_id, ContextLevel.ABSTRACT)
    assert abstract is not None

    # Verify the log entry
    recent = log.get_recent(1)
    assert len(recent) == 1
    assert "answer-filed" in recent[0]
