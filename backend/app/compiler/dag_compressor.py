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
        prompt = f"Summarize the following content in approximately {target[0]}-{target[1]} tokens. "
        if level == CompactionLevel.AGGRESSIVE:
            prompt += "Include only durable facts. Be extremely concise. "
        prompt += f"\n\nContent:\n{content[:8000]}"
        return await self.llm.generate(prompt, max_tokens=target[1] + 200)
