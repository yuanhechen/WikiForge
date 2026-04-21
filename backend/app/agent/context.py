from app.agent.llm_provider import LLMMessage
from app.agent.state import AgentState
from app.models.wiki import ContextLevel


class AgentContextAssembler:
    def __init__(self, wiki_store, vector_store=None, max_tokens: int = 200000):
        self.wiki_store = wiki_store
        self.vector_store = vector_store
        self.max_tokens = max_tokens
        self.fresh_budget = int(max_tokens * 0.4)
        self.prefix_budget = int(max_tokens * 0.3)

    def assemble_for_agent(self, state: AgentState) -> list[LLMMessage]:
        """Assemble context messages for the agent loop."""
        context_parts = []

        # Fresh tail: current page content
        if state.current_page_id and state.current_category:
            try:
                page_content = self.wiki_store.read_page(
                    state.current_category, state.current_page_id, ContextLevel.DETAIL
                )
                if page_content:
                    context_parts.append(f"Current page ({state.current_page_id}):\n{page_content[:self.fresh_budget * 4]}")
            except Exception:
                pass

        # Recent message history (formatted as readable text, not repr)
        recent_messages = state.messages[-10:]
        for msg in recent_messages:
            if msg.role == "user" and msg.content:
                context_parts.append(f"User: {msg.content[:500]}")
            elif msg.role == "assistant" and msg.content:
                context_parts.append(f"Assistant: {msg.content[:500]}")
            elif msg.role == "tool" and msg.tool_result:
                context_parts.append(f"Tool result: {msg.tool_result.content[:500]}")

        # Build system message with context
        context_text = "\n---\n".join(context_parts)
        system_msg = LLMMessage(
            role="system",
            content=f"You are WikiForge, a knowledge compilation agent. Your task is to process documents and build a structured wiki.\n\nContext:\n{context_text[:self.max_tokens * 4]}"
        )

        # Return system message + conversation history (last 20 messages)
        messages = [system_msg]
        messages.extend(state.messages[-20:])
        return messages
