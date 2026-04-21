from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class ToolResult:
    content: str
    is_error: bool = False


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
    def call(self, arguments: dict[str, Any]) -> ToolResult: ...

    def is_readonly(self) -> bool:
        return True

    def is_concurrency_safe(self, arguments: dict[str, Any]) -> bool:
        return self.is_readonly()

    def is_destructive(self, arguments: dict[str, Any]) -> bool:
        return False

    def check_permissions(self, arguments: dict[str, Any]) -> bool:
        return True
