from abc import ABC, abstractmethod
from typing import Any

from app.agent.llm_provider import ToolResult, ToolDef


class Tool(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @property
    def input_schema(self) -> dict:
        return {"type": "object", "properties": {}}

    @abstractmethod
    async def call(self, arguments: dict[str, Any]) -> ToolResult: ...

    def is_readonly(self) -> bool:
        return True

    def is_concurrency_safe(self, arguments: dict[str, Any]) -> bool:
        return self.is_readonly()

    def is_destructive(self, arguments: dict[str, Any]) -> bool:
        return False

    def check_permissions(self, arguments: dict[str, Any]) -> bool:
        return True

    @staticmethod
    def collect_defs(tools: list["Tool"]) -> list[ToolDef]:
        return [ToolDef(name=t.name, description=t.description, input_schema=t.input_schema) for t in tools]
