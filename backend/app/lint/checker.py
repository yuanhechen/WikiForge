from dataclasses import dataclass, field
from app.storage.wiki_store import WikiStore
from app.storage.dag_store import DagStore
from app.compiler.link_engine import LinkEngine
from app.agent.llm_provider import LLMProvider, LLMMessage
from app.models.wiki import ContextLevel, WikiPage, WikiPageMeta


@dataclass
class LintReport:
    category: str
    orphans: list[str] = field(default_factory=list)
    missing_links: list[str] = field(default_factory=list)
    missing_concepts: list[str] = field(default_factory=list)
    stale_summaries: list[str] = field(default_factory=list)
    contradictions: list[dict] = field(default_factory=list)
    data_gaps: list[str] = field(default_factory=list)


class LintChecker:
    def __init__(self, wiki_store: WikiStore, dag_store: DagStore | None = None,
                 llm: LLMProvider | None = None):
        self.wiki_store = wiki_store
        self.dag_store = dag_store
        self.llm = llm
        self.link_engine = LinkEngine()

    # ---- Existing checks (keep and improve) ----

    def find_orphans(self, category: str) -> list[str]:
        """Find pages with no inbound wikilinks."""
        page_ids = self.wiki_store.list_pages(category)
        linked_pages = set()
        for pid in page_ids:
            content = self.wiki_store.read_page(category, pid, ContextLevel.DETAIL)
            if content:
                links = self.link_engine.extract_wikilinks(content)
                for link in links:
                    # Convert wikilink text to slug
                    slug = link.lower().replace(" ", "-")
                    linked_pages.add(slug)

        orphans = []
        for pid in page_ids:
            if pid not in linked_pages and pid not in ("index", "contradictions", "_overview"):
                orphans.append(pid)
        return orphans

    def find_missing_links(self, category: str) -> list[str]:
        """Find wikilinks pointing to non-existent pages."""
        page_ids = self.wiki_store.list_pages(category)
        existing = set(pid.lower().replace(" ", "-") for pid in page_ids)
        missing = set()
        for pid in page_ids:
            content = self.wiki_store.read_page(category, pid, ContextLevel.DETAIL)
            if content:
                links = self.link_engine.extract_wikilinks(content)
                for link in links:
                    slug = link.lower().replace(" ", "-")
                    if slug not in existing:
                        missing.add(slug)
        return sorted(missing)

    # ---- New checks ----

    def find_missing_concepts(self, category: str) -> list[str]:
        """Find entities mentioned in multiple pages but lacking their own page.
        Uses LinkEngine.find_cooccurrences to detect entities appearing in 2+ pages
        that don't have a corresponding wiki page."""
        page_ids = self.wiki_store.list_pages(category)
        pages = {}
        for pid in page_ids:
            content = self.wiki_store.read_page(category, pid, ContextLevel.DETAIL)
            if content:
                pages[pid] = content

        cooccurrences = self.link_engine.find_cooccurrences(pages)
        existing_pages = set(pid.lower().replace(" ", "-") for pid in page_ids)

        missing_concepts = []
        for entity, source_pages in cooccurrences:
            # If the entity name doesn't match any existing page, it's a missing concept
            entity_slug = entity.lower().replace(" ", "-")
            if entity_slug not in existing_pages and len(source_pages) >= 2:
                missing_concepts.append(entity)

        return missing_concepts

    async def find_stale_summaries(self) -> list[str]:
        """Find DAG summary nodes marked as stale."""
        if not self.dag_store:
            return []
        stale_nodes = await self.dag_store.get_stale_nodes()
        return [node.summary_id for node in stale_nodes]

    async def find_contradictions(self, category: str) -> list[dict]:
        """Use LLM to compare page descriptions of shared entities and find contradictions."""
        if not self.llm:
            return []

        # Use LinkEngine to detect contradictions
        contradictions = await self.link_engine.detect_contradictions(
            self.llm, self.wiki_store, category
        )
        return contradictions

    async def find_data_gaps(self, category: str) -> list[str]:
        """Use LLM to identify potentially useful information that's missing from the wiki."""
        if not self.llm:
            return []

        # Read all page abstracts in the category
        page_ids = self.wiki_store.list_pages(category)
        abstracts = []
        for pid in page_ids:
            content = self.wiki_store.read_page(category, pid, ContextLevel.ABSTRACT)
            if content:
                abstracts.append(f"- {pid}: {content[:200]}")

        if not abstracts:
            return []

        prompt = f"""Based on the following wiki page summaries for category '{category}',
identify 3-5 topics or data gaps that would be valuable to add.
Return as a JSON array of strings.

Current pages:
{chr(10).join(abstracts)}

Suggested data gaps:"""

        response = await self.llm.complete([LLMMessage(role="user", content=prompt)])

        try:
            import json
            gaps = json.loads(response.content)
            if isinstance(gaps, list):
                return [str(g) for g in gaps[:5]]
        except (json.JSONDecodeError, TypeError):
            pass

        return []

    async def run_all(self, category: str) -> LintReport:
        """Run all lint checks and return a comprehensive report."""
        orphans = self.find_orphans(category)
        missing_links = self.find_missing_links(category)
        missing_concepts = self.find_missing_concepts(category)
        stale = await self.find_stale_summaries()
        contradictions = await self.find_contradictions(category)
        data_gaps = await self.find_data_gaps(category)

        return LintReport(
            category=category,
            orphans=orphans,
            missing_links=missing_links,
            missing_concepts=missing_concepts,
            stale_summaries=stale,
            contradictions=contradictions,
            data_gaps=data_gaps,
        )

    async def persist_contradictions(self, category: str, contradictions: list[dict]) -> None:
        """Write contradictions.md with detected contradictions."""
        if not contradictions:
            return

        content = self.link_engine.generate_contradictions_md(contradictions)
        # Write as a special page in the wiki
        page = WikiPage(
            meta=WikiPageMeta(
                page_id="contradictions",
                category=category,
                title="Contradictions",
                context_level=ContextLevel.DETAIL,
            ),
            content=content,
        )
        self.wiki_store.write_page(page)
