from app.models.wiki import ContextLevel
import logging

logger = logging.getLogger(__name__)


class HierarchicalRetriever:
    def __init__(self, vector_store, wiki_store, alpha: float = 0.5):
        self.vector_store = vector_store
        self.wiki_store = wiki_store
        self.alpha = alpha

    async def retrieve(self, query: str, top_k: int = 5) -> list[dict]:
        """3-stage hierarchical retrieval: L0 search -> L1/L2 drill-down -> convergence."""

        # Stage 1: L0/L1 vector search to locate candidate pages
        candidates = self.vector_store.search(query, top_k=top_k * 3)
        if not candidates:
            return []

        # Stage 2: For each candidate, drill down to get L1 and L2 content
        results = []
        seen_pages = set()

        for candidate in candidates:
            metadata = candidate.get("metadata", {})
            # Support both metadata-based and id-based category/page_id extraction
            if metadata:
                category = metadata.get("category", "")
                page_id = metadata.get("page_id", "")
            else:
                # Fallback: extract from vector store id and distance
                category = ""
                page_id = candidate.get("id", "")
                level = candidate.get("level", "l0")

            if not category or not page_id:
                # Try to use raw id when category is missing
                page_id = candidate.get("id", page_id)
                if not page_id:
                    continue
                if not category:
                    # Without category we can still proceed with empty string
                    category = ""

            # Skip duplicate pages (same page at different levels)
            page_key = f"{category}/{page_id}"
            if page_key in seen_pages:
                continue
            seen_pages.add(page_key)

            # Read L1 overview
            l1_content = self.wiki_store.read_page(category, page_id, ContextLevel.OVERVIEW) or ""
            # Read L2 detail
            l2_content = self.wiki_store.read_page(category, page_id, ContextLevel.DETAIL) or ""
            # Read L0 abstract
            l0_content = self.wiki_store.read_page(category, page_id, ContextLevel.ABSTRACT) or ""

            # Compute score: alpha * child_score + (1-alpha) * parent_score
            child_score = 1 - candidate.get("distance", 1.0)
            parent_score = self._compute_parent_score(category, page_id)
            final_score = self.alpha * child_score + (1 - self.alpha) * parent_score

            level = candidate.get("level", "l0")

            results.append({
                "page_id": page_id,
                "category": category,
                "score": final_score,
                "level": level,
                "l0": l0_content,
                "l1": l1_content,
                "l2": l2_content,
            })

        # Stage 3: Convergence -- sort by score and take top_k
        results.sort(key=lambda r: r["score"], reverse=True)
        return results[:top_k]

    def _compute_parent_score(self, category: str, page_id: str) -> float:
        """Compute a parent-level score based on category overview similarity."""
        # Read category-level overview if it exists
        overview = self.wiki_store.read_page(category, "_overview", ContextLevel.OVERVIEW)
        if overview:
            # Simple heuristic: if overview exists, give moderate parent score
            return 0.5
        return 0.3  # Lower score if no overview
