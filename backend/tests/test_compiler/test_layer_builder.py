import pytest
from app.compiler.layer_builder import LayerBuilder
from app.models.wiki import WikiPage, WikiPageMeta, ContextLevel

class MockLLM:
    async def generate(self, prompt: str, max_tokens: int = 2000) -> str:
        if "abstract" in prompt.lower() or "L0" in prompt:
            return "A concise one-sentence summary. Tags: python, async"
        return "## Overview\n- Key point 1\n- Key point 2\n- Related: [[topic]]"

class MockWikiStore:
    def __init__(self):
        self.written = []

    def write_page(self, page):
        self.written.append(page)
        return f"wiki/topics/{page.meta.category}/{page.meta.page_id}/"

    def read_page(self, category, page_id, level):
        return "# Existing content" if level == ContextLevel.DETAIL else None

@pytest.fixture
def builder():
    return LayerBuilder(llm=MockLLM(), wiki_store=MockWikiStore())

@pytest.mark.asyncio
async def test_generate_l2(builder):
    page = await builder.generate_l2("prog", "python-async", "# Python Async\n\nDetailed content.", "report.pdf")
    assert page.meta.context_level == ContextLevel.DETAIL
    assert page.meta.page_id == "python-async"

@pytest.mark.asyncio
async def test_generate_l1_from_l2(builder):
    overview = await builder.generate_l1("prog", "python-async", "# Python Async\n\nDetailed content.")
    assert overview.meta.context_level == ContextLevel.OVERVIEW
    assert "Overview" in overview.content

@pytest.mark.asyncio
async def test_generate_l0_from_l1(builder):
    abstract = await builder.generate_l0("prog", "python-async", "## Overview\n- Key point 1")
    assert abstract.meta.context_level == ContextLevel.ABSTRACT
    assert len(abstract.content) < 300
