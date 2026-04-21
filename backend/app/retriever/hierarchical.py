from app.models.wiki import ContextLevel
import logging

logger = logging.getLogger(__name__)


class HierarchicalRetriever:
    def __init__(self, vector_store, wiki_store, alpha: float = 0.5):
        self.vector_store = vector_store
        self.wiki_store = wiki_store
        self.alpha = alpha

    def retrieve(self, query: str, top_k: int = 5) -> list[dict]:
        stage1_results = self.vector_store.search(query, top_k=top_k * 2)
        scored = []
        for r in stage1_results:
            page_id = r["id"]
            l0_text = r.get("text", "")
            l1_text = self.wiki_store.read_page("", page_id, ContextLevel.OVERVIEW) or ""
            final_score = self.alpha * (1 - r.get("distance", 1.0)) + (1 - self.alpha) * 0.5
            scored.append({"page_id": page_id, "score": final_score, "l0": l0_text, "l1": l1_text[:500]})

        scored.sort(key=lambda x: x["score"], reverse=True)
        results = []
        for item in scored[:top_k]:
            l2_text = self.wiki_store.read_page("", item["page_id"], ContextLevel.DETAIL) or ""
            results.append({
                "page_id": item["page_id"],
                "score": item["score"],
                "level": "L2" if l2_text else "L1",
                "l0": item["l0"],
                "l1": item["l1"],
                "l2": l2_text[:8000],
            })
        return results
