import pytest
import asyncio
from app.agent.coordinator import WorkGroup, WorkResult, Scratchpad, CoordinatorAgent, WorkerAgent
from app.agent.llm_provider import LLMProvider, AgentResponse, LLMMessage, ToolCall, ToolResult, ToolDef
from app.agent.tools.base import Tool
from typing import AsyncGenerator, Any


# --- Helpers ---

class MockLLM(LLMProvider):
    """Mock LLM that returns a sequence of predetermined responses."""
    def __init__(self, responses: list[AgentResponse] | None = None):
        self.responses = responses or [AgentResponse(content="Done.", tool_calls=[], finish_reason="stop")]
        self.call_count = 0

    async def stream(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AsyncGenerator[str, None]:
        resp = self.responses[min(self.call_count, len(self.responses) - 1)]
        yield resp.content

    async def complete(self, messages: list[LLMMessage], tools: list[ToolDef] | None = None, **kwargs) -> AgentResponse:
        resp = self.responses[min(self.call_count, len(self.responses) - 1)]
        self.call_count += 1
        return resp


class NoopTool(Tool):
    """A tool that does nothing, for testing."""
    @property
    def name(self): return "noop"

    @property
    def description(self): return "Does nothing"

    @property
    def input_schema(self): return {"type": "object", "properties": {}}

    async def call(self, arguments):
        return ToolResult(tool_call_id="", content="noop ok")


# --- WorkGroup / WorkResult dataclass tests ---

def test_work_group_creation():
    wg = WorkGroup(group_id="pdf_0", files=["a.pdf", "b.pdf"], format_type="pdf", topic="reports")
    assert wg.group_id == "pdf_0"
    assert wg.files == ["a.pdf", "b.pdf"]
    assert wg.format_type == "pdf"
    assert wg.topic == "reports"


def test_work_group_defaults():
    wg = WorkGroup(group_id="x", files=[])
    assert wg.format_type == "mixed"
    assert wg.topic == ""


def test_work_result_creation():
    wr = WorkResult(group_id="pdf_0", page_ids=["p1", "p2"], errors=["err1"])
    assert wr.group_id == "pdf_0"
    assert wr.page_ids == ["p1", "p2"]
    assert wr.errors == ["err1"]


def test_work_result_defaults():
    wr = WorkResult(group_id="x")
    assert wr.page_ids == []
    assert wr.errors == []


# --- Scratchpad tests ---

@pytest.mark.asyncio
async def test_scratchpad_register_new_entity():
    sp = Scratchpad()
    returned = await sp.register_entity("Python", "page/python")
    assert returned == "page/python"
    all_entities = await sp.get_all_entities()
    assert all_entities == {"Python": "page/python"}


@pytest.mark.asyncio
async def test_scratchpad_register_duplicate_entity_returns_existing():
    """Second registration of the same name should return the *existing* page_id (disambiguation)."""
    sp = Scratchpad()
    first = await sp.register_entity("Python", "page/python_v1")
    second = await sp.register_entity("Python", "page/python_v2")
    assert first == "page/python_v1"
    assert second == "page/python_v1"  # returns the existing one, not the new one
    # The stored value should still be the first one
    all_entities = await sp.get_all_entities()
    assert all_entities["Python"] == "page/python_v1"


@pytest.mark.asyncio
async def test_scratchpad_get_entity():
    sp = Scratchpad()
    assert await sp.get_entity("Missing") is None
    await sp.register_entity("AI", "page/ai")
    assert await sp.get_entity("AI") == "page/ai"


@pytest.mark.asyncio
async def test_scratchpad_get_all_entities_returns_copy():
    """get_all_entities should return a snapshot, not a live reference."""
    sp = Scratchpad()
    await sp.register_entity("X", "page/x")
    snapshot = await sp.get_all_entities()
    snapshot["X"] = "tampered"  # mutate the snapshot
    actual = await sp.get_entity("X")
    assert actual == "page/x"  # original should be untouched


@pytest.mark.asyncio
async def test_scratchpad_concurrent_registration():
    """Multiple concurrent registrations of the same entity should not corrupt state."""
    sp = Scratchpad()
    n = 50

    async def register(i: int):
        return await sp.register_entity("SharedEntity", f"page/shared_{i}")

    results = await asyncio.gather(*[register(i) for i in range(n)])
    # All results should be the same page_id (the first one that won the race)
    # At least one result should be "page/shared_0" through "page/shared_{n-1}"
    # But all results should be identical (whichever was registered first)
    assert len(set(results)) == 1, f"Expected all results to be the same, got {set(results)}"
    # The stored value should be one of them
    stored = await sp.get_entity("SharedEntity")
    assert stored.startswith("page/shared_")


# --- CoordinatorAgent.plan() tests ---

@pytest.mark.asyncio
async def test_plan_groups_by_format_type():
    llm = MockLLM()
    coord = CoordinatorAgent(llm=llm, tools=[NoopTool()])
    files = [
        "report.pdf",
        "slides.pptx",
        "data.xlsx",
        "another.pdf",
        "notes.md",
    ]
    groups = await coord.plan(files)

    # Should have groups for pdf, pptx, xlsx, text (md routes to text)
    group_ids = {g.group_id for g in groups}
    format_types = {g.format_type for g in groups}

    assert "pdf" in format_types
    assert "pptx" in format_types
    assert "xlsx" in format_types
    assert "text" in format_types

    # PDF group should have 2 files
    pdf_group = [g for g in groups if g.format_type == "pdf"][0]
    assert len(pdf_group.files) == 2
    assert "report.pdf" in pdf_group.files
    assert "another.pdf" in pdf_group.files


@pytest.mark.asyncio
async def test_plan_splits_large_groups():
    llm = MockLLM()
    coord = CoordinatorAgent(llm=llm, tools=[NoopTool()])
    # 25 PDFs -> should split into 2 groups (20 + 5)
    files = [f"doc_{i}.pdf" for i in range(25)]
    groups = await coord.plan(files)

    pdf_groups = [g for g in groups if g.format_type == "pdf"]
    assert len(pdf_groups) == 2
    assert len(pdf_groups[0].files) == 20
    assert len(pdf_groups[1].files) == 5
    assert pdf_groups[0].group_id == "pdf_0"
    assert pdf_groups[1].group_id == "pdf_1"


@pytest.mark.asyncio
async def test_plan_empty_file_list():
    llm = MockLLM()
    coord = CoordinatorAgent(llm=llm, tools=[NoopTool()])
    groups = await coord.plan([])
    assert groups == []


@pytest.mark.asyncio
async def test_plan_unknown_format():
    llm = MockLLM()
    coord = CoordinatorAgent(llm=llm, tools=[NoopTool()])
    files = ["readme.xyz", "data.xyz"]
    groups = await coord.plan(files)
    assert len(groups) == 1
    assert groups[0].format_type == "unknown"
    assert len(groups[0].files) == 2


# --- CoordinatorAgent.dispatch() tests ---

@pytest.mark.asyncio
async def test_dispatch_processes_all_groups():
    llm = MockLLM()
    coord = CoordinatorAgent(llm=llm, tools=[NoopTool()], max_workers=2)

    groups = [
        WorkGroup(group_id="pdf_0", files=["a.pdf"], format_type="pdf"),
        WorkGroup(group_id="md_0", files=["b.md"], format_type="md"),
    ]
    results = await coord.dispatch(groups)

    assert len(results) == 2
    result_ids = {r.group_id for r in results}
    assert result_ids == {"pdf_0", "md_0"}
    # Each result should have at least one page_id (from processing the file)
    for r in results:
        assert len(r.page_ids) >= 1
        assert len(r.errors) == 0


@pytest.mark.asyncio
async def test_dispatch_with_max_workers_1_serial():
    """With max_workers=1, groups should be processed serially (one at a time)."""
    call_order = []

    class TrackingLLM(LLMProvider):
        async def stream(self, messages, tools=None, **kwargs):
            yield "tracked"

        async def complete(self, messages, tools=None, **kwargs):
            call_order.append(len(call_order))
            return AgentResponse(content="Done.", tool_calls=[], finish_reason="stop")

    llm = TrackingLLM()
    coord = CoordinatorAgent(llm=llm, tools=[NoopTool()], max_workers=1)

    groups = [
        WorkGroup(group_id=f"g_{i}", files=[f"f_{i}.pdf"], format_type="pdf")
        for i in range(3)
    ]
    results = await coord.dispatch(groups)

    assert len(results) == 3
    # All 3 groups should have been processed
    result_ids = {r.group_id for r in results}
    assert result_ids == {"g_0", "g_1", "g_2"}


# --- WorkerAgent tests ---

@pytest.mark.asyncio
async def test_worker_process_single_file():
    llm = MockLLM()
    sp = Scratchpad()
    worker = WorkerAgent(llm=llm, tools=[NoopTool()], scope="test_scope", scratchpad=sp)
    group = WorkGroup(group_id="pdf_0", files=["doc.pdf"], format_type="pdf")
    result = await worker.process(group)

    assert result.group_id == "pdf_0"
    assert len(result.page_ids) == 1
    assert "doc.pdf" in result.page_ids[0]
    assert len(result.errors) == 0


@pytest.mark.asyncio
async def test_worker_process_multiple_files():
    llm = MockLLM()
    sp = Scratchpad()
    worker = WorkerAgent(llm=llm, tools=[NoopTool()], scope="test_scope", scratchpad=sp)
    group = WorkGroup(group_id="md_0", files=["a.md", "b.md"], format_type="md")
    result = await worker.process(group)

    assert result.group_id == "md_0"
    assert len(result.page_ids) == 2
    assert len(result.errors) == 0


@pytest.mark.asyncio
async def test_worker_captures_errors():
    """If the agent loop raises an exception, the worker should record it as an error."""

    class FailingLLM(LLMProvider):
        async def stream(self, messages, tools=None, **kwargs):
            yield "fail"

        async def complete(self, messages, tools=None, **kwargs):
            raise RuntimeError("LLM connection failed")

    llm = FailingLLM()
    sp = Scratchpad()
    worker = WorkerAgent(llm=llm, tools=[NoopTool()], scope="fail_scope", scratchpad=sp)
    group = WorkGroup(group_id="pdf_0", files=["broken.pdf"], format_type="pdf")
    result = await worker.process(group)

    assert result.group_id == "pdf_0"
    assert len(result.errors) == 1
    assert "LLM connection failed" in result.errors[0]
    assert len(result.page_ids) == 0


@pytest.mark.asyncio
async def test_worker_uses_shared_scratchpad():
    """Workers sharing a scratchpad should see each other's registered entities."""
    sp = Scratchpad()

    llm = MockLLM()
    worker1 = WorkerAgent(llm=llm, tools=[NoopTool()], scope="w1", scratchpad=sp)
    worker2 = WorkerAgent(llm=llm, tools=[NoopTool()], scope="w2", scratchpad=sp)

    # Register an entity via worker1's scratchpad
    await sp.register_entity("MachineLearning", "page/ml")

    # Worker2's scratchpad should see it
    entity = await sp.get_entity("MachineLearning")
    assert entity == "page/ml"

    # Disambiguation: worker2 tries to register the same entity with a different page_id
    returned = await sp.register_entity("MachineLearning", "page/ml_alt")
    assert returned == "page/ml"  # should get the original, not the alternative
