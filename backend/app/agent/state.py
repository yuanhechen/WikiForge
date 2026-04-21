from dataclasses import dataclass, field
from app.agent.llm_provider import LLMMessage


@dataclass
class AgentState:
    messages: list[LLMMessage] = field(default_factory=list)
    current_page_id: str | None = None
    current_category: str | None = None
    turn_count: int = 0
    max_turns: int = 50
    total_tokens_used: int = 0
