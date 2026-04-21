from app.agent.state import AgentState
from app.models.wiki import ContextLevel


class ContextAssembler:
    def __init__(self, wiki_store, vector_store, max_tokens: int = 200000):
        self.wiki_store = wiki_store
        self.vector_store = vector_store
        self.max_tokens = max_tokens
        self.fresh_budget = int(max_tokens * 0.4)
        self.prefix_budget = int(max_tokens * 0.3)

    def assemble(self, state: AgentState) -> str:
        parts = []
        if state.current_page_id and state.current_category:
            fresh = self.wiki_store.read_page(state.current_category, state.current_page_id, ContextLevel.DETAIL)
            if fresh:
                parts.append(fresh[: self.fresh_budget * 4])
        if state.messages:
            recent = "\n".join(str(m) for m in state.messages[-10:])
            parts.append(recent[: self.prefix_budget * 4])
        return "\n\n---\n\n".join(parts)
