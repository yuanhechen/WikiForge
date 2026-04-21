from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional

class CompactionLevel(IntEnum):
    NORMAL = 0
    AGGRESSIVE = 1
    FALLBACK = 2

@dataclass
class SummaryNode:
    summary_id: str
    kind: str          # "leaf" or "condensed"
    depth: int
    content: str
    token_count: int
    source_ids: list[str] = field(default_factory=list)
    parent_ids: list[str] = field(default_factory=list)
    compaction_level: CompactionLevel = CompactionLevel.NORMAL
    stale: bool = False

@dataclass
class SummaryEdge:
    parent_id: str
    child_id: str
