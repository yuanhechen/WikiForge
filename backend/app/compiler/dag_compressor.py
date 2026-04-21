from app.models.dag import SummaryNode, SummaryEdge, CompactionLevel
import logging

logger = logging.getLogger(__name__)


class DagCompressor:
    LEAF_TARGET_TOKENS = (800, 1200)
    CONDENSED_TARGET_TOKENS = (1500, 2000)
    FALLBACK_TOKENS = 512

    def __init__(self, llm, dag_store):
        self.llm = llm
        self.dag_store = dag_store

    def _estimate_tokens(self, text: str) -> int:
        return len(text) // 4

    async def create_leaf_summary(self, summary_id: str, source_ids: list[str], content: str) -> SummaryNode:
        for level in [CompactionLevel.NORMAL, CompactionLevel.AGGRESSIVE, CompactionLevel.FALLBACK]:
            summary = await self._compress(content, level, self.LEAF_TARGET_TOKENS)
            tokens = self._estimate_tokens(summary)
            if tokens <= self.LEAF_TARGET_TOKENS[1] or level == CompactionLevel.FALLBACK:
                node = SummaryNode(
                    summary_id=summary_id, kind="leaf", depth=0,
                    content=summary, token_count=tokens,
                    source_ids=source_ids, compaction_level=level,
                )
                await self.dag_store.create_node(node)
                return node
        return node

    async def create_condensed_summary(self, summary_id: str, child_ids: list[str]) -> SummaryNode:
        child_contents = []
        child_depths = []
        for cid in child_ids:
            child = await self.dag_store.get_node(cid)
            if child:
                child_contents.append(child.content)
                child_depths.append(child.depth)

        if not child_contents:
            node = SummaryNode(
                summary_id=summary_id, kind="condensed", depth=1,
                content="", token_count=0, compaction_level=CompactionLevel.FALLBACK,
            )
            await self.dag_store.create_node(node)
            return node

        combined = "\n\n---\n\n".join(child_contents)
        max_depth = max(child_depths)

        for level in [CompactionLevel.NORMAL, CompactionLevel.AGGRESSIVE, CompactionLevel.FALLBACK]:
            summary = await self._compress(combined, level, self.CONDENSED_TARGET_TOKENS)
            tokens = self._estimate_tokens(summary)
            if tokens <= self.CONDENSED_TARGET_TOKENS[1] or level == CompactionLevel.FALLBACK:
                node = SummaryNode(
                    summary_id=summary_id, kind="condensed", depth=max_depth + 1,
                    content=summary, token_count=tokens,
                    source_ids=[], compaction_level=level,
                )
                await self.dag_store.create_node(node)
                for cid in child_ids:
                    await self.dag_store.create_edge(SummaryEdge(parent_id=summary_id, child_id=cid))
                return node
        return node

    async def _compress(self, content: str, level: CompactionLevel, target: tuple[int, int]) -> str:
        if level == CompactionLevel.FALLBACK:
            return content[:self.FALLBACK_TOKENS * 4] + "\n[Truncated for context management]"

        if self.llm is not None:
            prompt = f"Summarize the following content in approximately {target[0]}-{target[1]} tokens. "
            if level == CompactionLevel.AGGRESSIVE:
                prompt += "Include only durable facts. Be extremely concise. "
            prompt += f"\n\nContent:\n{content[:8000]}"

            from app.agent.llm_provider import LLMMessage
            try:
                response = await self.llm.complete(
                    [LLMMessage(role="user", content=prompt)]
                )
                return response.content
            except Exception as e:
                logger.warning(f"LLM compression failed, using fallback: {e}")
                return content[:self.FALLBACK_TOKENS * 4] + "\n[Truncated for context management]"
        else:
            return content[:self.FALLBACK_TOKENS * 4] + "\n[Truncated for context management]"

    async def propagate_staleness(self, summary_id: str) -> int:
        """Propagate staleness up the DAG tree recursively.

        Returns count of nodes marked stale.
        """
        count = 0
        current_ids = [summary_id]
        while current_ids:
            # Mark all current nodes as stale
            for sid in current_ids:
                await self.dag_store.mark_stale(sid)
                count += 1
            # Find parents of current nodes
            next_ids = []
            for sid in current_ids:
                parents = await self._get_parent_ids(sid)
                next_ids.extend(parents)
            current_ids = list(set(next_ids))  # Deduplicate
        return count

    async def _get_parent_ids(self, summary_id: str) -> list[str]:
        """Get parent IDs for a given summary node by querying edges."""
        return await self.dag_store.get_parent_ids(summary_id)

    async def recompress_stale(self) -> int:
        """Find all stale summary nodes and recompress them.

        Returns count of recompressed nodes.
        """
        stale_nodes = await self.dag_store.get_stale_nodes()
        count = 0
        for node in stale_nodes:
            try:
                if node.kind == "leaf":
                    # Leaf nodes cannot be recompressed without source content
                    # Just mark them as no longer stale; source data re-ingestion
                    # should handle the actual content update
                    node.stale = False
                    await self.dag_store.update_node(node)
                    count += 1
                else:
                    # Recompress condensed nodes from their children
                    children = await self.dag_store.get_children(node.summary_id)
                    if not children:
                        node.stale = False
                        await self.dag_store.update_node(node)
                        count += 1
                        continue

                    child_contents = [c.content for c in children]
                    combined = "\n---\n".join(child_contents)
                    new_content = await self._compress(combined, CompactionLevel.NORMAL, self.CONDENSED_TARGET_TOKENS)
                    node.content = new_content
                    node.token_count = self._estimate_tokens(new_content)
                    node.stale = False
                    await self.dag_store.update_node(node)
                    count += 1
            except Exception as e:
                logger.warning(f"Failed to recompress stale node {node.summary_id}: {e}")
        return count
