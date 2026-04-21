from dataclasses import dataclass, field


@dataclass
class AgentState:
    messages: list = field(default_factory=list)
    current_page_id: str | None = None
    current_category: str | None = None
    turn_count: int = 0
    max_turns: int = 50
    total_tokens_used: int = 0
