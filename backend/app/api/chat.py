import json
import logging
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)

from app.agent.llm_provider import LLMProvider
from app.agent.loop import AgentLoop
from app.agent.executor import ToolExecutor
from app.agent.context import AgentContextAssembler
from app.agent.state import AgentState
from app.agent.tools import create_all_tools
from app.retriever.intent import IntentAnalyzer
from app.retriever.hierarchical import HierarchicalRetriever
from app.retriever.assembler import ContextAssembler
from app.storage.wiki_store import WikiStore
from app.storage.vector_store import VectorStore
from app.storage.log_store import LogStore
from app.dependencies import get_wiki_store, get_vector_store, get_settings, create_llm_provider

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/")
async def chat(
    request: Request,
    message: dict,
    wiki_store: WikiStore = Depends(get_wiki_store),
    vector_store: VectorStore = Depends(get_vector_store),
):
    query = message.get("query", "")
    if not query:
        return StreamingResponse(
            iter(["data: {\"error\": \"Empty query\"}\n\n", "data: [DONE]\n\n"]),
            media_type="text/event-stream",
        )

    settings = get_settings()
    llm = create_llm_provider(settings)

    if llm is None:
        return StreamingResponse(
            iter(["data: {\"error\": \"No LLM provider configured. Set OPENAI_API_KEY or ANTHROPIC_API_KEY.\"}\n\n", "data: [DONE]\n\n"]),
            media_type="text/event-stream",
        )

    dag_store = getattr(request.app.state, "dag_store", None)

    async def generate():
        try:
            # 1. Intent analysis
            intent_analyzer = IntentAnalyzer(llm=llm)
            plan = await intent_analyzer.analyze(query)

            # 2. Hierarchical retrieval — only get page IDs as hints, don't inject full content
            retriever = HierarchicalRetriever(vector_store, wiki_store)
            combined_query = " | ".join(q.text for q in plan.queries)
            results = await retriever.retrieve(combined_query)

            # Build a hint of available pages (IDs only, not content)
            hint_pages = []
            for r in results[:10]:
                page_id = r.get("page_id", r.get("id", ""))
                category = r.get("category", "")
                level = r.get("level", "")
                if page_id:
                    hint_pages.append(f"- {category}/{page_id} (level={level})")

            if hint_pages:
                yield f"data: {json.dumps({'type': 'retrieval', 'pages': [r.get('page_id', r.get('id', '')) for r in results[:5]], 'count': len(results)})}\n\n"

            # 3. Set up agent tools
            log_store = LogStore(path=settings.log_path)
            tools = create_all_tools(
                wiki_store=wiki_store,
                raw_store=None,
                docling_store=None,
                vector_store=vector_store,
                dag_store=dag_store,
                log_store=log_store,
                llm=llm,
            )
            executor = ToolExecutor(tools)
            context_assembler = AgentContextAssembler()
            agent_loop = AgentLoop(
                llm=llm,
                executor=executor,
                context_assembler=context_assembler,
                wiki_store=wiki_store,
                vector_store=vector_store,
            )

            # 4. Build the query with page hints (NOT full content)
            #    LLM must use tools (wiki_read, wiki_search, etc.) to get actual content
            if hint_pages:
                enriched_query = (
                    f"{query}\n\n"
                    f"The following wiki pages may be relevant to your question. "
                    f"Use wiki_read or wiki_search tools to read their content before answering:\n"
                    + "\n".join(hint_pages)
                )
            else:
                enriched_query = query

            # 5. Run agent loop with streaming events
            final_text = ""
            async for event in agent_loop.run_streaming(enriched_query):
                event_type = event.get("type")

                if event_type == "tool_call":
                    yield f"data: {json.dumps({'type': 'tool_call', 'tool': event['tool'], 'arguments': event['arguments']})}\n\n"

                elif event_type == "tool_result":
                    yield f"data: {json.dumps({'type': 'tool_result', 'tool': event['tool'], 'content': event['content'], 'is_error': event['is_error']})}\n\n"

                elif event_type == "thinking":
                    yield f"data: {json.dumps({'type': 'thinking', 'content': event['content']})}\n\n"

                elif event_type == "text":
                    final_text = event["content"]
                    chunk_size = 200
                    for i in range(0, len(final_text), chunk_size):
                        yield f"data: {json.dumps({'type': 'text', 'content': final_text[i:i+chunk_size]})}\n\n"

            # 6. File answer if valuable
            if final_text and wiki_store:
                try:
                    from app.compiler.answer_filing import AnswerFiler
                    filer = AnswerFiler(llm=llm, wiki_store=wiki_store, log_store=log_store)
                    await filer.file_answer(category="chat-answers", question=query, answer=final_text)
                except Exception as e:
                    logger.warning("Answer filing failed: %s", e)

            yield "data: [DONE]\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
