import asyncio
from dataclasses import dataclass, field
from app.agent.llm_provider import LLMProvider
from app.agent.executor import ToolExecutor
from app.agent.context import AgentContextAssembler
from app.agent.loop import AgentLoop
from app.agent.state import AgentState
from app.agent.tools.base import Tool


@dataclass
class WorkGroup:
    """A group of files to be processed together by a worker."""
    group_id: str
    files: list[str]
    format_type: str = "mixed"
    topic: str = ""


@dataclass
class WorkResult:
    """Result from a worker processing a work group."""
    group_id: str
    page_ids: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class Scratchpad:
    """Shared state between workers for entity disambiguation and cross-references."""

    def __init__(self):
        self._entities: dict[str, str] = {}  # entity_name -> canonical_page_id
        self._lock = asyncio.Lock()

    async def register_entity(self, name: str, page_id: str) -> str:
        """Register an entity. If it already exists, return the existing page_id (disambiguation)."""
        async with self._lock:
            if name in self._entities:
                return self._entities[name]
            self._entities[name] = page_id
            return page_id

    async def get_entity(self, name: str) -> str | None:
        """Look up an entity's page_id."""
        async with self._lock:
            return self._entities.get(name)

    async def get_all_entities(self) -> dict[str, str]:
        """Get a snapshot of all registered entities."""
        async with self._lock:
            return dict(self._entities)


class CoordinatorAgent:
    """Analyzes folder structure, groups files, and dispatches workers."""

    def __init__(self, llm: LLMProvider, tools: list[Tool], max_workers: int = 3):
        self.llm = llm
        self.tools = tools
        self.max_workers = max_workers

    async def plan(self, file_list: list[str]) -> list[WorkGroup]:
        """Analyze file list and generate processing groups.

        Grouping strategy:
        1. Group by file format type (PDFs together, Office together, etc.)
        2. If LLM is available, further refine by topic
        3. Limit group size to avoid overwhelming workers
        """
        from app.compiler.ingest import FormatRouter
        router = FormatRouter()

        groups: dict[str, list[str]] = {}
        for f in file_list:
            fmt = router.route(f)
            if fmt not in groups:
                groups[fmt] = []
            groups[fmt].append(f)

        work_groups = []
        for fmt, files in groups.items():
            # Split large groups (max ~20 files per worker)
            chunk_size = 20
            for i in range(0, len(files), chunk_size):
                chunk = files[i:i + chunk_size]
                work_groups.append(WorkGroup(
                    group_id=f"{fmt}_{i // chunk_size}",
                    files=chunk,
                    format_type=fmt,
                    topic=""
                ))

        return work_groups

    async def dispatch(self, work_groups: list[WorkGroup]) -> list[WorkResult]:
        """Dispatch workers to process work groups concurrently (up to max_workers at a time)."""
        scratchpad = Scratchpad()
        semaphore = asyncio.Semaphore(self.max_workers)

        async def process_group(group: WorkGroup) -> WorkResult:
            async with semaphore:
                worker = WorkerAgent(
                    llm=self.llm,
                    tools=self.tools,
                    scope=group.group_id,
                    scratchpad=scratchpad
                )
                return await worker.process(group)

        tasks = [process_group(g) for g in work_groups]
        results = await asyncio.gather(*tasks)
        return list(results)


class WorkerAgent:
    """Processes a group of related files, generating Wiki pages."""

    def __init__(self, llm: LLMProvider, tools: list[Tool], scope: str, scratchpad: Scratchpad):
        self.llm = llm
        self.tools = tools
        self.scope = scope
        self.scratchpad = scratchpad

    async def process(self, work_group: WorkGroup) -> WorkResult:
        """Process the files in the work group using the agent loop.

        For each file:
        1. Use docling_parse tool to parse the document
        2. Use extract_entities to identify entities
        3. Register entities in scratchpad (with disambiguation)
        4. Use generate_l2_page to create wiki page
        5. Use generate_l1_overview and generate_l0_abstract for layers
        """
        result = WorkResult(group_id=work_group.group_id)

        # Build a tool executor with the available tools
        executor = ToolExecutor(self.tools)
        context_assembler = AgentContextAssembler()  # unified assembler, wiki_store passed at call time
        loop = AgentLoop(llm=self.llm, executor=executor, context_assembler=context_assembler, max_turns=20)

        for file_path in work_group.files:
            try:
                # Create a user message that instructs the agent to process this file
                instruction = (
                    f"Process the file '{file_path}' (format: {work_group.format_type}). "
                    f"Parse it, extract entities, and generate L2/L1/L0 wiki pages. "
                    f"Scope: {self.scope}"
                )

                state = AgentState(max_turns=20)
                response = await loop.run(instruction, state)

                # Extract page IDs from the response
                # In production, tools would update state directly;
                # for now, use group_id + filename as a placeholder page ID
                result.page_ids.append(f"{work_group.group_id}::{file_path}")

            except Exception as e:
                result.errors.append(f"Error processing {file_path}: {str(e)}")

        return result
