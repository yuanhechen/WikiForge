from app.agent.llm_provider import LLMProvider
from app.agent.tools.base import Tool
from app.agent.tools.wiki_query import WikiReadTool, WikiGrepTool, WikiDescribeTool
from app.agent.tools.docling_parse import DoclingParseTool
from app.agent.tools.extract_entities import ExtractEntitiesTool
from app.agent.tools.generate_pages import GenerateL2Tool, GenerateL1Tool, GenerateL0Tool
from app.agent.tools.cross_refs import FindCrossRefsTool, UpdateCrossRefsTool
from app.agent.tools.contradiction import DetectContradictionsTool
from app.agent.tools.wiki_expand import WikiExpandTool
from app.agent.tools.wiki_search import WikiSearchTool
from app.agent.tools.write_log import WriteLogTool


def create_all_tools(
    *,
    wiki_store,
    raw_store,
    docling_store,
    vector_store,
    dag_store,
    log_store,
    llm: LLMProvider,
) -> list[Tool]:
    return [
        WikiReadTool(wiki_store),
        WikiGrepTool(wiki_store),
        WikiDescribeTool(wiki_store),
        DoclingParseTool(docling_store, raw_store),
        ExtractEntitiesTool(llm),
        GenerateL2Tool(wiki_store, llm),
        GenerateL1Tool(wiki_store, llm),
        GenerateL0Tool(wiki_store, llm),
        FindCrossRefsTool(wiki_store),
        UpdateCrossRefsTool(wiki_store),
        DetectContradictionsTool(wiki_store, llm),
        WikiExpandTool(wiki_store, llm),
        WikiSearchTool(vector_store),
        WriteLogTool(log_store),
    ]


__all__ = [
    "create_all_tools",
    "WikiReadTool", "WikiGrepTool", "WikiDescribeTool",
    "DoclingParseTool", "ExtractEntitiesTool",
    "GenerateL2Tool", "GenerateL1Tool", "GenerateL0Tool",
    "FindCrossRefsTool", "UpdateCrossRefsTool",
    "DetectContradictionsTool", "WikiExpandTool",
    "WikiSearchTool", "WriteLogTool",
]
