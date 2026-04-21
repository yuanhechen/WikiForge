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


@pytest.mark.asyncio
async def test_get_parent_ids(dag_store):
    await dag_store.create_node(SummaryNode(summary_id="child-1", kind="leaf", depth=0, content="C", token_count=50))
    await dag_store.create_node(SummaryNode(summary_id="parent-1", kind="condensed", depth=1, content="P1", token_count=100))
    await dag_store.create_node(SummaryNode(summary_id="parent-2", kind="condensed", depth=1, content="P2", token_count=100))
    await dag_store.create_edge(SummaryEdge(parent_id="parent-1", child_id="child-1"))
    await dag_store.create_edge(SummaryEdge(parent_id="parent-2", child_id="child-1"))
    parents = await dag_store.get_parent_ids("child-1")
    assert set(parents) == {"parent-1", "parent-2"}


@pytest.mark.asyncio
async def test_get_parent_ids_no_parents(dag_store):
    await dag_store.create_node(SummaryNode(summary_id="orphan", kind="leaf", depth=0, content="O", token_count=50))
    parents = await dag_store.get_parent_ids("orphan")
    assert parents == []


@pytest.mark.asyncio
async def test_get_stale_nodes(dag_store):
    await dag_store.create_node(SummaryNode(summary_id="fresh-1", kind="leaf", depth=0, content="F", token_count=50))
    await dag_store.create_node(SummaryNode(summary_id="stale-1", kind="leaf", depth=0, content="S", token_count=50))
    await dag_store.mark_stale("stale-1")
    stale = await dag_store.get_stale_nodes()
    assert len(stale) == 1
    assert stale[0].summary_id == "stale-1"


@pytest.mark.asyncio
async def test_get_stale_nodes_none_stale(dag_store):
    await dag_store.create_node(SummaryNode(summary_id="node-1", kind="leaf", depth=0, content="N", token_count=50))
    stale = await dag_store.get_stale_nodes()
    assert len(stale) == 0


@pytest.mark.asyncio
async def test_update_node(dag_store):
    await dag_store.create_node(SummaryNode(
        summary_id="up-1", kind="leaf", depth=0, content="Original",
        token_count=50, compaction_level=CompactionLevel.NORMAL,
    ))
    # Verify initial state
    node = await dag_store.get_node("up-1")
    assert node.content == "Original"
    assert node.stale is False

    # Update the node
    node.content = "Updated content"
    node.token_count = 60
    node.stale = True
    await dag_store.update_node(node)

    # Verify updated state
    updated = await dag_store.get_node("up-1")
    assert updated.content == "Updated content"
    assert updated.token_count == 60
    assert updated.stale is True
