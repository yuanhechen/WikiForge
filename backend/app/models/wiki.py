from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional

class ContextLevel(IntEnum):
    ABSTRACT = 0   # L0: ~100 tokens
    OVERVIEW = 1   # L1: ~2000 tokens
    DETAIL = 2     # L2: unlimited

@dataclass
class WikiPageMeta:
    page_id: str
    category: str
    title: str
    context_level: ContextLevel
    tags: list[str] = field(default_factory=list)
    created: str = ""
    source_file: Optional[str] = None

@dataclass
class WikiPage:
    meta: WikiPageMeta
    content: str
