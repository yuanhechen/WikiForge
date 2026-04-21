import pytest
from app.compiler.dag_compressor import DagCompressor
from app.models.dag import SummaryNode, SummaryEdge, CompactionLevel

class MockLLM:
    async def generate(self, prompt: str, max_tokens: int = 2000) -> str:
        return "Compressed summary of content."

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

@pytest.fixture
def compressor():
    return DagCompressor(llm=MockLLM(), dag_store=MockDagStore())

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
