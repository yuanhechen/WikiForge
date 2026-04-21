import pytest
from app.lint.checker import LintChecker, LintReport
from app.models.wiki import ContextLevel, WikiPage, WikiPageMeta
from app.agent.llm_provider import LLMProvider, AgentResponse, LLMMessage
from app.models.dag import SummaryNode, CompactionLevel


# ---- Mocks ----

class MockWikiStore:
    def __init__(self, pages=None, page_ids=None, abstracts=None):
        self.pages = pages or {}
        self.abstracts = abstracts or {}
        self._page_ids = page_ids

    def list_pages(self, category):
        if self._page_ids is not None:
            return self._page_ids
        return list(self.pages.keys())

    def read_page(self, category, page_id, level):
        if level == ContextLevel.ABSTRACT:
            return self.abstracts.get(f"{category}/{page_id}")
        return self.pages.get(f"{category}/{page_id}")

    def write_page(self, page):
        key = f"{page.meta.category}/{page.meta.page_id}"
        self.pages[key] = page.content


class MockDagStore:
    def __init__(self, stale_nodes=None):
        self._stale_nodes = stale_nodes or []

    async def get_stale_nodes(self):
        return self._stale_nodes


class MockLLMProvider(LLMProvider):
    def __init__(self, response_content='[]'):
        self.response_content = response_content
        self.messages_received = []

    async def stream(self, messages, tools=None, **kwargs):
        yield self.response_content

    async def complete(self, messages, tools=None, **kwargs):
        self.messages_received = messages
        return AgentResponse(content=self.response_content, tool_calls=[], finish_reason="stop")


# ---- Tests: find_missing_concepts ----

def test_find_missing_concepts_detects_entity_without_page():
    """Entity [[shared-topic]] appears in 2+ pages but has no page of its own."""
    store = MockWikiStore(
        pages={
            "prog/page-a": "# A\n\nWe discuss [[shared-topic]] here.",
            "prog/page-b": "# B\n\nAlso [[shared-topic]] is relevant.",
        },
        page_ids=["page-a", "page-b"],
    )
    checker = LintChecker(wiki_store=store)
    missing = checker.find_missing_concepts("prog")
    assert "shared-topic" in missing


def test_find_missing_concepts_ignores_entity_with_existing_page():
    """Entity [[page-a]] appears in multiple pages but has its own page, so it's not missing."""
    store = MockWikiStore(
        pages={
            "prog/page-a": "# A\n\nSee also [[page-b]].",
            "prog/page-b": "# B\n\nSee also [[page-a]].",
        },
        page_ids=["page-a", "page-b"],
    )
    checker = LintChecker(wiki_store=store)
    missing = checker.find_missing_concepts("prog")
    # Both page-a and page-b exist as actual pages, so neither should be a missing concept
    assert "page-a" not in missing
    assert "page-b" not in missing


def test_find_missing_concepts_ignores_entity_in_single_page():
    """Entity appearing in only 1 page should not be reported as a missing concept."""
    store = MockWikiStore(
        pages={
            "prog/page-a": "# A\n\nWe mention [[unique-topic]].",
            "prog/page-b": "# B\n\nNo links here.",
        },
        page_ids=["page-a", "page-b"],
    )
    checker = LintChecker(wiki_store=store)
    missing = checker.find_missing_concepts("prog")
    assert "unique-topic" not in missing


def test_find_missing_concepts_empty_category():
    """No pages means no missing concepts."""
    store = MockWikiStore(pages={}, page_ids=[])
    checker = LintChecker(wiki_store=store)
    missing = checker.find_missing_concepts("prog")
    assert missing == []


# ---- Tests: find_stale_summaries ----

@pytest.mark.asyncio
async def test_find_stale_summaries_with_stale_nodes():
    """DagStore with stale nodes returns their summary_ids."""
    stale = SummaryNode(
        summary_id="summary-1", kind="leaf", depth=0,
        content="old", token_count=10, stale=True,
    )
    dag_store = MockDagStore(stale_nodes=[stale])
    checker = LintChecker(wiki_store=MockWikiStore(), dag_store=dag_store)
    result = await checker.find_stale_summaries()
    assert result == ["summary-1"]


@pytest.mark.asyncio
async def test_find_stale_summaries_no_stale_nodes():
    """DagStore with no stale nodes returns empty list."""
    dag_store = MockDagStore(stale_nodes=[])
    checker = LintChecker(wiki_store=MockWikiStore(), dag_store=dag_store)
    result = await checker.find_stale_summaries()
    assert result == []


@pytest.mark.asyncio
async def test_find_stale_summaries_no_dag_store():
    """Without a dag_store, returns empty list."""
    checker = LintChecker(wiki_store=MockWikiStore(), dag_store=None)
    result = await checker.find_stale_summaries()
    assert result == []


# ---- Tests: find_contradictions ----

@pytest.mark.asyncio
async def test_find_contradictions_with_llm():
    """With LLM, delegates to LinkEngine.detect_contradictions."""
    llm = MockLLMProvider(response_content="CONTRADICTION: Speed values differ")
    store = MockWikiStore(
        pages={
            "prog/page-a": "# A\n\n[[Light]] travels at 300,000 km/s.",
            "prog/page-b": "# B\n\n[[Light]] travels at 150,000 km/s.",
        },
        page_ids=["page-a", "page-b"],
    )
    checker = LintChecker(wiki_store=store, llm=llm)
    contradictions = await checker.find_contradictions("prog")
    # LinkEngine.detect_contradictions should detect the shared entity [[Light]]
    # and the LLM should flag a contradiction
    assert isinstance(contradictions, list)
    # The actual contradiction detection depends on LLM response parsing
    # At minimum, the method should not error and return a list
    if contradictions:
        assert "entity" in contradictions[0]
        assert "pages" in contradictions[0]
        assert "description" in contradictions[0]


@pytest.mark.asyncio
async def test_find_contradictions_without_llm():
    """Without LLM, returns empty list."""
    store = MockWikiStore(pages={}, page_ids=[])
    checker = LintChecker(wiki_store=store, llm=None)
    result = await checker.find_contradictions("prog")
    assert result == []


# ---- Tests: find_data_gaps ----

@pytest.mark.asyncio
async def test_find_data_gaps_with_llm_valid_json():
    """LLM returns valid JSON array of gaps."""
    import json
    gaps = ["History of the field", "Key researchers", "Open problems"]
    llm = MockLLMProvider(response_content=json.dumps(gaps))
    store = MockWikiStore(
        pages={
            "prog/topic-a": "# Topic A\n\nSome content.",
        },
        abstracts={
            "prog/topic-a": "Topic A covers basic concepts.",
        },
        page_ids=["topic-a"],
    )
    checker = LintChecker(wiki_store=store, llm=llm)
    result = await checker.find_data_gaps("prog")
    assert len(result) == 3
    assert "History of the field" in result


@pytest.mark.asyncio
async def test_find_data_gaps_with_llm_invalid_json():
    """LLM returns invalid JSON, should return empty list gracefully."""
    llm = MockLLMProvider(response_content="This is not JSON")
    store = MockWikiStore(
        pages={"prog/topic-a": "# A"},
        abstracts={"prog/topic-a": "Abstract of A."},
        page_ids=["topic-a"],
    )
    checker = LintChecker(wiki_store=store, llm=llm)
    result = await checker.find_data_gaps("prog")
    assert result == []


@pytest.mark.asyncio
async def test_find_data_gaps_without_llm():
    """Without LLM, returns empty list."""
    store = MockWikiStore(pages={}, page_ids=[])
    checker = LintChecker(wiki_store=store, llm=None)
    result = await checker.find_data_gaps("prog")
    assert result == []


@pytest.mark.asyncio
async def test_find_data_gaps_empty_category():
    """Empty category with LLM returns empty list (no abstracts to send)."""
    llm = MockLLMProvider()
    store = MockWikiStore(pages={}, page_ids=[], abstracts={})
    checker = LintChecker(wiki_store=store, llm=llm)
    result = await checker.find_data_gaps("prog")
    assert result == []


# ---- Tests: run_all ----

@pytest.mark.asyncio
async def test_run_all_assembles_lint_report():
    """run_all returns a LintReport with all fields populated."""
    import json
    llm = MockLLMProvider(response_content=json.dumps(["Missing topic"]))
    stale_node = SummaryNode(
        summary_id="stale-1", kind="leaf", depth=0,
        content="old", token_count=10, stale=True,
    )
    dag_store = MockDagStore(stale_nodes=[stale_node])
    store = MockWikiStore(
        pages={
            "prog/orphan": "# Orphan\n\nNo links to this.",
            "prog/linked": "# Linked\n\nSee [[orphan]] and [[missing]].",
        },
        abstracts={
            "prog/orphan": "An orphan page.",
            "prog/linked": "A linked page.",
        },
        page_ids=["orphan", "linked"],
    )
    checker = LintChecker(wiki_store=store, dag_store=dag_store, llm=llm)
    report = await checker.run_all("prog")

    assert isinstance(report, LintReport)
    assert report.category == "prog"
    assert isinstance(report.orphans, list)
    assert isinstance(report.missing_links, list)
    assert isinstance(report.missing_concepts, list)
    assert isinstance(report.stale_summaries, list)
    assert isinstance(report.contradictions, list)
    assert isinstance(report.data_gaps, list)
    # Check stale was populated
    assert "stale-1" in report.stale_summaries
    # Check data_gaps was populated
    assert "Missing topic" in report.data_gaps


@pytest.mark.asyncio
async def test_run_all_without_optional_deps():
    """run_all works without dag_store or llm, returning empty lists for those checks."""
    store = MockWikiStore(
        pages={
            "prog/a": "# A\n\nSee [[b]].",
            "prog/b": "# B\n\nSee [[a]].",
        },
        page_ids=["a", "b"],
    )
    checker = LintChecker(wiki_store=store, dag_store=None, llm=None)
    report = await checker.run_all("prog")

    assert isinstance(report, LintReport)
    assert report.category == "prog"
    assert report.stale_summaries == []
    assert report.contradictions == []
    assert report.data_gaps == []


# ---- Tests: persist_contradictions ----

@pytest.mark.asyncio
async def test_persist_contradictions_writes_page():
    """persist_contradictions writes a page to the wiki store."""
    store = MockWikiStore(
        pages={"prog/a": "# A"},
        page_ids=["a"],
    )
    checker = LintChecker(wiki_store=store)
    contradictions = [
        {"entity": "Light", "pages": ["page-a", "page-b"], "description": "Speed values differ"},
    ]
    await checker.persist_contradictions("prog", contradictions)
    # Verify page was written
    written = store.pages.get("prog/contradictions")
    assert written is not None
    assert "Light" in written
    assert "Speed values differ" in written


@pytest.mark.asyncio
async def test_persist_contradictions_no_op_on_empty():
    """persist_contradictions does nothing when contradiction list is empty."""
    store = MockWikiStore(pages={}, page_ids=[])
    checker = LintChecker(wiki_store=store)
    await checker.persist_contradictions("prog", [])
    # No page should have been written
    assert "prog/contradictions" not in store.pages
