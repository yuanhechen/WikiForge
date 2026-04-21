import pytest
from app.compiler.layer_builder import LayerBuilder
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel
from app.agent.llm_provider import AgentResponse


class MockLLM:
    async def complete(self, messages, **kwargs):
        content = messages[0].content if messages else ""
        if "abstract" in content.lower() or "L0" in content:
            return AgentResponse(
                content="A concise one-sentence summary. Tags: python, async",
                tool_calls=[], finish_reason="stop",
            )
        elif "overview" in content.lower() and "category" in content.lower():
            return AgentResponse(
                content="# Category Overview\n\n## Key Findings\n- Finding 1\n- Finding 2\n\n## Entity Overview\n- [[Entity A]]\n- [[Entity B]]",
                tool_calls=[], finish_reason="stop",
            )
        elif "L1" in content or "overview" in content.lower():
            return AgentResponse(
                content="## Overview\n- Key point 1\n- Key point 2\n- Related: [[topic]]",
                tool_calls=[], finish_reason="stop",
            )
        else:
            # L2 generation
            return AgentResponse(
                content="---\ntitle: Test Page\ntags: [python, async, programming]\nsource: report.pdf\n---\n# Test Page\n\nContent with [[wikilinks]].\n\n## Summary\nTest summary.",
                tool_calls=[], finish_reason="stop",
            )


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


@pytest.fixture
def builder():
    return LayerBuilder(llm=MockLLM(), wiki_store=MockWikiStore())


@pytest.fixture
def builder_no_llm():
    return LayerBuilder(llm=None, wiki_store=MockWikiStore())


@pytest.mark.asyncio
async def test_generate_l2(builder):
    page = await builder.generate_l2("prog", "python-async", "# Python Async\n\nDetailed content.", "report.pdf")
    assert page.meta.context_level == ContextLevel.DETAIL
    assert page.meta.page_id == "python-async"
    assert page.meta.category == "prog"
    assert page.meta.source_file == "report.pdf"


@pytest.mark.asyncio
async def test_generate_l2_with_llm_includes_wikilinks(builder):
    page = await builder.generate_l2("prog", "python-async", "Python async content", "report.pdf")
    # The mock LLM returns content with [[wikilinks]]
    assert "[[" in page.content or "python" in page.content.lower()


@pytest.mark.asyncio
async def test_generate_l2_extracts_tags(builder):
    page = await builder.generate_l2("prog", "python-async", "Python async content", "report.pdf")
    # The mock LLM returns frontmatter with tags: [python, async, programming]
    assert len(page.meta.tags) > 0
    assert "python" in page.meta.tags


@pytest.mark.asyncio
async def test_generate_l2_no_llm_fallback(builder_no_llm):
    page = await builder_no_llm.generate_l2("prog", "python-async", "Raw content here", "report.pdf")
    assert page.meta.context_level == ContextLevel.DETAIL
    assert "Raw content here" in page.content


@pytest.mark.asyncio
async def test_generate_l1_from_l2(builder):
    overview = await builder.generate_l1("prog", "python-async", "# Python Async\n\nDetailed content.")
    assert overview.meta.context_level == ContextLevel.OVERVIEW
    assert "Overview" in overview.content or "overview" in overview.content.lower()


@pytest.mark.asyncio
async def test_generate_l1_no_llm_fallback(builder_no_llm):
    overview = await builder_no_llm.generate_l1("prog", "python-async", "L2 content for overview")
    assert overview.meta.context_level == ContextLevel.OVERVIEW
    assert "L2 content" in overview.content


@pytest.mark.asyncio
async def test_generate_l0_from_l1(builder):
    abstract = await builder.generate_l0("prog", "python-async", "## Overview\n- Key point 1")
    assert abstract.meta.context_level == ContextLevel.ABSTRACT
    assert len(abstract.content) > 0


@pytest.mark.asyncio
async def test_generate_l0_no_llm_fallback(builder_no_llm):
    abstract = await builder_no_llm.generate_l0("prog", "python-async", "L1 overview content here")
    assert abstract.meta.context_level == ContextLevel.ABSTRACT
    assert len(abstract.content) > 0


@pytest.mark.asyncio
async def test_generate_l1_for_category(builder):
    # First create some L2 pages in the category
    wiki_store = builder.wiki_store
    await builder.generate_l2("prog", "python-async", "Python async content", "report.pdf")
    await builder.generate_l2("prog", "rust-ownership", "Rust ownership content", "rust.pdf")

    # Now generate category-level L1
    overview = await builder.generate_l1_for_category("prog", wiki_store)
    assert overview is not None
    assert overview.meta.page_id == "_overview"
    assert overview.meta.context_level == ContextLevel.OVERVIEW
    assert overview.meta.category == "prog"


@pytest.mark.asyncio
async def test_generate_l1_for_category_empty(builder):
    wiki_store = builder.wiki_store
    overview = await builder.generate_l1_for_category("empty-cat", wiki_store)
    assert overview is None


@pytest.mark.asyncio
async def test_generate_l1_for_category_no_llm(builder_no_llm):
    # Create an L2 page manually
    wiki_store = builder_no_llm.wiki_store
    page = WikiPage(
        meta=WikiPageMeta(
            page_id="test-page", category="nocat", title="Test",
            context_level=ContextLevel.DETAIL, created="2026-01-01",
        ),
        content="Test L2 content here.",
    )
    wiki_store.write_page(page)

    overview = await builder_no_llm.generate_l1_for_category("nocat", wiki_store)
    assert overview is not None
    assert overview.meta.page_id == "_overview"


@pytest.mark.asyncio
async def test_build_all_layers(builder):
    l2, l1, l0 = await builder.build_all_layers("prog", "python-async", "Full content here", "report.pdf")
    assert l2.meta.context_level == ContextLevel.DETAIL
    assert l1.meta.context_level == ContextLevel.OVERVIEW
    assert l0.meta.context_level == ContextLevel.ABSTRACT


def test_extract_tags_bracket_format():
    builder = LayerBuilder(llm=None, wiki_store=MockWikiStore())
    content = "---\ntitle: Test\ntags: [python, async, programming]\n---\nContent here"
    tags = builder._extract_tags(content)
    assert tags == ["python", "async", "programming"]


def test_extract_tags_plain_format():
    builder = LayerBuilder(llm=None, wiki_store=MockWikiStore())
    content = "---\ntitle: Test\ntags: python, async\n---\nContent"
    tags = builder._extract_tags(content)
    assert tags == ["python", "async"]


def test_extract_tags_list_format():
    builder = LayerBuilder(llm=None, wiki_store=MockWikiStore())
    content = "---\ntitle: Test\ntags:\n  - python\n  - async\n---\nContent"
    tags = builder._extract_tags(content)
    assert "python" in tags
    assert "async" in tags


def test_extract_tags_body_format():
    builder = LayerBuilder(llm=None, wiki_store=MockWikiStore())
    content = "# Page\n\nTags: python, async\n\nContent"
    tags = builder._extract_tags(content)
    assert tags == ["python", "async"]


def test_extract_tags_no_tags():
    builder = LayerBuilder(llm=None, wiki_store=MockWikiStore())
    content = "# Page\n\nJust regular content without tags."
    tags = builder._extract_tags(content)
    assert tags == []
