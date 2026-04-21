from app.agent.llm_provider import LLMMessage
from app.agent.state import AgentState
from app.models.wiki import ContextLevel


class ContextAssembler:
    """Unified context assembler for both retrieval and agent use."""

    def __init__(self, max_tokens: int = 120000):
        self.max_tokens = max_tokens
        self.fresh_budget = int(max_tokens * 0.5)
        self.prefix_budget = int(max_tokens * 0.3)

    def assemble_for_retrieval(self, results: list[dict]) -> str:
        """Assemble context from retrieval results for LLM generation.

        Fresh: Most relevant L2 pages (complete, up to fresh_budget)
        Prefix: L0/L1 summaries from other pages (up to prefix_budget)
        """
        if not results:
            return ""

        fresh_parts = []
        prefix_parts = []
        fresh_chars = self.fresh_budget * 4
        prefix_chars = self.prefix_budget * 4

        # First result gets full L2 (fresh)
        if results:
            r = results[0]
            l2 = r.get("l2", "")
            if l2:
                fresh_parts.append(f"## Page: {r.get('category', '')}/{r['page_id']}\n{l2[:fresh_chars]}")

        # Remaining results get L0/L1 summaries (prefix)
        for r in results[1:]:
            l0 = r.get("l0", "")
            l1 = r.get("l1", "")
            if l1:
                prefix_parts.append(f"## Overview: {r.get('category', '')}/{r['page_id']}\n{l1[:2000]}")
            elif l0:
                prefix_parts.append(f"## Abstract: {r.get('category', '')}/{r['page_id']}\n{l0[:500]}")

            if sum(len(p) for p in prefix_parts) >= prefix_chars:
                break

        return "\n---\n".join(fresh_parts + prefix_parts)

    def assemble_for_agent(self, state: AgentState, wiki_store=None, vector_store=None) -> list[LLMMessage]:
        """Assemble context messages for the agent loop.

        Fresh tail: Current page (full L2)
        Evictable prefix: Related L0/L1 summaries (via vector search if available)
        """
        context_parts = []
        fresh_chars = self.fresh_budget * 4
        prefix_chars = self.prefix_budget * 4

        # Fresh tail: current page content
        if state.current_page_id and state.current_category and wiki_store:
            try:
                page_content = wiki_store.read_page(
                    state.current_category, state.current_page_id, ContextLevel.DETAIL
                )
                if page_content:
                    context_parts.append(
                        f"Current page ({state.current_category}/{state.current_page_id}):\n"
                        f"{page_content[:fresh_chars]}"
                    )
            except Exception:
                pass

        # Evictable prefix: vector-search related pages
        if vector_store and state.messages:
            # Use last user message as query
            last_user_msg = ""
            for msg in reversed(state.messages):
                if msg.role == "user" and msg.content:
                    last_user_msg = msg.content
                    break

            if last_user_msg:
                related = vector_store.search(last_user_msg, top_k=5)
                for r in related[:3]:
                    meta = r.get("metadata", {})
                    cat = meta.get("category", "")
                    pid = meta.get("page_id", "") or r.get("id", "")
                    if (cat or pid) and wiki_store:
                        try:
                            abstract = wiki_store.read_page(cat, pid, ContextLevel.ABSTRACT) or ""
                            if abstract:
                                context_parts.append(f"Related ({cat}/{pid}): {abstract[:500]}")
                        except Exception:
                            pass

        # Recent message history
        for msg in state.messages[-10:]:
            if msg.role == "user" and msg.content:
                context_parts.append(f"User: {msg.content[:500]}")
            elif msg.role == "assistant" and msg.content:
                context_parts.append(f"Assistant: {msg.content[:500]}")
            elif msg.role == "tool" and msg.tool_result:
                context_parts.append(f"Tool: {msg.tool_result.content[:500]}")

        context_text = "\n---\n".join(context_parts)
        system_msg = LLMMessage(
            role="system",
            content=f"You are WikiForge, a knowledge compilation agent.\n\nContext:\n{context_text[:self.max_tokens * 4]}"
        )

        messages = [system_msg]
        messages.extend(state.messages[-20:])
        return messages
