import pytest
import pytest_asyncio
from app.storage.dag_store import DagStore
from app.models.dag import SummaryNode, SummaryEdge, CompactionLevel

@pytest_asyncio.fixture
async def dag_store(tmp_path):
    store = DagStore(db_path=str(tmp_path / "test.db"))
    await store.initialize()
    yield store
    await store.close()

@pytest.mark.asyncio
async def test_create_and_get_node(dag_store):
    node = SummaryNode(
        summary_id="sum-001",
        kind="leaf",
        depth=0,
        content="Leaf summary text",
        token_count=50,
        source_ids=["page-001"],
    )
    await dag_store.create_node(node)
    loaded = await dag_store.get_node("sum-001")
    assert loaded is not None
    assert loaded.summary_id == "sum-001"
    assert loaded.kind == "leaf"
    assert loaded.source_ids == ["page-001"]

@pytest.mark.asyncio
async def test_create_edge(dag_store):
    await dag_store.create_node(SummaryNode(summary_id="sum-010", kind="condensed", depth=1, content="Parent", token_count=100))
    await dag_store.create_node(SummaryNode(summary_id="sum-001", kind="leaf", depth=0, content="Child", token_count=50))
    await dag_store.create_edge(SummaryEdge(parent_id="sum-010", child_id="sum-001"))
    children = await dag_store.get_children("sum-010")
    assert len(children) == 1
    assert children[0].summary_id == "sum-001"

@pytest.mark.asyncio
async def test_mark_stale_and_propagate(dag_store):
    await dag_store.create_node(SummaryNode(summary_id="s-leaf", kind="leaf", depth=0, content="L", token_count=50))
    await dag_store.create_node(SummaryNode(summary_id="s-parent", kind="condensed", depth=1, content="P", token_count=100))
    await dag_store.create_edge(SummaryEdge(parent_id="s-parent", child_id="s-leaf"))
    await dag_store.mark_stale("s-leaf")
    leaf = await dag_store.get_node("s-leaf")
    assert leaf.stale is True
    await dag_store.propagate_staleness("s-leaf")
    parent = await dag_store.get_node("s-parent")
    assert parent.stale is True
