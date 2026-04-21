import pytest
from unittest.mock import AsyncMock, MagicMock, call

from app.agent.llm_provider import LLMProvider, AgentResponse, LLMMessage
from app.compiler.answer_filing import AnswerFiler
from app.models.wiki import WikiPage, ContextLevel


class MockLLM(LLMProvider):
    """Mock LLM that returns a predetermined response."""

    def __init__(self, response: AgentResponse):
        self._response = response
        self.calls: list[list[LLMMessage]] = []

    async def stream(self, messages, tools=None, **kwargs):
        yield self._response.content

    async def complete(self, messages, tools=None, **kwargs):
        self.calls.append(messages)
        return self._response


class MockWikiStore:
    """Mock WikiStore that records write_page calls."""

    def __init__(self):
        self.written_pages: list[WikiPage] = []

    def write_page(self, page: WikiPage) -> str:
        self.written_pages.append(page)
        return f"topics/{page.meta.category}/{page.meta.page_id}"


class MockLogStore:
    """Mock LogStore that records append calls."""

    def __init__(self):
        self.entries: list[tuple[str, str]] = []

    def append(self, operation: str, title: str, detail: str = "") -> None:
        self.entries.append((operation, title, detail))


# ---- should_file tests ----


@pytest.mark.asyncio
async def test_should_file_with_llm_yes():
    """Mock LLM returns 'yes' -> should_file returns True."""
    llm = MockLLM(AgentResponse(content="yes", tool_calls=[], finish_reason="stop"))
    filer = AnswerFiler(llm=llm)

    result = await filer.should_file("What is Python?", "Python is a versatile language...")
    assert result is True


@pytest.mark.asyncio
async def test_should_file_with_llm_no():
    """Mock LLM returns 'no' -> should_file returns False."""
    llm = MockLLM(AgentResponse(content="no", tool_calls=[], finish_reason="stop"))
    filer = AnswerFiler(llm=llm)

    result = await filer.should_file("What is 2+2?", "4")
    assert result is False


@pytest.mark.asyncio
async def test_should_file_without_llm():
    """Without LLM, returns True for long answers, False for short ones."""
    filer = AnswerFiler(llm=None)

    # Long answer (>200 chars) -> True
    long_answer = "x" * 250
    assert await filer.should_file("Q", long_answer) is True

    # Short answer (<=200 chars) -> False
    short_answer = "short answer"
    assert await filer.should_file("Q", short_answer) is False


# ---- file_answer tests ----


@pytest.mark.asyncio
async def test_file_answer_creates_page():
    """Mock wiki_store: verify write_page called with correct page data."""
    llm = MockLLM(AgentResponse(content="yes", tool_calls=[], finish_reason="stop"))
    wiki_store = MockWikiStore()
    log_store = MockLogStore()
    filer = AnswerFiler(llm=llm, wiki_store=wiki_store, log_store=log_store)

    page_id = await filer.file_answer("tech", "What is async programming?", "Async programming is a paradigm...")

    assert page_id is not None
    # Should have written at least one page (DETAIL level)
    assert len(wiki_store.written_pages) >= 1
    detail_page = wiki_store.written_pages[0]
    assert detail_page.meta.category == "tech"
    assert detail_page.meta.context_level == ContextLevel.DETAIL
    assert "async programming" in detail_page.meta.title.lower()
    # Log should have an entry
    assert len(log_store.entries) == 1
    assert log_store.entries[0][0] == "answer-filed"


@pytest.mark.asyncio
async def test_file_answer_creates_abstract_with_llm():
    """With LLM, file_answer also generates an L0 abstract page."""
    # First call: should_file returns "yes"
    # Second call: L0 abstract generation
    llm_responses = [
        AgentResponse(content="yes", tool_calls=[], finish_reason="stop"),
        AgentResponse(content="A brief overview of async programming.", tool_calls=[], finish_reason="stop"),
    ]
    call_count = 0

    class MultiMockLLM(LLMProvider):
        async def stream(self, messages, tools=None, **kwargs):
            yield ""

        async def complete(self, messages, tools=None, **kwargs):
            nonlocal call_count
            resp = llm_responses[min(call_count, len(llm_responses) - 1)]
            call_count += 1
            return resp

    llm = MultiMockLLM()
    wiki_store = MockWikiStore()
    filer = AnswerFiler(llm=llm, wiki_store=wiki_store)

    await filer.file_answer("tech", "What is async?", "Async is...")

    # Should have 2 pages: DETAIL + ABSTRACT
    assert len(wiki_store.written_pages) == 2
    levels = [p.meta.context_level for p in wiki_store.written_pages]
    assert ContextLevel.DETAIL in levels
    assert ContextLevel.ABSTRACT in levels


@pytest.mark.asyncio
async def test_file_answer_skips_not_valuable():
    """Mock LLM returns 'no' for should_file -> no page created."""
    llm = MockLLM(AgentResponse(content="no", tool_calls=[], finish_reason="stop"))
    wiki_store = MockWikiStore()
    filer = AnswerFiler(llm=llm, wiki_store=wiki_store)

    page_id = await filer.file_answer("tech", "What is 2+2?", "4")
    assert page_id is None
    assert len(wiki_store.written_pages) == 0


@pytest.mark.asyncio
async def test_file_answer_without_wiki_store():
    """Without wiki_store, file_answer returns None."""
    filer = AnswerFiler(wiki_store=None)
    result = await filer.file_answer("tech", "What is X?", "A long answer " * 20)
    assert result is None
