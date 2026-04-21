import logging
from app.agent.state import AgentState
from app.agent.llm_provider import LLMProvider, LLMMessage, ToolDef
from app.agent.executor import ToolExecutor
from app.agent.context import ContextAssembler

logger = logging.getLogger(__name__)


class AgentLoop:
    def __init__(self, llm: LLMProvider, executor: ToolExecutor, context_assembler: ContextAssembler, max_turns: int = 50):
        self.llm = llm
        self.executor = executor
        self.context_assembler = context_assembler
        self.max_turns = max_turns

    async def run(self, user_input: str, state: AgentState | None = None) -> str:
        if state is None:
            state = AgentState()

        state.messages.append(LLMMessage(role="user", content=user_input))

        while state.turn_count < self.max_turns:
            state.turn_count += 1
            context_text = self.context_assembler.assemble(state)

            system_prompt = (
                "You are WikiForge, a knowledge compilation agent. You process documents, build wiki pages, "
                "discover cross-references, and answer questions. Use the available tools to accomplish tasks.\n\n"
                f"Current context:\n{context_text[:10000]}"
            )

            messages_for_llm = [LLMMessage(role="system", content=system_prompt)] + state.messages[-20:]

            tool_defs = [
                ToolDef(name=name, description=tool.description, input_schema=tool.input_schema)
                for name, tool in self.executor._tools.items()
            ]

            full_response = ""
            async for chunk in self.llm.stream(messages_for_llm, tools=tool_defs):
                full_response += chunk

            state.messages.append(LLMMessage(role="assistant", content=full_response))
            return full_response

        return "Max turns reached without completion."
