import pytest
from app.compiler.dag_compressor import DagCompressor
from app.models.dag import SummaryNode, SummaryEdge, CompactionLevel
from app.agent.llm_provider import AgentResponse


class MockLLM:
    async def complete(self, messages, **kwargs):
        return AgentResponse(
            content="Compressed summary of content.",
            tool_calls=[], finish_reason="stop",
        )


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


@pytest.fixture
def compressor():
    return DagCompressor(llm=MockLLM(), dag_store=MockDagStore())


@pytest.fixture
def compressor_no_llm():
    return DagCompressor(llm=None, dag_store=MockDagStore())


@pytest.mark.asyncio
async def test_create_leaf_summary(compressor):
    node = await compressor.create_leaf_summary("sum-001", ["page-001", "page-002"], "Full content of pages...")
    assert node.kind == "leaf"
    assert node.depth == 0


@pytest.mark.asyncio
async def test_create_condensed_summary(compressor):
    await compressor.create_leaf_summary("sum-001", ["page-001"], "Content A")
    await compressor.create_leaf_summary("sum-002", ["page-002"], "Content B")
    condensed = await compressor.create_condensed_summary("sum-010", ["sum-001", "sum-002"])
    assert condensed.kind == "condensed"
    assert condensed.depth == 1


@pytest.mark.asyncio
async def test_propagate_staleness_recursive(compressor):
    # Create a 3-level DAG: leaf -> mid -> root
    await compressor.create_leaf_summary("leaf-1", ["src-1"], "Leaf content 1")
    # Create mid and root manually
    mid = SummaryNode(
        summary_id="mid-1", kind="condensed", depth=1,
        content="Mid summary", token_count=50,
        compaction_level=CompactionLevel.NORMAL,
    )
    root = SummaryNode(
        summary_id="root-1", kind="condensed", depth=2,
        content="Root summary", token_count=30,
        compaction_level=CompactionLevel.NORMAL,
    )
    await compressor.dag_store.create_node(mid)
    await compressor.dag_store.create_node(root)
    await compressor.dag_store.create_edge(SummaryEdge(parent_id="mid-1", child_id="leaf-1"))
    await compressor.dag_store.create_edge(SummaryEdge(parent_id="root-1", child_id="mid-1"))

    # Propagate staleness from leaf
    count = await compressor.propagate_staleness("leaf-1")
    assert count == 3  # leaf-1, mid-1, root-1

    # Verify all three are stale
    leaf = await compressor.dag_store.get_node("leaf-1")
    mid_node = await compressor.dag_store.get_node("mid-1")
    root_node = await compressor.dag_store.get_node("root-1")
    assert leaf.stale is True
    assert mid_node.stale is True
    assert root_node.stale is True


@pytest.mark.asyncio
async def test_propagate_staleness_single_level(compressor):
    # Create a 2-level DAG: leaf -> parent
    await compressor.create_leaf_summary("leaf-a", ["src-a"], "Content A")
    parent = SummaryNode(
        summary_id="parent-a", kind="condensed", depth=1,
        content="Parent summary", token_count=50,
        compaction_level=CompactionLevel.NORMAL,
    )
    await compressor.dag_store.create_node(parent)
    await compressor.dag_store.create_edge(SummaryEdge(parent_id="parent-a", child_id="leaf-a"))

    count = await compressor.propagate_staleness("leaf-a")
    assert count == 2  # leaf-a + parent-a

    leaf = await compressor.dag_store.get_node("leaf-a")
    parent_node = await compressor.dag_store.get_node("parent-a")
    assert leaf.stale is True
    assert parent_node.stale is True


@pytest.mark.asyncio
async def test_propagate_staleness_no_parents(compressor):
    # Leaf with no parents
    await compressor.create_leaf_summary("orphan-leaf", ["src-1"], "Orphan content")
    count = await compressor.propagate_staleness("orphan-leaf")
    assert count == 1  # Only the leaf itself

    leaf = await compressor.dag_store.get_node("orphan-leaf")
    assert leaf.stale is True


@pytest.mark.asyncio
async def test_recompress_stale_condensed(compressor):
    # Create a DAG with children
    await compressor.create_leaf_summary("child-1", ["src-1"], "Child content 1")
    await compressor.create_leaf_summary("child-2", ["src-2"], "Child content 2")

    # Create a condensed parent
    await compressor.create_condensed_summary("parent-1", ["child-1", "child-2"])

    # Mark the parent as stale
    await compressor.dag_store.mark_stale("parent-1")

    # Verify it's stale
    parent_before = await compressor.dag_store.get_node("parent-1")
    assert parent_before.stale is True

    # Recompress
    count = await compressor.recompress_stale()
    assert count == 1

    # Verify it's no longer stale and content is updated
    parent_after = await compressor.dag_store.get_node("parent-1")
    assert parent_after.stale is False
    assert "Compressed" in parent_after.content


@pytest.mark.asyncio
async def test_recompress_stale_leaf(compressor):
    # Create a stale leaf
    await compressor.create_leaf_summary("leaf-stale", ["src-1"], "Leaf content")
    await compressor.dag_store.mark_stale("leaf-stale")

    count = await compressor.recompress_stale()
    assert count == 1

    # Leaf should be marked as no longer stale
    leaf = await compressor.dag_store.get_node("leaf-stale")
    assert leaf.stale is False


@pytest.mark.asyncio
async def test_recompress_stale_no_stale_nodes(compressor):
    count = await compressor.recompress_stale()
    assert count == 0


@pytest.mark.asyncio
async def test_create_leaf_summary_no_llm(compressor_no_llm):
    # Without LLM, should use fallback compression
    node = await compressor_no_llm.create_leaf_summary("sum-fb", ["src-1"], "X" * 5000)
    assert node.kind == "leaf"
    assert "[Truncated for context management]" in node.content
