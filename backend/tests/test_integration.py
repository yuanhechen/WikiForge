import pytest
import tempfile
from pathlib import Path
from typing import Any

from chromadb.api.types import EmbeddingFunction

from app.storage.raw_store import RawStore
from app.storage.docling_store import DoclingStore
from app.storage.wiki_store import WikiStore
from app.storage.dag_store import DagStore
from app.storage.vector_store import VectorStore
from app.storage.log_store import LogStore
from app.compiler.ingest import FormatRouter
from app.compiler.layer_builder import LayerBuilder
from app.compiler.link_engine import LinkEngine
from app.lint.checker import LintChecker
from app.models.wiki import ContextLevel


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


class FakeLLM:
    async def generate(self, prompt, max_tokens=2000):
        if "abstract" in prompt.lower() or "L0" in prompt:
            return "A topic about programming. Tags: python, async"
        return "## Overview\n- Key point 1\n- Related: [[asyncio]]"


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
    vector.index("python-async", "L0", l0.content, {"category": "prog"})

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
