from dataclasses import dataclass


@dataclass
class TypedQuery:
    query_type: str  # "memory", "resource", "skill"
    text: str
    priority: int = 0


@dataclass
class QueryPlan:
    queries: list[TypedQuery]


class IntentAnalyzer:
    def __init__(self, llm=None):
        self.llm = llm

    async def analyze(self, user_message: str) -> QueryPlan:
        return QueryPlan(queries=[TypedQuery(query_type="resource", text=user_message, priority=0)])
