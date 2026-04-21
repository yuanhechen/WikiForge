import json
import aiosqlite
from app.models.dag import SummaryNode, SummaryEdge, CompactionLevel

class DagStore:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self._db = await aiosqlite.connect(self.db_path)
        await self._db.executescript("""
            CREATE TABLE IF NOT EXISTS summaries (
                summary_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                depth INTEGER NOT NULL,
                content TEXT NOT NULL,
                token_count INTEGER NOT NULL,
                source_ids TEXT NOT NULL DEFAULT '[]',
                compaction_level INTEGER NOT NULL DEFAULT 0,
                stale INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS summary_edges (
                parent_id TEXT NOT NULL,
                child_id TEXT NOT NULL,
                PRIMARY KEY (parent_id, child_id)
            );
        """)
        await self._db.commit()

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    async def create_node(self, node: SummaryNode) -> None:
        await self._db.execute(
            "INSERT OR REPLACE INTO summaries (summary_id, kind, depth, content, token_count, source_ids, compaction_level, stale) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (node.summary_id, node.kind, node.depth, node.content, node.token_count,
             json.dumps(node.source_ids), node.compaction_level.value, int(node.stale)),
        )
        await self._db.commit()

    async def get_node(self, summary_id: str) -> SummaryNode | None:
        cursor = await self._db.execute("SELECT * FROM summaries WHERE summary_id = ?", (summary_id,))
        row = await cursor.fetchone()
        if not row:
            return None
        return SummaryNode(
            summary_id=row[0], kind=row[1], depth=row[2], content=row[3],
            token_count=row[4], source_ids=json.loads(row[5]),
            compaction_level=CompactionLevel(row[6]), stale=bool(row[7]),
        )

    async def create_edge(self, edge: SummaryEdge) -> None:
        await self._db.execute(
            "INSERT OR REPLACE INTO summary_edges (parent_id, child_id) VALUES (?, ?)",
            (edge.parent_id, edge.child_id),
        )
        await self._db.commit()

    async def get_children(self, parent_id: str) -> list[SummaryNode]:
        cursor = await self._db.execute(
            "SELECT s.* FROM summaries s JOIN summary_edges e ON s.summary_id = e.child_id WHERE e.parent_id = ?",
            (parent_id,),
        )
        rows = await cursor.fetchall()
        return [SummaryNode(
            summary_id=r[0], kind=r[1], depth=r[2], content=r[3],
            token_count=r[4], source_ids=json.loads(r[5]),
            compaction_level=CompactionLevel(r[6]), stale=bool(r[7]),
        ) for r in rows]

    async def mark_stale(self, summary_id: str) -> None:
        await self._db.execute("UPDATE summaries SET stale = 1 WHERE summary_id = ?", (summary_id,))
        await self._db.commit()

    async def propagate_staleness(self, child_id: str) -> None:
        cursor = await self._db.execute(
            "SELECT parent_id FROM summary_edges WHERE child_id = ?", (child_id,),
        )
        parents = await cursor.fetchall()
        for (parent_id,) in parents:
            await self.mark_stale(parent_id)

    async def get_parent_ids(self, summary_id: str) -> list[str]:
        """Get parent IDs for a given summary node by querying edges."""
        cursor = await self._db.execute(
            "SELECT parent_id FROM summary_edges WHERE child_id = ?", (summary_id,),
        )
        rows = await cursor.fetchall()
        return [row[0] for row in rows]

    async def get_stale_nodes(self) -> list[SummaryNode]:
        """Get all stale summary nodes."""
        cursor = await self._db.execute("SELECT * FROM summaries WHERE stale = 1")
        rows = await cursor.fetchall()
        return [SummaryNode(
            summary_id=r[0], kind=r[1], depth=r[2], content=r[3],
            token_count=r[4], source_ids=json.loads(r[5]),
            compaction_level=CompactionLevel(r[6]), stale=bool(r[7]),
        ) for r in rows]

    async def update_node(self, node: SummaryNode) -> None:
        """Update an existing summary node."""
        await self._db.execute(
            "UPDATE summaries SET kind = ?, depth = ?, content = ?, token_count = ?, source_ids = ?, compaction_level = ?, stale = ? WHERE summary_id = ?",
            (node.kind, node.depth, node.content, node.token_count,
             json.dumps(node.source_ids), node.compaction_level.value, int(node.stale),
             node.summary_id),
        )
        await self._db.commit()

    async def get_all_edges(self) -> list[dict]:
        """Get all edges in the DAG."""
        if not self._db:
            return []
        cursor = await self._db.execute("SELECT parent_id, child_id FROM summary_edges")
        rows = await cursor.fetchall()
        return [{"parent_id": row[0], "child_id": row[1]} for row in rows]
