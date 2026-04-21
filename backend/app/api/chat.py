import json
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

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

            # 2. Hierarchical retrieval
            retriever = HierarchicalRetriever(vector_store, wiki_store)
            combined_query = " | ".join(q.text for q in plan.queries)
            results = await retriever.retrieve(combined_query)

            # 3. Context assembly for retrieval
            assembler = ContextAssembler()
            context = assembler.assemble_for_retrieval(results)

            # 4. Set up agent tools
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

            # 5. Run agent loop with context
            enriched_query = f"{query}\n\nRetrieved context:\n{context}" if context else query
            response = await agent_loop.run(enriched_query)

            # 6. File answer if valuable
            if response and wiki_store:
                try:
                    from app.compiler.answer_filing import AnswerFiler
                    filer = AnswerFiler(llm=llm, wiki_store=wiki_store, log_store=log_store)
                    await filer.file_answer(category="chat-answers", question=query, answer=response)
                except Exception:
                    pass  # Don't let filing errors break the chat flow

            # 7. Stream the response
            yield f"data: {json.dumps({'text': response})}\n\n"
            yield "data: [DONE]\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
