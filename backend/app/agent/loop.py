import logging
from typing import AsyncGenerator
from app.agent.llm_provider import LLMProvider, AgentResponse, LLMMessage, ToolResult
from app.agent.executor import ToolExecutor
from app.agent.context import AgentContextAssembler
from app.agent.state import AgentState

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are WikiForge, an AI agent that compiles knowledge into a structured wiki.
When processing documents, use the available tools to:
1. Parse documents with docling_parse
2. Extract entities and concepts with extract_entities
3. Generate wiki pages at L2, L1, and L0 levels
4. Find and update cross-references
5. Detect contradictions between pages
6. Search and read existing wiki content

Always cite your sources and create wikilinks [[PageName]] between related concepts."""


class AgentLoop:
    def __init__(self, llm: LLMProvider, executor: ToolExecutor, context_assembler: AgentContextAssembler,
                 max_turns: int = 50, wiki_store=None, vector_store=None):
        self.llm = llm
        self.executor = executor
        self.context_assembler = context_assembler
        self.max_turns = max_turns
        self.wiki_store = wiki_store
        self.vector_store = vector_store

    async def run(self, user_input: str, state: AgentState | None = None) -> str:
        """Execute the agent loop: call LLM -> parse tool calls -> execute tools -> repeat."""
        if state is None:
            state = AgentState(max_turns=self.max_turns)

        state.messages.append(LLMMessage(role="user", content=user_input))
        last_response = None

        while state.turn_count < state.max_turns:
            state.turn_count += 1

            # 1. Assemble context (pass wiki_store and vector_store for enrichment)
            context_messages = self.context_assembler.assemble_for_agent(
                state, wiki_store=self.wiki_store, vector_store=self.vector_store
            )

            # 2. Get tool definitions
            tool_defs = self.executor.get_tool_defs()

            # 3. Call LLM (non-streaming for reliable tool-call parsing)
            response = await self.llm.complete(context_messages, tools=tool_defs)
            last_response = response

            # 4. Record assistant message
            state.messages.append(LLMMessage(
                role="assistant",
                content=response.content,
                tool_calls=response.tool_calls if response.tool_calls else None
            ))

            # 5. If no tool calls, we're done
            if not response.tool_calls:
                return response.content

            # 6. Execute tool calls
            results = await self.executor.execute_batch(response.tool_calls)

            # 7. Add tool result messages to history
            for result in results:
                state.messages.append(LLMMessage(role="tool", tool_result=result))

            # 8. Continue loop (will call LLM again with tool results)

        # Max turns exceeded -- return last response content
        return last_response.content if last_response else "Agent exceeded maximum turns."

    async def run_streaming(self, user_input: str, state: AgentState | None = None) -> AsyncGenerator[dict, None]:
        """Execute the agent loop, yielding events for each step.

        Event types:
        - {"type": "tool_call", "tool": "...", "arguments": {...}}
        - {"type": "tool_result", "tool": "...", "content": "...", "is_error": bool}
        - {"type": "text", "content": "..."}
        - {"type": "thinking", "content": "..."}  -- assistant thinking text before tool calls
        """
        if state is None:
            state = AgentState(max_turns=self.max_turns)

        state.messages.append(LLMMessage(role="user", content=user_input))
        last_response = None

        while state.turn_count < state.max_turns:
            state.turn_count += 1

            # 1. Assemble context
            context_messages = self.context_assembler.assemble_for_agent(
                state, wiki_store=self.wiki_store, vector_store=self.vector_store
            )

            # 2. Get tool definitions
            tool_defs = self.executor.get_tool_defs()

            # 3. Call LLM
            response = await self.llm.complete(context_messages, tools=tool_defs)
            last_response = response

            # 4. Record assistant message
            state.messages.append(LLMMessage(
                role="assistant",
                content=response.content,
                tool_calls=response.tool_calls if response.tool_calls else None
            ))

            # 5. If assistant has thinking text + tool calls, emit thinking event
            if response.tool_calls and response.content and response.content.strip():
                yield {"type": "thinking", "content": response.content}

            # 6. If no tool calls, yield final text and return
            if not response.tool_calls:
                yield {"type": "text", "content": response.content}
                return

            # 7. Emit tool call events, then execute
            for tc in response.tool_calls:
                yield {"type": "tool_call", "tool": tc.name, "arguments": tc.arguments}

            results = await self.executor.execute_batch(response.tool_calls)

            # 8. Emit tool result events
            for result in results:
                # Find the tool name from the call that produced this result
                tool_name = ""
                for tc in response.tool_calls:
                    if tc.id == result.tool_call_id:
                        tool_name = tc.name
                        break
                yield {
                    "type": "tool_result",
                    "tool": tool_name,
                    "content": result.content[:2000] if result.content else "",
                    "is_error": result.is_error,
                }

            # 9. Add tool result messages to history
            for result in results:
                state.messages.append(LLMMessage(role="tool", tool_result=result))

            # 10. Continue loop

        # Max turns exceeded
        if last_response and last_response.content:
            yield {"type": "text", "content": last_response.content}
        else:
            yield {"type": "text", "content": "Agent exceeded maximum turns."}
