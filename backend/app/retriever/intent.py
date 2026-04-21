import json
from dataclasses import dataclass

from app.agent.llm_provider import LLMProvider, LLMMessage, AgentResponse


@dataclass
class TypedQuery:
    query_type: str  # "factual" | "analytical" | "navigational"
    text: str
    priority: int = 0


@dataclass
class QueryPlan:
    queries: list[TypedQuery]


class IntentAnalyzer:
    def __init__(self, llm: LLMProvider | None = None):
        self.llm = llm

    async def analyze(self, user_message: str) -> QueryPlan:
        if not self.llm:
            # Fallback: return single factual query
            return QueryPlan(queries=[TypedQuery(query_type="factual", text=user_message)])

        prompt = f"""Analyze the following user query and classify its intent.
Return a JSON object with:
- "queries": array of objects with "type" (factual/analytical/navigational), "text", "priority"

Types:
- factual: seeking specific facts or definitions
- analytical: requiring synthesis, comparison, or reasoning across multiple sources
- navigational: looking for a specific page or topic to browse

User query: {user_message}

Respond with ONLY the JSON object:"""

        response: AgentResponse = await self.llm.complete([LLMMessage(role="user", content=prompt)])

        try:
            data = json.loads(response.content)
            raw_queries = data.get("queries") or [{"type": "factual", "text": user_message}]
            queries = [
                TypedQuery(
                    query_type=q.get("type", "factual"),
                    text=q.get("text", user_message),
                    priority=q.get("priority", 0),
                )
                for q in raw_queries
            ]
            if not queries:
                queries = [TypedQuery(query_type="factual", text=user_message)]
            return QueryPlan(queries=queries)
        except (json.JSONDecodeError, KeyError):
            return QueryPlan(queries=[TypedQuery(query_type="factual", text=user_message)])
