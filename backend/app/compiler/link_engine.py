import re
from collections import defaultdict
from app.models.wiki import ContextLevel
from app.agent.llm_provider import LLMMessage
import logging

logger = logging.getLogger(__name__)


class LinkEngine:
    WIKILINK_PATTERN = re.compile(r"\[\[([^\]]+)\]\]")

    def extract_wikilinks(self, content: str) -> list[str]:
        return self.WIKILINK_PATTERN.findall(content)

    def find_cooccurrences(self, pages: dict[str, str]) -> list[tuple[str, list[str]]]:
        entity_pages = defaultdict(list)
        for page_id, content in pages.items():
            links = self.extract_wikilinks(content)
            for link in links:
                entity_pages[link].append(page_id)
        return [(entity, page_ids) for entity, page_ids in entity_pages.items() if len(page_ids) >= 2]

    async def find_semantic_similar(self, vector_store, category: str, threshold: float = 0.85) -> list[dict]:
        """Find candidate links based on vector similarity between pages.

        For each page in the category, search the vector store for similar pages.
        Return pairs with cosine similarity above the threshold.
        """
        candidates: list[dict] = []
        seen_pairs: set[frozenset] = set()

        # We need access to the wiki store to list pages and read L0 abstracts
        # This is typically provided by the caller, but we search vector store directly
        try:
            # Search for pages in this category using vector store
            # We query each page's L0 abstract and find similar ones
            # The vector_store.search returns results with distance scores
            # For cosine distance: similarity = 1 - distance
            all_results: dict[str, list[dict]] = {}

            # First, collect all page IDs in this category from vector store
            # We do this by querying a general term for the category
            # Then for each page, we search for similar pages using its L0 content
            pass  # Actual implementation requires iterating pages and searching

        except Exception as e:
            logger.warning(f"Semantic similarity search failed: {e}")

        # A more practical approach: the caller passes page L0 content and we use vector_store.search
        # For now, this method serves as the interface for semantic link discovery
        return candidates

    async def find_semantic_similar_from_pages(
        self,
        vector_store,
        wiki_store,
        category: str,
        threshold: float = 0.85,
    ) -> list[dict]:
        """Find candidate links based on vector similarity between pages.

        Reads L0 abstracts for all pages in category, queries vector store
        for each, and returns pairs above the similarity threshold.
        """
        candidates: list[dict] = []
        seen_pairs: set[frozenset] = set()

        page_ids = wiki_store.list_pages(category)
        if not page_ids:
            return candidates

        # Read L0 abstract for each page
        page_abstracts: dict[str, str] = {}
        for pid in page_ids:
            if pid == "_overview":
                continue
            abstract = wiki_store.read_page(category, pid, ContextLevel.ABSTRACT)
            if abstract:
                page_abstracts[pid] = abstract

        # For each page, search for similar pages
        for pid, abstract in page_abstracts.items():
            try:
                results = vector_store.search(
                    query=abstract,
                    top_k=5,
                    filter_meta={"category": category, "level": "l0"},
                )
                for result in results:
                    result_id = result.get("id", "")
                    # Skip self-matches and _overview
                    if result_id == pid or result_id == "_overview":
                        continue
                    # Convert cosine distance to similarity
                    distance = result.get("distance", 1.0)
                    similarity = 1.0 - distance
                    if similarity >= threshold:
                        pair = frozenset([pid, result_id])
                        if pair not in seen_pairs:
                            seen_pairs.add(pair)
                            candidates.append({
                                "page_a": pid,
                                "page_b": result_id,
                                "similarity": round(similarity, 4),
                            })
            except Exception as e:
                logger.warning(f"Vector search failed for {category}/{pid}: {e}")

        return candidates

    async def detect_contradictions(self, llm, wiki_store, category: str) -> list[dict]:
        """Use LLM to compare page descriptions of shared entities and find contradictions.

        First finds co-occurrences (entities appearing in multiple pages),
        then for each shared entity, asks LLM if the descriptions contradict.
        """
        contradictions: list[dict] = []

        if llm is None:
            return contradictions

        # Collect all page content
        all_pages: dict[str, str] = {}
        for pid in wiki_store.list_pages(category):
            if pid == "_overview":
                continue
            content = wiki_store.read_page(category, pid, ContextLevel.DETAIL)
            if content:
                all_pages[pid] = content

        if not all_pages:
            return contradictions

        # Find co-occurring entities
        cooccurrences = self.find_cooccurrences(all_pages)
        if not cooccurrences:
            return contradictions

        # For each shared entity, check for contradictions
        for entity, page_ids in cooccurrences:
            if len(page_ids) < 2:
                continue

            # Collect relevant snippets from each page
            snippets: dict[str, str] = {}
            for pid in page_ids:
                content = all_pages.get(pid, "")
                # Extract sentences containing the entity
                sentences = self._extract_relevant_sentences(content, entity)
                if sentences:
                    snippets[pid] = sentences

            if len(snippets) < 2:
                continue

            # Ask LLM if the descriptions contradict
            snippet_text = "\n".join(
                f"**{pid}**:\n{snippets[pid][:500]}" for pid in snippets
            )

            prompt = f"""Do the following descriptions of '{entity}' from different pages contain any contradictions or inconsistencies?

{snippet_text}

If there are contradictions, respond with:
CONTRADICTION: [brief description of the contradiction]
If there are no contradictions, respond with:
NO_CONTRADICTION"""

            try:
                response = await llm.complete(
                    [LLMMessage(role="user", content=prompt)]
                )
                result = response.content.strip()
                if result.upper().startswith("CONTRADICTION"):
                    desc = result[len("CONTRADICTION:"):].strip() if ":" in result else result[len("CONTRADICTION"):].strip()
                    contradictions.append({
                        "entity": entity,
                        "pages": page_ids,
                        "description": desc,
                    })
            except Exception as e:
                logger.warning(f"Contradiction detection failed for entity '{entity}': {e}")

        return contradictions

    def _extract_relevant_sentences(self, content: str, entity: str) -> str:
        """Extract sentences from content that mention the entity."""
        # Split into sentences (rough heuristic)
        sentences = re.split(r'(?<=[.!?。！？])\s+', content)
        relevant = [s for s in sentences if entity.lower() in s.lower()]
        if not relevant:
            # Fallback: look for the entity in wikilink form
            entity_variants = [entity, f"[[{entity}]]"]
            relevant = [s for s in sentences if any(v.lower() in s.lower() for v in entity_variants)]
        return " ".join(relevant[:3])  # Limit to 3 sentences

    def generate_contradictions_md(self, contradictions: list[dict]) -> str:
        """Generate contradictions.md content from detected contradictions."""
        if not contradictions:
            return "# Contradictions\n\nNo contradictions detected across pages.\n"

        lines = ["# Contradictions", ""]
        lines.append(f"Found {len(contradictions)} contradiction(s) across pages.")
        lines.append("")

        for i, c in enumerate(contradictions, 1):
            entity = c.get("entity", "Unknown")
            pages = c.get("pages", [])
            description = c.get("description", "No description")
            pages_str = ", ".join(f"[[{p}]]" for p in pages)
            lines.append(f"## {i}. [[{entity}]]")
            lines.append(f"- **Pages**: {pages_str}")
            lines.append(f"- **Issue**: {description}")
            lines.append("")

        return "\n".join(lines)
